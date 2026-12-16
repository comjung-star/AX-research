from prepare import *
import numpy as np, unicodedata, string, time, resource, datetime
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from importlib.metadata import version

cfg = read("experiment_config.json")
methods = cfg["methods"]


def verify():
    assert __debug__
    for f, k in [
        ("model_manifest.json", "model"),
        ("input_manifest.json", "inputs"),
        ("requirements.txt", "versions"),
    ]:
        assert sha(f) == cfg[k]
    for f, h in read("input_manifest.json")["outputs"].items():
        assert sha(f) == h
    for line in P("requirements.txt").read_text().splitlines():
        k, v = line.split("==")
        assert version(k) == v


def norm(s):
    return " ".join(unicodedata.normalize("NFC", s).split())


def lower(s):
    return norm(s).translate(
        str.maketrans(string.ascii_uppercase, string.ascii_lowercase)
    )


def lexical(q, c):
    v = TfidfVectorizer(
        analyzer="char", ngram_range=tuple(cfg["ngram"]), lowercase=False
    )
    a = list(map(lower, q))
    b = list(map(lower, c))
    x = v.fit_transform(b)
    tok = v.build_analyzer()
    sets = [set(tok(s)) for s in a + b]
    return cosine_similarity(v.transform(a), x), np.array(
        [[jac(u, w) for w in sets[len(q) :]] for u in sets[: len(q)]]
    )


def jac(a, b):
    return len(a & b) / len(a | b) if a or b else cfg["empty_union"]


def model():
    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(cfg["threads"])
    m = read("model_manifest.json")
    assert m["files"]["model.safetensors"] == m["official_lfs_sha256"]
    for f, h in m["files"].items():
        assert sha(P("../model") / f) == h
    net = SentenceTransformer("../model", local_files_only=True, device="cpu").eval()
    assert net.max_seq_length == 128 and net.get_sentence_embedding_dimension() == 384
    return net


def embed(net, items):
    import torch

    tok = net.tokenizer
    limit = 128 - tok.num_special_tokens_to_add(pair=False)
    chunks = []
    bounds = []
    logs = []
    for kind, k, s in items:
        ids = tok.encode(
            norm(s), add_special_tokens=False, truncation=False, verbose=False
        )
        assert tok.encode(
            norm(s), add_special_tokens=True, truncation=False, verbose=False
        ) == [tok.cls_token_id, *ids, tok.sep_token_id]
        parts = [ids[i : i + limit] for i in range(0, len(ids), limit)]
        assert ids and sum(parts, []) == ids
        bounds.append((len(chunks), np.array(list(map(len, parts)))))
        for j, p in enumerate(parts):
            a = [tok.cls_token_id, *p, tok.sep_token_id]
            assert len(a) <= 128 and len(a) - len(p) == 128 - limit and a[1:-1] == p
            chunks.append(a)
            logs.append(
                dict(
                    kind=kind,
                    id=k,
                    total=len(ids),
                    chunk=j + 1,
                    start=j * limit,
                    end_exclusive=j * limit + len(p),
                    effective=len(p),
                    input=len(a),
                    limit=limit,
                    token_sha256=hashlib.sha256(
                        np.array(p, dtype="<i4").tobytes()
                    ).hexdigest(),
                )
            )
    vectors = []
    bs = cfg["batch"]
    with torch.inference_mode():
        for i in range(0, len(chunks), bs):
            batch = tok.pad(
                {"input_ids": chunks[i : i + bs]},
                padding=True,
                return_tensors="pt",
                verbose=False,
            )
            vectors.extend(net(dict(batch))["sentence_embedding"].double().numpy())
    z = np.array(
        [np.average(vectors[i : i + len(w)], axis=0, weights=w) for i, w in bounds]
    )
    z /= np.linalg.norm(z, axis=1, keepdims=True)
    assert z.shape == (len(items), 384) and np.isfinite(z).all()
    return z, logs


def validate(x, method, shape):
    assert (
        x.shape == shape
        and np.isfinite(x).all()
        and x.min() >= (-1 if method == "sbert" else 0) - 1e-12
        and x.max() <= 1 + 1e-12
    )


def data():
    q = {}
    c = {}
    for r in rows("evaluation_dataset.csv"):
        q[r["question_id"]] = r["question"]
        c[r["case_id"]] = "\n".join(r[f] for f in cfg["fields"])
    return q, c


def log(stage, start, **kw):
    f = "execution_log.json"
    a = read(f) if P(f).exists() else []
    a.append(
        dict(
            stage=stage,
            end_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            seconds=time.perf_counter() - start,
            peak_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            **kw
        )
    )
    save(f, a)


def full():
    t = time.perf_counter()
    verify()
    pilot = read("pilot_results.json")
    assert pilot["status"] == "PASS" and all(
        sha(f) == h for f, h in pilot["frozen"].items()
    )
    q, c = data()
    pairs = list(itertools.product(q, c))
    allrows = []
    lex = None
    key = sha("experiment_config.json") + sha("score.py")
    cache = P(".cache7") / key
    cache.mkdir(parents=True, exist_ok=True)
    hashes = {}
    ranges = {}
    for m in methods:
        start = time.perf_counter()
        f = m + "_scores.csv"
        marker = cache / m
        reused = marker.exists() and P(f).exists() and marker.read_text() == sha(f)
        if not reused:
            if m == "sbert":
                zfile = cache / "vectors.npy"
                flag = cache / "digest"
                lf = "token_processing_log.csv"
                if (
                    flag.exists()
                    and zfile.exists()
                    and P(lf).exists()
                    and flag.read_text() == sha(zfile) + sha(lf)
                ):
                    z = np.load(zfile)
                else:
                    items = [
                        (kind, k, s)
                        for kind, d in [("question", q), ("case", c)]
                        for k, s in d.items()
                    ]
                    z, L = embed(model(), items)
                    write(lf, L)
                    np.save(zfile, z)
                    flag.write_text(sha(zfile) + sha(lf))
                x = z[:20] @ z[20:].T
            else:
                if lex is None:
                    lex = lexical(q.values(), c.values())
                x = lex[methods.index(m)]
            validate(x, m, (20, 112))
            write(
                f,
                [
                    dict(method=m, question_id=i, case_id=k, score=float(v))
                    for (i, k), v in zip(pairs, x.flat, strict=True)
                ],
            )
            marker.write_text(sha(f))
        d = rows(f)
        assert [
            (r["question_id"], r["case_id"]) for r in d if r["method"] == m
        ] == pairs and len(d) == 2240
        x = np.array([float(r["score"]) for r in d])
        validate(x, m, (2240,))
        ranges[m] = [x.min(), x.max()]
        allrows += d
        hashes[f] = sha(f)
        log(m, start, reused=reused)
    assert len(allrows) == 6720
    out = "all_similarity_scores.csv"
    write(out, allrows)
    assert rows(out) == allrows
    L = rows("token_processing_log.csv")
    assert len(set((r["kind"], r["id"]) for r in L)) == 132
    for f in [out, "token_processing_log.csv"]:
        hashes[f] = sha(f)
    save(
        "full_evaluation_validation.json",
        dict(
            status="PASS",
            scores=len(allrows),
            per_method=2240,
            missing=0,
            duplicate=0,
            nonfinite=0,
            ranges=ranges,
            chunks=len(L),
            split_documents=sum(int(r["chunk"]) == 2 for r in L),
            hashes=hashes,
        ),
    )
    log("7-6", t)


if __name__ == "__main__":
    full()
