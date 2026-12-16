from score import *
from scipy.stats import rankdata
from decimal import Decimal

eps = cfg["atol"]


def stats(x):
    x = np.array(x)
    s = np.zeros(1)
    for a in x:
        s = np.concatenate((s + a, s - a))
    b = (
        np.random.default_rng(cfg["seed"])
        .choice(x, (cfg["bootstrap"], len(x)))
        .mean(axis=1)
    )
    return dict(
        delta=x.mean(),
        ci=np.quantile(b, [0.025, 0.975]).tolist(),
        p=float(np.mean(abs(s) >= abs(x.sum()) - eps)),
        permutations=len(s),
    )


def holm(ps):
    order = np.argsort(ps)
    out = np.empty(len(ps))
    out[order] = np.minimum(
        1, np.maximum.accumulate(np.array(ps)[order] * np.arange(len(ps), 0, -1))
    )
    return out


def rank(x, ids, n):
    return 100 * (len(x) - rankdata(-x, method="average")) / (len(x) - 1), set(
        sorted(range(len(ids)), key=lambda j: (-x[j], ids[j]))[:n]
    )


def integrated(m, metric, v):
    a, b, c = v
    return dict(
        method=m,
        metric=metric,
        A=a,
        B=b,
        C=c,
        **{"B-A": b - a, "C-A": c - a, "C-B": c - b}
    )


def run():
    start = time.perf_counter()
    verify()
    valid = read("full_evaluation_validation.json")
    assert valid["status"] == "PASS" and all(
        sha(f) == h for f, h in valid["hashes"].items()
    )
    D = read("dataset_validation.json")
    U = D["U"]
    q, c = data()
    ids = list(c)
    abc = ["A_BASE", "B_MAIN", "C_REVIEW"]
    types = {i: k for k, (l, h) in D["types"].items() for i in q if l <= i <= h}
    rec = rows("frozen_recommendations.csv")
    scores = rows("all_similarity_scores.csv")
    S = unique(
        [
            ((r["method"], r["question_id"], r["case_id"]), float(r["score"]))
            for r in scores
        ]
    )
    per = []
    summary = []
    group = []
    wins = []
    tests = {}
    table = []
    for j in ["OpenAI", "Claude", "Gemini", "DeepSeek"]:
        v = {
            r["Condition"]: Decimal(r["F1_pct"])
            for r in rows("llm_detail.csv")
            if r["Evaluator"] == j.lower()
        }
        table.append(integrated(j, "F1_pct", [v[k] for k in "ABC"]))
    for m, label in zip(methods, ["TF-IDF", "Jaccard", "S-BERT"]):
        values = []
        for i, n in U.items():
            x = np.array([S[m, i, k] for k in ids])
            pct, top = rank(x, ids, n)
            line = []
            for a in abc:
                idx = [
                    ids.index(r["case_id"])
                    for r in rec
                    if r["question_id"] == i and r["condition"] == a
                ]
                assert len(idx) == len(set(idx)) == n
                v = x[idx].mean()
                line.append(v)
                per.append(
                    dict(
                        method=m,
                        question_id=i,
                        type=types[i],
                        condition=a,
                        U=n,
                        mean=v,
                        percentile=pct[idx].mean(),
                        overlap=len(top.intersection(idx)) / n,
                    )
                )
            values.append(line)
        A, B, C = np.array(values).T
        table.append(
            integrated(label, "mean_similarity", [v.mean() for v in [A, B, C]])
        )
        tests[m] = {}
        for key, x in [("C-A", C - A), ("B-A", B - A), ("C-B", C - B)]:
            tests[m][key] = stats(x)
            wins.append(
                dict(
                    method=m,
                    contrast=key,
                    wins=sum(x > eps),
                    ties=sum(abs(x) <= eps),
                    losses=sum(x < -eps),
                )
            )
        for kind in ["all", *D["types"]]:
            for k in ["mean", "percentile", "overlap"]:
                v = [
                    [
                        r[k]
                        for r in per
                        if r["method"] == m
                        and r["condition"] == a
                        and (kind == "all" or kind == r["type"])
                    ]
                    for a in abc
                ]
                row = dict(
                    type=kind, n=len(v[0]), **integrated(m, k, [np.mean(z) for z in v])
                )
                (summary if kind == "all" else group).append(row)
    for m, p in zip(methods, holm([tests[m]["C-A"]["p"] for m in methods])):
        tests[m]["C-A"].update(holm_p=p, reject=bool(p < cfg["alpha"]))
    files = {}
    for name, d, n in [
        ("per_question_metrics", per, 180),
        ("summary", summary, 9),
        ("question_type_summary", group, 27),
        ("wins_ties_losses", wins, 9),
        ("integrated_results", table, 7),
    ]:
        f = name + ".csv"
        write(f, d)
        assert len(rows(f)) == n
        files[f] = sha(f)
    save("paired_statistics.json", tests)
    files["paired_statistics.json"] = sha("paired_statistics.json")
    for m, row in zip(methods, table[4:]):
        for a in abc:
            independent = statistics.mean(
                statistics.mean(
                    S[m, i, r["case_id"]]
                    for r in rec
                    if r["condition"] == a and r["question_id"] == i
                )
                for i in q
            )
            assert abs(independent - row[a[0]]) < eps
        assert abs(tests[m]["C-A"]["delta"] - row["C-A"]) < eps
    assert all(r["wins"] + r["ties"] + r["losses"] == 20 for r in wins)
    save(
        "final_verification.json",
        dict(
            status="PASS",
            macro_rechecked=9,
            methods=7,
            primary_tests=3,
            questions=20,
            score_count=len(S),
            artifacts=files,
            ml_dl="6-3 unavailable: ax62/README.md records no full run, run61/recommendations.csv and ax63/README.md absent on implementation branch. No retraining.",
        ),
    )
    log("7-7", start)


if __name__ == "__main__":
    run()
