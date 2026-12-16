import sys, hashlib, json, csv, os, time, subprocess, shutil, platform
from pathlib import Path
import numpy as np
from itertools import product

D = Path(__file__).resolve().parent
R = D.parent
sys.path.insert(0, str(R / "src"))
from ax_research.perspective_omission import build_variants, fill_from_base
from ax_research.perspective_panels import query_text

seed = 20261217
judges = ["openai", "claude", "gemini", "deepseek"]
models = ["BGE", "MiniLM"]
keys = ["A_BASE", "B_MAIN", "C_REVIEW"]
fields = ["problem", "task", "context"]
d = R / "docs/perspective-omission-validation20-20261110"
s = R / "docs/perspective-panels-full112-20261109/stage4"


def read(p):
    return json.loads(p.read_bytes())


def digest(x):
    return hashlib.sha256(x).hexdigest()


def sha(p):
    return digest(p.read_bytes())


def save(name, x):
    p = D / name
    p.write_text(
        json.dumps(x, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
    )
    return sha(p)


def table(name, rows):
    with (D / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def check(root, hashes):
    for p, h in hashes.items():
        assert sha(root / p) == h, p


def data():
    reg = read(R / "docs/dense-bm25-candidates-2026-10-27/case_registry.json")["cases"]
    cat = read(s / "catalog-expanded.json")
    prof = read(s / "profiles.json")
    sel = read(d / "fresh-selections.json")
    qs = {q["id"]: q["question"] for q in read(d / "fresh-questions.json")["questions"]}
    links = [
        l["case_id"]
        for a in cat["cards"]
        for l in a["links"]
        if l["status"] == "SUPPORTED_FOR_PILOT"
    ]
    assert (len(qs), len(reg), len(cat["cards"]), len(links), len(set(links))) == (
        20,
        112,
        4,
        53,
        49,
    )
    assert set(links) <= reg.keys() and set(qs) == set(sel)
    inputs = dict(qs)
    inputs.update({c + "/" + f: r[f] for c, r in reg.items() for f in fields})
    for k, q in qs.items():
        assert sel[k]["question"] == q
        for a in cat["cards"]:
            inputs[k + "/" + a["id"]] = query_text(q, a)
    with np.load(d / "vectors.npz", allow_pickle=False) as z:
        assert len(inputs) == len(set(inputs.values())) == 436 and set(
            inputs.values()
        ) == set(z["texts"])
    return qs, reg, cat, prof, sel, inputs


def fingerprints(inputs):
    return {k: digest(t.encode()) for k, t in inputs.items()}


def valid(v, n, dim):
    assert v.shape == (n, dim) and np.isfinite(v).all()
    assert np.allclose(np.linalg.norm(v, axis=1), 1, atol=1e-5, rtol=0)


def cosine(a, b):
    return float(np.clip(a @ b, -1, 1))


def ptc(bank, q, r):
    return float(np.mean([bank[q] @ bank[r[f]] for f in fields]))


def order(scores):
    return sorted(scores, key=lambda c: (-scores[c], c))


def rank(bank, ds, only=None):
    qs, reg, cat, prof, sel, _ = ds
    out = {}
    for k, q in qs.items():
        if only and k != only:
            continue
        scores = {c: ptc(bank, q, r) for c, r in reg.items()}
        base = order(scores)
        views = {}

        def scorer(p, t, ids):
            views[p] = {c: cosine(bank[t], bank[reg[c]["task"]]) for c in ids}
            return views[p]

        a = build_variants(sel[k], cat, prof, reg, scorer, base)
        a["panels"] = {
            p["id"]: [x["case_id"] for x in p["cases"]] for p in a["panels"]["panels"]
        }
        assert a["panels"] == {p: order(v)[:5] for p, v in views.items()}
        out[k] = dict(a, base_order=base, base_scores=scores, view_scores=views)
    return out


def control(native):
    matched = {m: {} for m in models}
    rows = []
    for q in native["BGE"]:
        sizes = [native[m][q]["unique_budget"] for m in models]
        u = max(sizes)
        for m, n in zip(models, sizes):
            a = native[m][q]
            base = a["base_order"]
            sets = matched[m][q] = {}
            for j, key in enumerate(keys):
                ids = a["sets"][key]
                assert len(ids) == len(set(ids)) == n and set(base[:5]) <= set(
                    ids
                ) <= set(base)
                if j:
                    assert set(a["main_cases"]) <= set(ids)
                if j == 2:
                    assert set(a["additional_cases"]) <= set(ids)
                x = sets[key] = fill_from_base(ids, base, u)
                assert (
                    x[:n] == ids
                    and len(set(x)) == len(x) == u
                    and x[n:] == [c for c in base if c not in ids][: u - n]
                )
                rows.append(
                    dict(
                        question=q,
                        model=m,
                        condition=key[0],
                        native=n,
                        matched=u,
                        added=u - n,
                        ids_ranks=" ".join(f"{c}@{base.index(c) + 1}" for c in x[n:]),
                    )
                )
    return matched, rows


def metric(ids, gold):
    h = len(set(ids) & gold)
    p = h / len(ids)
    r = h / len(gold) if gold else 0
    f = 2 * h / (len(ids) + len(gold))
    assert abs(f - (2 * p * r / (p + r) if p + r else 0)) < 1e-12
    return p, r, f


def holm(ps):
    ix = np.argsort(ps)
    out = np.zeros(len(ps))
    out[ix] = np.minimum(
        1, np.maximum.accumulate(np.array(ps)[ix] * np.arange(len(ps), 0, -1))
    )
    return out.tolist()


def signs(x):
    a = np.array([0.0])
    for v in x:
        a = np.concatenate((a + v, a - v))
    return float(np.mean(abs(a) >= abs(sum(x)) - 1e-12))


def stats(x):
    x = np.asarray(x, dtype=float)
    b = np.random.default_rng(seed).choice(x, (20000, len(x))).mean(1)
    ci = np.percentile(b, [2.5, 97.5])
    p = signs(x)
    # Independent enumeration by halves
    a, bx = np.array_split(x, 2)

    def sums(y):
        return np.array(list(product([-1, 1], repeat=len(y)))) @ y

    assert (
        abs(p - np.mean(abs(sums(a)[:, None] + sums(bx)) >= abs(x.sum()) - 1e-12))
        < 1e-14
    )
    return dict(
        delta_pp=x.mean() * 100,
        ci95_individual_pp=(ci * 100).tolist(),
        p=p,
        wins=int(sum(x > 1e-12)),
        losses=int(sum(x < -1e-12)),
        ties=int(sum(abs(x) <= 1e-12)),
    )


def evaluate(groups, ds, pilot=False):
    qs, reg = ds[:2]
    rows = list(csv.DictReader((R / "results/four_model_grades.csv").open()))
    grades = {(x["question_id"], x["case_id"]): x for x in rows}
    assert len(rows) == len(grades) == 2240 and set(grades) == set(product(qs, reg))
    assert all(int(x[j]) in range(4) for x in rows for j in judges)
    expected = read(R / "results/four_model_verification.json")["metrics"]
    per = []
    summary = []
    tests = {}
    primary = []
    for mode, g in groups.items():
        for j, t in product(judges, [2] if pilot else [2, 3]):
            z = {}
            for m in g:
                for key in keys:
                    vals = []
                    for q in qs:
                        gold = {c for c in reg if int(grades[q, c][j]) >= t}
                        ids = g[m][q][key]
                        v = metric(ids, gold)
                        hits = sum(int(grades[q, c][j]) >= t for c in ids)
                        assert np.allclose(
                            v,
                            [
                                hits / len(ids),
                                hits / max(1, len(gold)),
                                2 * hits / (len(ids) + len(gold)),
                            ],
                            atol=1e-13,
                            rtol=0,
                        )
                        vals.append(v)
                        per.append(
                            dict(
                                mode=mode,
                                judge=j,
                                threshold=t,
                                model=m,
                                condition=key[0],
                                question=q,
                                n=len(ids),
                                gold=len(gold),
                                hits=hits,
                                P=v[0],
                                R=v[1],
                                F1=v[2],
                            )
                        )
                    avg = np.mean(vals, 0)
                    if mode == "native" and m == "BGE" and t == 2:
                        assert max(abs(avg - expected[j][key[0]])) < 1e-10
                    z[m, key[0]] = np.array(vals)[:, 2]
                    summary.append(
                        dict(
                            mode=mode,
                            judge=j,
                            threshold=t,
                            model=m,
                            condition=key[0],
                            P_pct=100 * avg[0],
                            R_pct=100 * avg[1],
                            F1_pct=100 * avg[2],
                        )
                    )
            if pilot:
                continue
            dif = {
                m + " " + a + "-" + b: z[m, a] - z[m, b]
                for m in models
                for a, b in ["BA", "CA", "CB"]
            }
            dif.update({"BGE-MiniLM " + a: z["BGE", a] - z["MiniLM", a] for a in "ABC"})
            for pair in ["B-A", "C-A", "C-B"]:
                dif["interaction " + pair] = dif["BGE " + pair] - dif["MiniLM " + pair]
            for label, x in dif.items():
                name = f"{mode}/{j}/{t}/{label}"
                v = tests[name] = stats(x)
                v["primary"] = mode == "matched" and t == 2 and label == "BGE-MiniLM B"
                if v["primary"]:
                    primary.append(v)
    if pilot:
        return summary
    assert len(primary) == 4 and len(per) == 1920 and len(tests) == 192
    for v, p in zip(primary, holm([v["p"] for v in primary])):
        v.update(holm=p, reject=p <= 0.05)
    table("per_question_metrics.csv", per)
    table("summary.csv", summary)
    save("paired_statistics.json", tests)


def native_sets(n):
    return {m: {q: a["sets"] for q, a in r.items()} for m, r in n.items()}


def run(log):
    import torch
    from sentence_transformers import SentenceTransformer
    from transformers import AutoTokenizer
    import psutil

    torch.set_num_threads(4)
    torch.manual_seed(seed)
    np.random.seed(seed)
    path = Path(sys.argv[1]).resolve()
    mf = read(D / "input_manifest.json")
    check(R, mf["files"])
    ds = data()
    qs, reg, cat, prof, sel, inputs = ds
    assert fingerprints(inputs) == mf["text_sha256"]
    log.update(
        cpu=platform.processor(),
        cores=os.cpu_count(),
        threads=4,
        batch=8,
        ram_available=psutil.virtual_memory().available,
        disk_free=shutil.disk_usage(D).free,
        seed=seed,
    )
    replay = subprocess.check_output(
        [sys.executable, str(R / "scripts/replay_frozen_rankings.py")], text=True
    )
    log["replay"] = replay.splitlines()
    with np.load(d / "vectors.npz") as z:
        valid(z["vectors"], 436, 1024)
        bge = rank(dict(zip(z["texts"], z["vectors"])), ds)
    old = read(d / "rankings.json")
    for q, a in bge.items():
        for k in (
            "base_order",
            "sets",
            "base5",
            "main_cases",
            "additional_cases",
            "unique_budget",
            "B_basic_fill",
        ):
            assert a[k] == old[q][k]
    # Existing frozen BGE pilot only. No labels passed to ranking.
    log["BGE_native"] = evaluate({"native": native_sets({"BGE": bge})}, ds, True)
    model = read(D / "model_manifest.json")
    check(path, model["files"])
    log["verified_files"] = list(model["files"])
    tok = AutoTokenizer.from_pretrained(path, local_files_only=True)
    audit = [
        dict(
            id=k,
            tokens=len(tok(t, truncation=False, add_special_tokens=True)["input_ids"]),
        )
        for k, t in inputs.items()
    ]
    table("token_length_audit.csv", audit)
    lens = [x["tokens"] for x in audit]
    log.update(
        min_tokens=min(lens),
        mean_tokens=np.mean(lens),
        max_tokens=max(lens),
        overflow=[x for x in audit if x["tokens"] > 128],
    )
    assert not log["overflow"], "128 token limit exceeded"
    st = (
        SentenceTransformer(str(path), device="cpu", local_files_only=True)
        .float()
        .eval()
    )
    assert st.max_seq_length == 128

    @torch.no_grad()
    def encode(texts):
        v = st.encode(
            texts, batch_size=8, normalize_embeddings=True, show_progress_bar=False
        )
        assert v.dtype == np.float32
        valid(v, len(texts), 384)
        return v

    sample = list(inputs.values())[:8]
    v = encode(sample)
    with torch.no_grad():
        b = tok(sample, padding=True, truncation=False, return_tensors="pt")
        h = st[0].auto_model(**b).last_hidden_state
        mask = b.attention_mask.unsqueeze(-1)
        ref = torch.nn.functional.normalize((h * mask).sum(1) / mask.sum(1)).numpy()
    log.update(
        repeat_error=float(abs(v - encode(sample)).max()),
        pooling_error=float(abs(v - ref).max()),
    )
    assert max(log["repeat_error"], log["pooling_error"]) <= 1e-6
    q = next(iter(qs))
    small = [t for k, t in inputs.items() if k.startswith(q) or k.split("/")[0] in reg]
    trial = rank(dict(zip(small, encode(small))), ds, q)
    control({m: trial for m in models})
    assert metric(["a", "b"], {"b", "c", "d"}) == (0.5, 1 / 3, 0.4)
    log.update(
        status="PASS", pilot_question=q, pilot_sets=trial[q]["sets"], mock_F1=0.4
    )
    save("pilot_validation.json", log)
    v = encode(list(inputs.values()))
    np.save(D / "vectors.npy", v)
    native = {"BGE": bge, "MiniLM": rank(dict(zip(inputs.values(), v)), ds)}
    matched, rows = control(native)
    save("native_rankings.json", native)
    save("matched_rankings.json", matched)
    table("budget_by_question.csv", rows)
    frozen = {
        k: sha(D / k)
        for k in (
            "native_rankings.json",
            "matched_rankings.json",
            "budget_by_question.csv",
        )
    }
    evaluate(
        {
            "matched": read(D / "matched_rankings.json"),
            "native": native_sets(read(D / "native_rankings.json")),
        },
        ds,
    )
    check(D, frozen)
    check(R, mf["files"])
    return dict(
        status="PASS",
        questions=20,
        cases=112,
        pairs=2240,
        grades=8960,
        vector_sha256=sha(D / "vectors.npy"),
        frozen=frozen,
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    start = time.monotonic()
    log = {"status": "BLOCKED"}
    result = {"status": "BLOCKED"}
    try:
        subprocess.run(
            [sys.executable, "-m", "unittest", "-v", "test_study"], cwd=D, check=True
        )
        result = run(log)
    except Exception as e:
        result["error"] = repr(e)
        if log["status"] != "PASS":
            save("pilot_validation.json", dict(log, error=repr(e)))
        raise
    finally:
        save(
            "execution_log.json",
            dict(
                seconds=time.monotonic() - start,
                pilot=log["status"],
                full=result["status"],
                seed=seed,
            ),
        )
        result["hashes"] = {
            p.name: sha(p)
            for p in D.iterdir()
            if p.is_file()
            and p.name
            not in [
                "final_verification.json",
                "vectors.npy",
                "WORKLOG.md",
                "README.md",
                "EXPERIMENT_DESIGN.ko.md",
            ]
        }
        save("final_verification.json", result)
