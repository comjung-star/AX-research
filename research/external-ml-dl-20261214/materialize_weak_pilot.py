"""Materialize and validate committed weak pair IDs; no gold relevance labels."""
import argparse, csv, json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent

def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def norm(s): return " ".join((s or "").split()).lower()
def tokens(s): return {t for t in re.findall(r"[a-z0-9]+", norm(s)) if len(t)>2}
def jaccard(a,b):
    x,y=tokens(a),tokens(b)
    return len(x&y)/max(1,len(x|y))

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--output",required=True,type=Path); args=ap.parse_args()
    cases={r["pstw_id"]:r for r in read(ROOT/"eu_native_candidates.csv")}
    pairs=read(ROOT/"weak_pairs.csv")
    manifest=json.loads((ROOT/"weak_pilot_manifest.json").read_text(encoding="utf-8"))
    assert len(pairs)==manifest["pairs"]
    out={"train":[],"validation":[]}; ids={k:set() for k in out}; groups={k:set() for k in out}; seen=set()
    for p in pairs:
        a,b=cases[p["query_pstw_id"]],cases[p["case_pstw_id"]]; split=p["split"]; label=int(p["weak_label"])
        assert a["provisional_split"]==b["provisional_split"]==split
        assert a["group_id"]==p["query_group_id"] and b["group_id"]==p["case_group_id"]
        k=(a["pstw_id"],b["pstw_id"]); assert k not in seen; seen.add(k)
        q,c=a["candidate_query_verbatim"],b["candidate_case_remainder"]; assert q.strip() and c.strip()
        if label==1: assert k[0]==k[1]
        else:
            assert k[0]!=k[1] and a["group_id"]!=b["group_id"]
            assert all(norm(a[f]) and norm(b[f]) and norm(a[f])!=norm(b[f]) for f in ("source_function","source_application","source_ai_class"))
            assert jaccard(q,c)<=0.10
        ids[split].update(k); groups[split].update((a["group_id"],b["group_id"]))
        out[split].append(dict(query_id=k[0],case_id=k[1],query=q,case_text=c,weak_label=label,label_basis=p["label_basis"]))
    assert not ids["train"]&ids["validation"] and not groups["train"]&groups["validation"]
    for split,rows in out.items():
        assert rows and sum(r["weak_label"] for r in rows)*2==len(rows)
        assert len(rows)==sum(manifest["counts"][split].values())
    args.output.mkdir(parents=True,exist_ok=True)
    for split,rows in out.items():
        with (args.output/(split+".csv")).open("w",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(json.dumps({k:len(v) for k,v in out.items()}))

if __name__=="__main__": main()
