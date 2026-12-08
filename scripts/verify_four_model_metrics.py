"""Recompute six frozen recommendation conditions and agreement for four judges; no network."""
import csv, json, itertools, random
from pathlib import Path
from statistics import mean
root=Path(__file__).resolve().parents[1]
d=root/'docs/perspective-omission-validation20-20261110'
r=json.loads((d/'rankings.json').read_text(encoding='utf-8'))
c=json.loads((root/'docs/perspective-selector-ablation-20261114/results.json').read_text(encoding='utf-8'))['per_question']
with (root/'results/four_model_grades.csv').open(encoding='utf-8') as f:
    rows=list(csv.DictReader(f))
models=('openai','claude','gemini','deepseek')
assert len(rows)==2240 and len({(x['question_id'],x['case_id']) for x in rows})==2240
assert all(int(x[m]) in range(4) for x in rows for m in models)
def score(ids,gold):
    h=len(set(ids)&gold)
    return (h/len(ids),h/len(gold) if gold else 0,2*h/(len(ids)+len(gold)))
def avg(xs):return tuple(map(mean,zip(*xs)))
out={}
for m in models:
    per={}
    for q in sorted(r):
        qr=[x for x in rows if x['question_id']==q]
        assert len(qr)==112
        gold={x['case_id'] for x in qr if int(x[m])>=2}
        s=r[q]['sets']; p=c[q]
        per[q]={'A':score(s['A_BASE'],gold),'B':score(s['B_MAIN'],gold),'C':score(s['C_REVIEW'],gold),'POOL':score(p['predictions']['POOL_ONLY_PTC'],gold),'SELECTED':score(p['predictions']['SELECTED_CARD_PTC'],gold),'RANDOM':avg([score(o['prediction'],gold) for o in p['random_options']])}
    out[m]={k:avg([v[k] for v in per.values()]) for k in next(iter(per.values()))}
    for k,v in out[m].items(): print(m,k,*[f'{a:.2%}' for a in v])
    for a,b in [('B','A'),('C','B'),('B','POOL'),('SELECTED','RANDOM')]:
        dif=[v[a][2]-v[b][2] for v in per.values()]
        rng=random.Random(20261123)
        boot=sorted(mean(rng.choices(dif,k=len(dif))) for _ in range(20000))
        print(m,f'{a}-{b}',f'{mean(dif)*100:.2f} pp',f'CI [{boot[499]*100:.2f}, {boot[19499]*100:.2f}] pp')
expected=json.loads((root/'results/four_model_verification.json').read_text(encoding='utf-8'))
for m in models:
    for k in out[m]:
        assert all(abs(a-b)<1e-10 for a,b in zip(out[m][k],expected['metrics'][m][k]))
for a,b in itertools.combinations(models,2):
    x=[int(t[a])>=2 for t in rows];y=[int(t[b])>=2 for t in rows]
    po=mean(u==v for u,v in zip(x,y));px=mean(x);py=mean(y);pe=px*py+(1-px)*(1-py)
    k=(po-pe)/(1-pe)
    assert abs(po-expected['pairs'][a+'/'+b][0])<1e-10 and abs(k-expected['pairs'][a+'/'+b][1])<1e-10
    print(a,b,f'agreement {po:.2%}',f'kappa {k:.3f}')
assert sum(len({t[m] for m in models})==1 for t in rows)==1311
assert sum(len({int(t[m])>=2 for m in models})==1 for t in rows)==1801
print('PASS: 8,960 grades; six conditions for four models; binary agreement.')
