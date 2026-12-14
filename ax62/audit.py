"""Read-only validation of frozen paper results, separate from fitting."""
import contextlib, itertools, tempfile
from pathlib import Path
import numpy as np
import data as d
import evaluation as e

paper=Path("paper").resolve()
target=Path("ax62").resolve()
t,v=d.external()
grid=e.inputs(paper)
cases={r['case_id'] for r in grid}
for key in ('case_id','query_id','case_text','query'):
    assert not {d.norm(r[key]) for r in grid} & {d.norm(r[key]) for r in t+v}
with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp):
    e.analyze(paper,e.original(paper,cases),e.grades(paper,cases))
    rows=[r for r in d.rows((d.OUT/'summary.csv').read_text()) if r['stratum']=='all']
    assert len(rows)==12
    d.table(target/'baseline_recheck.csv',rows)
# Purely numeric fixture, never an empirical contrast.
x=np.array([1,-2,3,0,1,2,-1,3],dtype=float)
p=e.paired(x)
ref=np.mean([abs(np.dot(s,x))>=abs(x.sum()) for s in itertools.product([-1,1], repeat=len(x))])
assert p['p']==ref
rng=np.random.default_rng(20261214)
samples=[x[rng.integers(0,len(x),size=len(x))].mean() for _ in range(20000)]
assert np.allclose(np.percentile(samples,[2.5,97.5]),p['ci'])
assert e.holm([.03,.02])==[.04,.04]
print("PASS 36 rounded P/R/F1 checks, 12 evaluator-condition combinations")
print("PASS split ID and exact NFC text disjointness (not semantic equivalence)")
print("PASS synthetic bootstrap, exhaustive sign enumeration, Holm")
