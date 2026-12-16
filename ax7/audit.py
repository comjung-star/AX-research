"""Independent verification from saved CSVs, without inference."""

from prepare import *
import numpy as np


def multipletests(ps, method):
    # Closed testing with local Bonferroni tests for every nonempty subset
    groups = [s for n in range(1, 4) for s in itertools.combinations(range(3), n)]
    return None, [
        min(1, max(len(s) * min(ps[j] for j in s) for s in groups if i in s))
        for i in range(3)
    ]


d = read("dataset_validation.json")
r = rows("frozen_recommendations.csv")


def members(i, a):
    return {v["case_id"] for v in r if v["question_id"] == i and v["condition"][0] == a}


same = [i for i in d["U"] if members(i, "A") == members(i, "B") == members(i, "C")]
stats = read("paired_statistics.json")
metrics = rows("per_question_metrics.csv")
pvals = []
for m in stats:
    scores = rows(m + "_scores.csv")
    x = []
    for i, n in d["U"].items():
        s = {v["case_id"]: float(v["score"]) for v in scores if v["question_id"] == i}
        top = set(sorted(sorted(s), key=s.get, reverse=True)[:n])
        means = []
        for a in "ABC":
            sel = members(i, a)
            v = next(
                z
                for z in metrics
                if z["method"] == m and z["question_id"] == i and z["condition"][0] == a
            )
            p = statistics.mean(
                (
                    sum(t < s[k] for t in s.values())
                    + 0.5 * (sum(t == s[k] for t in s.values()) - 1)
                )
                * 100
                / 111
                for k in sel
            )
            means.append(statistics.mean(s[k] for k in sel))
            assert (
                abs(p - float(v["percentile"])) < 1e-12
                and abs(means[-1] - float(v["mean"])) < 1e-12
                and len(top & sel) / n == float(v["overlap"])
            )
        x.append(means[-1] - means[0])
    x = np.array(x)
    count = 0
    for start in range(0, 2**20, 8192):
        signs = 1.0 - 2 * (
            (np.arange(start, start + 8192)[:, None] >> np.arange(20)) & 1
        )
        count += int((abs(signs @ x) >= abs(sum(x)) - 1e-12).sum())
    pvals.append(count / 2**20)
    assert pvals[-1] == stats[m]["C-A"]["p"]
for m, p in zip(stats, multipletests(pvals, method="holm")[1]):
    assert p == stats[m]["C-A"]["holm_p"]
save(
    "audit.json",
    dict(
        status="PASS",
        metric_rows=180,
        identical_ABC=same,
        exact_p=pvals,
        holm_verified=True,
    ),
)
