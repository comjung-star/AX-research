"""Independent checks of persisted outputs. Run from ax8."""

import json, csv, hashlib, statistics
from pathlib import Path
from scipy.stats import bootstrap
import numpy as np


def read(p):
    return json.loads(Path(p).read_bytes())


def rows(p):
    return list(csv.DictReader(open(p)))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


for k, h in read("final_verification.json")["hashes"].items():
    assert sha(k) == h
for k, h in read("input_manifest.json")["files"].items():
    assert sha("../" + k) == h
native = read("native_rankings.json")
match = read("matched_rankings.json")
labels = rows("../results/four_model_grades.csv")
sets = {}
for x in rows("budget_by_question.csv"):
    q, m, c = x["question"], x["model"], x["condition"]
    a = native[m][q]
    key = dict(A="A_BASE", B="B_MAIN", C="C_REVIEW")[c]
    base = a["base_order"]
    assert len(set(base)) == 112
    n = a["sets"][key]
    u = max(len(k[q]["sets"]["C_REVIEW"]) for k in native.values())
    assert len(n) == int(x["native"]) == a["unique_budget"]
    assert u == int(x["matched"])
    assert match[m][q][key] == (n + [i for i in base if i not in n])[:u]
    for mode, ids in [("matched", match[m][q][key]), ("native", n)]:
        assert len(set(ids)) == len(ids) and set(base[:5]) <= set(ids)
        if c != "A":
            assert set(a["main_cases"]) <= set(ids)
        if c == "C":
            assert set(a["additional_cases"]) <= set(ids)
        sets[mode, m, c, q] = set(ids)
assert len(sets) == 240
metrics = {}


def group(x):
    return tuple(x[k] for k in ("mode", "judge", "threshold", "model", "condition"))


for x in rows("per_question_metrics.csv"):
    mode, j, t, m, c = group(x)
    q = x["question"]
    pred = sets[mode, m, c, q]
    gold = {
        v["case_id"] for v in labels if v["question_id"] == q and int(v[j]) >= int(t)
    }
    tp = len(pred & gold)
    fp = len(pred - gold)
    fn = len(gold - pred)
    v = [tp / (tp + fp), tp / max(1, tp + fn), 2 * tp / (2 * tp + fp + fn)]
    assert max(abs(float(x[k]) - y) for k, y in zip(["P", "R", "F1"], v)) < 1e-12
    metrics.setdefault(group(x), {})[q] = v
assert len(metrics) == 96
for x in rows("summary.csv"):
    a = metrics[group(x)]
    assert len(a) == 20
    for i, k in enumerate(["P_pct", "R_pct", "F1_pct"]):
        assert (
            abs(float(x[k]) - 100 * statistics.mean(v[i] for v in a.values())) < 1e-10
        )
stats = read("paired_statistics.json")
for k, r in stats.items():
    if not r["primary"]:
        continue
    mode, j, t, _ = k.split("/")
    a, b = [metrics[mode, j, t, m, "B"] for m in ["BGE", "MiniLM"]]
    diff = np.array([a[q][2] - b[q][2] for q in a])
    ci = bootstrap(
        (diff,),
        np.mean,
        n_resamples=20000,
        method="percentile",
        rng=np.random.default_rng(20261217),
    ).confidence_interval
    assert np.allclose(np.array(ci) * 100, r["ci95_individual_pp"], rtol=0, atol=1e-10)
    print(k, r["delta_pp"], ci, r["p"], r["holm"])
print("PASS: hashes, 240 sets, 1920 P/R/F1 triples, 96 summaries, 4 primary CIs")
