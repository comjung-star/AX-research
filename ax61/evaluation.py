"""Read-only paper adapter. No fitting functions needed for analysis."""

from data import C, F, OUT, checked, rows, require, table, save
import json, itertools
import numpy as np
from collections import defaultdict

E = C["eval_contract"]
U = E["recommendation_budget"]
A, B, D, LR, ZERO, FT = C["evaluation"]["conditions"]
SEEDS = [f"{FT}_{s}" for s in F["seeds"]]
JUDGES = [E["primary_judge"], *E["sensitivity_judges"]]


def source(root, key):
    item = C["eval_inputs"][key]
    return checked(root / item["path"], item["blob"])


def inputs(root):
    questions = json.loads(source(root, "questions"))["questions"]
    cases = json.loads(source(root, "cases"))["cases"]
    require(
        len(questions) == 20
        and {q["id"] for q in questions} == set(U)
        and len(cases) == 112,
        "grid",
    )
    result = []
    for q in questions:
        for k, r in cases.items():
            fields = [r[f] for f in ("problem", "task", "context")]
            require(k == r["case_id"] and all(fields) and q["question"], "PTC")
            result.append(
                dict(
                    query_id=q["id"],
                    case_id=k,
                    query=q["question"],
                    case_text="\n".join(fields),
                )
            )
    return result


def top(scores, cases, n):
    require(
        set(scores) == set(cases)
        and 0 < n <= len(scores)
        and np.isfinite(list(scores.values())).all(),
        "score coverage",
    )
    return sorted(scores, key=lambda k: (-scores[k], k))[:n]


def original(root, cases):
    ranks = json.loads(source(root, "budgets_and_existing_sets"))
    out = {k: {} for k in (A, B, D)}
    require(set(ranks) == set(U) and sum(U.values()) == 254, "U")
    for q, n in U.items():
        r = ranks[q]
        order = r["base_order"]
        require(
            len(order) == len(cases)
            and set(order) == cases
            and r["unique_budget"] == n,
            "base",
        )
        main = list(dict.fromkeys(r["base5"] + r["main_cases"]))
        review = set(main + r["additional_cases"])
        for k, ids in [
            (A, order[:n]),
            (B, list(dict.fromkeys(main + order))[:n]),
            (D, review),
        ]:
            expected = r["sets"][k]
            require(
                len(expected) == len(set(ids)) == n
                and set(expected) == set(ids) <= cases
                and (k != A or expected == ids),
                q + k,
            )
            out[k][q] = expected
    return out


def grades(root, cases):
    data = rows(source(root, "grades"))
    out = {j: defaultdict(dict) for j in JUDGES}
    require(len(data) == 2240, "grades")
    for r in data:
        q, k = r["question_id"], r["case_id"]
        for j in JUDGES:
            v = int(r[j])
            require(
                q in U and k in cases and k not in out[j][q] and 0 <= v <= 3, "grade"
            )
            out[j][q][k] = v
    return out


def recommend(part, models, stage="evaluate"):
    expected = {
        "evaluate": {LR, ZERO, *SEEDS},
        "zero": {ZERO},
        "score-ml": {LR},
        "score-ft": set(SEEDS),
    }[stage]
    cases = {r["case_id"] for r in part}
    require(
        len(part) == 2240 and len(cases) == 112 and set(models) == expected,
        "conditions",
    )
    log = []
    result = {}
    for name, s in models.items():
        by = defaultdict(dict)
        for r, v in zip(part, s, strict=True):
            q, k = r["query_id"], r["case_id"]
            require(k not in by[q], "duplicate score")
            by[q][k] = float(v)
            log.append(dict(model=name, question=q, case=k, score=float(v)))
        result[name] = {q: top(by[q], cases, n) for q, n in U.items()}
    table(OUT / ("scores.csv" if stage == "evaluate" else stage + "_scores.csv"), log)
    if stage != "evaluate":
        save(OUT / (stage + "_recommendations.json"), result)
    return result


