"""Replay exact stored BGE-M3 vectors and original perspective code, without API calls."""
import hashlib, json, sys
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from ax_research.perspective_omission import build_variants
from ax_research.perspective_panels import query_text
d=root/'docs/perspective-omission-validation20-20261110'
s=root/'docs/perspective-panels-full112-20261109/stage4'
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
f=read(d/'rank-freeze.json')
assert sha(d/'vectors.npz')==f['vectors_sha256']
assert sha(d/'rankings.json')==f['rankings_sha256']
reg=read(root/'docs/dense-bm25-candidates-2026-10-27/case_registry.json')['cases']
cat=read(s/'catalog-expanded.json'); profiles=read(s/'profiles.json')
questions=read(d/'fresh-questions.json')['questions']
selections=read(d/'fresh-selections.json'); ranks=read(d/'rankings.json')
with np.load(d/'vectors.npz',allow_pickle=False) as a:
    texts=a['texts'].tolist(); vectors=a['vectors']
assert len(set(texts))==len(texts) and vectors.shape==(len(texts),1024)
assert np.isfinite(vectors).all() and np.allclose(np.linalg.norm(vectors,axis=1),1,atol=1e-5)
expected={r[f] for r in reg.values() for f in ('problem','task','context')}
for q in questions:
    expected.add(q['question'])
    expected.update(query_text(q['question'],c) for c in cat['cards'])
assert set(texts)==expected
bank=dict(zip(texts,vectors))
def score(p,t,ids):
    return {c:float(np.clip(bank[t]@bank[reg[c]['task']],-1,1)) for c in ids}
for q in questions:
    k=q['id']; question=q['question']; old=ranks[k]
    ptc={c:float(np.mean([bank[question]@bank[r[f]] for f in ('problem','task','context')])) for c,r in reg.items()}
    order=sorted(reg,key=lambda c:(-ptc[c],c))
    assert order==old['base_order'],(k,'baseline ordering')
    assert all(abs(ptc[c]-old['base_scores'][c])<1e-6 for c in reg),(k,'baseline score')
    actual=build_variants(selections[k],cat,profiles,reg,score,order)
    for name in ('sets','base5','main_cases','additional_cases','unique_budget','B_basic_fill'):
        assert actual[name]==old[name],(k,name)
    assert [p['id'] for p in actual['panels']['panels']]==[p['id'] for p in old['panels']['panels']]
    for a,b in zip(actual['panels']['panels'],old['panels']['panels']):
        assert [x['case_id'] for x in a['cases']]==[x['case_id'] for x in b['cases']],k
        assert all(abs(x['ordering_cosine']-y['ordering_cosine'])<1e-6 for x,y in zip(a['cases'],b['cases'])),k
    print(k, 'PASS', actual['unique_budget'])
print('PASS: all 20 baseline rankings, selected branches, and A/B/C recommendation sets reproduced from frozen vectors.')
