from data import OUT, LC, ML, F, require, table, save, read
from models import matrix, labels, fit_lr, predict, train_dl
from sklearn.metrics import roc_auc_score
import numpy as np
import hashlib, joblib, shutil
from collections import defaultdict


def subset(t, seed, f):
    groups = defaultdict(set)
    for r in t:
        groups[r["query_group"]].add(r["query_id"])
    order = sorted(
        groups, key=lambda g: hashlib.sha256(f"{seed}|{g}".encode()).digest()
    )
    sizes = np.cumsum([len(groups[g]) for g in order])
    keep = set(order[: 1 + np.argmin(abs(sizes - f * sizes[-1]))])
    return [i for i, r in enumerate(t) if r["query_group"] in keep]


def metrics(t, s):
    require(len(t) == len(s) and np.isfinite(s).all(), "invalid validation")
    pairs = defaultdict(dict)
    for r, v in zip(t, s):
        pairs[r["query_id"]][int(r["weak_label"])] = float(v)
    y = labels(t)
    return dict(
        acc=float(
            np.mean([(p[1] > p[0]) + 0.5 * (p[1] == p[0]) for p in pairs.values()])
        ),
        auc=float(roc_auc_score(y, s)),
        bce=float(np.logaddexp(0, (1 - 2 * y) * s).mean()),
    )


def choose(scores):
    return min(scores, key=lambda k: (-np.mean(scores[k]), k))


def tune(kind, t, v, tok):
    scores = defaultdict(list)
    log = []
    if kind == "ml":
        x, z = matrix(t), matrix(v)
        for c in ML["C_grid"]:
            model = fit_lr(x, t, c)
            res = metrics(v, model.decision_function(z))
            scores[c].append(res["acc"])
            log.append(dict(C=c, **res))
            if choose(scores) == c:
                joblib.dump(model, OUT / "lr.joblib")
    else:
        for lr in F["learning_rate_grid"]:
            for seed in F["seeds"]:

                def record(epoch, m):
                    res = metrics(v, predict(m, tok, v))
                    scores[epoch, lr].append(res["acc"])
                    log.append(dict(epoch=epoch, lr=lr, seed=seed, **res))
                    # Retain all candidates until the three-seed means are known.
                    m.save_pretrained(
                        OUT / "candidates" / str(lr) / str(epoch) / str(seed)
                    )

                train_dl(t, tok, lr, max(F["epochs"]), seed, record)
        e, rate = choose(scores)
        shutil.copytree(OUT / "candidates" / str(rate) / str(e), OUT / "selected")
    table(OUT / (kind + "_selection.csv"), log)
    save(OUT / (kind + "_choice.json"), choose(scores))


def diagnose(values):
    gain = float(np.mean(values[1]) - np.mean(values[0.75]))
    sd = float(np.std(values[1], ddof=1))
    return dict(
        gain=gain,
        full_sd=sd,
        flag=bool(
            gain > 0.05 + 1e-12 or sd > 0.05 + 1e-12 or np.mean(values[1]) <= 0.5
        ),
    )


def curves(t, v, tok):
    log = []
    report = {}
    x, z = matrix(t), matrix(v)
    for kind in ("ml", "dl"):
        setting = read(OUT / (kind + "_choice.json"))
        values = defaultdict(list)
        for f in LC["fractions"]:
            for seed in LC["seeds"]:
                idx = subset(t, seed, f)
                a = [t[i] for i in idx]
                if kind == "ml":
                    model = fit_lr(x[idx], a, setting)
                    tr, va = model.decision_function(x[idx]), model.decision_function(z)
                else:
                    e, rate = setting
                    result = []

                    def final(epoch, m):
                        if epoch == e:
                            result.extend([predict(m, tok, a), predict(m, tok, v)])

                    train_dl(a, tok, rate, e, seed, final)
                    tr, va = result
                u, w = metrics(a, tr), metrics(v, va)
                values[f].append(w["acc"])
                log.append(
                    dict(
                        model=kind,
                        fraction=f,
                        seed=seed,
                        pairs=len(a),
                        queries=len({r["query_id"] for r in a}),
                        cases=len({r["case_id"] for r in a}),
                        gap=u["acc"] - w["acc"],
                        **{"train_" + k: j for k, j in u.items()},
                        **{"validation_" + k: j for k, j in w.items()},
                    )
                )
            for row in log[-len(LC["seeds"]) :]:
                row.update(mean=np.mean(values[f]), sd=np.std(values[f], ddof=1))
            table(OUT / "validation_learning_curves.csv", log)
        report[kind] = diagnose(values)
    save(OUT / "diagnostic.json", report)
