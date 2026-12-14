"""Only frozen external inputs are visible to fitting."""

from pathlib import Path
import csv, json, hashlib, unicodedata
from collections import defaultdict
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "research/external-ml-dl-20261214"
OUT = Path("run61")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def checked(p, sha):
    b = p.read_bytes()
    require(
        hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest() == sha,
        str(p),
    )
    return b.decode("utf8")


def read(p):
    return json.loads(p.read_text())


def save(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, allow_nan=False, ensure_ascii=False))
    tmp.replace(p)


def table(p, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


CONFIG = BASE / "experiment_design/experiment_config.json"
C = json.loads(checked(CONFIG, "4af3b0db453a0f4bddb42c891353f61033ac292b"))
ML, Z, F = [C["models"][k] for k in ("ML_LR", "DL_ZERO", "DL_FT")]
LC = C["learning_curve"]


def rows(s):
    return list(csv.DictReader(s.splitlines(keepends=True)))


def validate(part, n):
    require(len(part) == n, "size")
    grouped = defaultdict(list)
    for r in part:
        require(
            all(
                r[k].strip()
                for k in (
                    "query_id",
                    "case_id",
                    "query",
                    "case_text",
                    "query_group",
                    "case_group",
                    "source",
                    "label_basis",
                )
            ),
            "blank",
        )
        grouped[r["query_id"]].append(r)
    for q, items in grouped.items():
        require(
            sorted(i["weak_label"] for i in items) == ["0", "1"]
            and len({i["case_id"] for i in items}) == 2
            and len({(i["query"], i["query_group"]) for i in items}) == 1,
            q,
        )
    require({r["case_id"] for r in part} == set(grouped), "partition targets")


def separate(a, b, excluded):
    def ids(t):
        return {
            r[k]
            for r in t
            for k in ("query_id", "case_id", "query_group", "case_group")
        }

    require(not ids(a) & ids(b) and not (ids(a) | ids(b)) & excluded, "leak")


def external():
    d = BASE / "final_v1"
    require(
        json.loads(
            checked(d / "manifest.json", "724a1925b5af145fec54a761803f51e6c2db6b49")
        )["version"]
        == "external-ax-weak-v1.0",
        "version",
    )
    quarantine = rows(
        checked(
            d / "quarantine_kdata25.csv", "2c00aa3f40d581a401a50d95696a939a4ad03168"
        )
    )
    excluded = {r["case_id"] for r in quarantine}
    require(len(excluded) == len(quarantine) == 25, "KDATA")
    pairs = rows(checked(d / "pairs.csv", "612bfd35663add3993d81b6e10e7f09da7a270a6"))
    parts = []
    for split in ["train", "validation"]:
        part = rows(checked(ROOT / C[split + "_path"], C[split + "_blob"]))
        validate(part, C[split + "_pairs"])

        def keys(t):
            return sorted((r["query_id"], r["case_id"], r["weak_label"]) for r in t)

        require(
            keys(part) == keys([r for r in pairs if r["split"] == split]),
            "pair manifest",
        )
        parts.append(part)
    separate(*parts, excluded)
    return parts


def norm(s):
    return unicodedata.normalize("NFC", s.replace("\r\n", "\n").replace("\r", "\n"))


def prefix(q, d, b, g):
    limit = C["input"]["max_tokens_per_model"]

    def fits(tok, *args):
        return len(tok(*args, truncation=False)["input_ids"]) <= limit

    require(fits(b, q) and fits(g, q, ""), "oversize query")
    # Token counts need not be monotone at subword boundaries.
    for n in range(len(d), -1, -1):
        if fits(b, d[:n]) and fits(g, q, d[:n]):
            return d[:n]
    raise ValueError("prefix")


def prepare(part, b, g, name):
    result = []
    log = []
    for r in part:
        q, d = map(norm, (r["query"], r["case_text"]))
        s = prefix(q, d, b, g)
        result.append(dict(r, q=q, d=s))
        log.append(
            dict(
                query=r["query_id"],
                case=r["case_id"],
                original=len(d),
                used=len(s),
                truncated=int(s != d),
            )
        )
    table(OUT / (name + "_lengths.csv"), log)
    return result