def metric(ids, g, ranked):
    n = len(ids)
    gold = sum(v >= E["relevant_grade_min"] for v in g.values())
    hit = sum(g[k] >= E["relevant_grade_min"] for k in ids)

    def dcg(values):
        return sum((2**v - 1) / np.log2(i + 2) for i, v in enumerate(values))

    ideal = dcg(sorted(g.values(), reverse=True)[:n])
    return dict(
        precision=hit / n,
        recall=hit / gold if gold else 0,
        f1=2 * hit / (n + gold),
        ndcg=(dcg([g[k] for k in ids]) / ideal if ideal else 0) if ranked else None,
        hits=hit,
        gold=gold,
    )


def signflip(x):
    sums = np.zeros(1)
    for v in x:
        sums = np.concatenate((sums + v, sums - v))
    return float(np.mean(abs(sums) >= abs(sum(x)) - 1e-12))


def holm(ps):
    out = np.zeros(len(ps))
    prev = 0
    for i, k in enumerate(np.argsort(ps)):
        prev = max(prev, min(1, (len(ps) - i) * ps[k]))
        out[k] = prev
    return out.tolist()


def paired(x):
    b = C["evaluation"]["bootstrap"]
    means = np.random.default_rng(b["seed"]).choice(x, (b["n"], len(x))).mean(axis=1)
    alpha = (1 - b["CI"]) / 2
    return dict(
        delta=float(np.mean(x)),
        ci=np.quantile(means, [alpha, 1 - alpha]).tolist(),
        p=signflip(x),
    )


def average(records):
    return {
        k: float(np.mean([r[k] for r in records])) if records[0][k] != None else None
        for k in records[0]
    }


def analyze(root, recs, truth):
    ref = rows(
        checked(
            root / "results/four_model_paper_summary.csv",
            "ff64f6a0f8da21ce88f8b83652a7b9c428c1de4c",
        )
    )
    details = []
    summary = []
    stats = {}
    strata = {
        k: [q for q in U if lo <= q <= hi]
        for k, (lo, hi) in E["question_strata"].items()
    }
    table(
        OUT / "recommendations.csv",
        [
            dict(model=m, question=q, case=k, rank=i if m not in (B, D) else None)
            for m, by in recs.items()
            for q, ids in by.items()
            for i, k in enumerate(ids, 1)
        ],
    )
    for j, gs in truth.items():
        results = {
            m: {q: metric(by[q], gs[q], m not in (B, D)) for q in U}
            for m, by in recs.items()
        }
        if all(s in results for s in SEEDS):
            results[FT] = {q: average([results[s][q] for s in SEEDS]) for q in U}
        for m, by in results.items():
            for q, r in by.items():
                details.append(
                    dict(
                        judge=j,
                        model=m,
                        question=q,
                        stratum=next(k for k, v in strata.items() if q in v),
                        U=U[q],
                        **r,
                    )
                )
            for group, qs in {"all": list(U), **strata}.items():
                avg = average([by[q] for q in qs])
                diff = np.array([by[q]["f1"] - results[D][q]["f1"] for q in qs])
                summary.append(
                    dict(
                        judge=j,
                        model=m,
                        stratum=group,
                        n=len(qs),
                        zero_gold=sum(by[q]["gold"] == 0 for q in qs),
                        wins_vs_C=sum(diff > 1e-12),
                        ties=sum(abs(diff) <= 1e-12),
                        losses=sum(diff < -1e-12),
                        hits_delta_vs_C=sum(
                            by[q]["hits"] - results[D][q]["hits"] for q in qs
                        ),
                        **avg,
                    )
                )
                if group == "all" and m in (A, B, D):
                    row = next(
                        r for r in ref if r["Evaluator"] == j and r["Condition"] == m[0]
                    )
                    for k in ["Precision", "Recall", "F1"]:
                        require(
                            abs(avg[k.lower()] * 100 - float(row[k + "_pct"]))
                            <= 0.0050001,
                            j + m + k,
                        )
        if j == JUDGES[0] and FT in results:
            for m in [LR, FT]:
                stats[D + " - " + m] = paired(
                    [results[D][q]["f1"] - results[m][q]["f1"] for q in U]
                )
            for r, p in zip(stats.values(), holm([r["p"] for r in stats.values()])):
                r.update(holm=p, positive=r["ci"][0] > 0 and p < 0.05)
    table(OUT / "per_question_metrics.csv", details)
    table(OUT / "summary.csv", summary)
    save(OUT / "paired_statistics.json", stats)
