from pathlib import Path as P
import json, csv, hashlib, itertools, shutil, statistics


def read(p):
    return json.loads(P(p).read_text())


def save(p, obj):
    t = P(p + ".tmp")
    t.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    t.replace(p)


def rows(p):
    with open(p, newline="") as f:
        return list(csv.DictReader(f))


def write(p, data):
    data = list(data)
    t = P(p + ".tmp")
    with t.open("w", newline="") as f:
        w = csv.DictWriter(f, data[0], lineterminator="\n")
        w.writeheader()
        w.writerows(data)
    t.replace(p)


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def unique(items):
    d = dict(items)
    assert len(d) == len(items)
    return d


def load(p):
    return json.loads(p.read_bytes(), object_pairs_hook=unique)


def prepare():
    assert __debug__
    src = read("sources.json")
    files = []
    for name, s in src.items():
        p = P("../raw") / name
        b = p.read_bytes()
        files.append(p)
        assert hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest() == s["sha"]
        s["sha256"] = sha(p)
    q, r, c, g, h = files[:5]
    cfg = read(files[9])
    contract = cfg["eval_contract"]
    U = contract["recommendation_budget"]
    for x in cfg["eval_inputs"].values():
        assert any(
            v["path"] == x["path"]
            and v["sha"] == x["blob"]
            and v["ref"] == cfg["eval_commit"]
            for v in src.values()
        )
    Q = unique([(a["id"], a["question"]) for a in load(q)["questions"]])
    C = load(c)["cases"]
    R = load(r)
    assert (
        len(Q) == 20
        and len(set(Q.values())) == 20
        and set(Q) == set(U) == set(R)
        and sum(U.values()) == 254
        and len(C) == 112
    )
    fields = ["problem", "task", "context"]
    assert all(
        k == v["case_id"] and all(v[f].strip() for f in fields) for k, v in C.items()
    )
    grid = set(itertools.product(Q, C))
    grades = rows(g)
    judges = ["openai", "claude", "gemini", "deepseek"]
    assert (
        len(grades) == len(grid) == 2240
        and {(x["question_id"], x["case_id"]) for x in grades} == grid
    )
    assert all(x[j] in "0123" and len(x[j]) == 1 for x in grades for j in judges)
    rec = []
    abc = ["A_BASE", "B_MAIN", "C_REVIEW"]
    for i, n in U.items():
        a = R[i]
        o = a["base_order"]
        assert (
            a["unique_budget"] == n
            and a["question"] == Q[i]
            and len(o) == 112
            and set(o) == set(C)
        )
        main = a["base5"] + a["main_cases"]
        for m, expected in zip(
            abc,
            [o[:n], list(dict.fromkeys(main + o))[:n], main + a["additional_cases"]],
        ):
            ids = a["sets"][m]
            assert (
                len(ids) == len(set(ids)) == n
                and set(ids) == set(expected) <= set(C)
                and (m != abc[0] or ids == expected)
            )
            rec.extend(
                dict(question_id=i, condition=m, source_position=l, case_id=k, U=n)
                for l, k in enumerate(ids, 1)
            )
    detail = [x for x in rows(h) if x["Condition"] in list("ABC")]
    assert len(detail) == 12 and {
        (x["Evaluator"], x["Condition"]) for x in detail
    } == set(itertools.product(judges, "ABC"))
    for x in detail:
        vals = []
        for i, n in U.items():
            gold = {
                z["case_id"]
                for z in grades
                if z["question_id"] == i and int(z[x["Evaluator"]]) >= 2
            }
            hit = len(gold.intersection(R[i]["sets"][abc["ABC".index(x["Condition"])]]))
            vals.append([hit / n, hit / max(1, len(gold)), 2 * hit / (n + len(gold))])
        for key, v in zip(["Precision_pct", "Recall_pct", "F1_pct"], zip(*vals)):
            assert abs(float(x[key]) - 100 * statistics.mean(v)) <= 0.005000001
    data = [
        dict(question_id=i, case_id=k, question=Q[i], **{f: C[k][f] for f in fields})
        for i in Q
        for k in C
    ]
    write("evaluation_dataset.csv", data)
    assert rows("evaluation_dataset.csv") == data
    write("frozen_recommendations.csv", rec)
    shutil.copyfile(g, "existing_llm_grades.csv")
    write("llm_detail.csv", detail)
    out = [
        "evaluation_dataset.csv",
        "frozen_recommendations.csv",
        "existing_llm_grades.csv",
        "llm_detail.csv",
    ]
    save(
        "input_manifest.json",
        dict(base=cfg["eval_commit"], inputs=src, outputs={f: sha(f) for f in out}),
    )
    save(
        "dataset_validation.json",
        dict(
            status="PASS",
            questions=len(Q),
            cases=len(C),
            pairs=len(data),
            duplicates=0,
            missing=0,
            U=U,
            types=contract["question_strata"],
            recommendations={m: sum(t["condition"] == m for t in rec) for m in abc},
            grades_per_model={j: len(grades) for j in judges},
            paper_values_checked=36,
            blobs_checked=len(files),
            previously_used=True,
        ),
    )


if __name__ == "__main__":
    prepare()
