"""Offline reproduction of question-macro metrics from frozen data. No API calls."""
import json
from pathlib import Path
from statistics import mean
ROOT = Path(__file__).resolve().parents[1]
D = ROOT / 'docs/perspective-omission-validation20-20261110'
def read(p):
    return json.loads(p.read_text(encoding='utf-8'))
cases = read(ROOT/'docs/dense-bm25-candidates-2026-10-27/case_registry.json')['cases']
sources = read(ROOT/'docs/core-preserved-e-validation-2026-11-07/source_registry.json')
questions = read(D/'fresh-questions.json')['questions']
labels = read(D/'labels.json')
ranks = read(D/'rankings.json')
control = read(ROOT/'docs/perspective-selector-ablation-20261114/results.json')
assert len(cases) == len(sources) == 112 and set(cases) == set(sources)
assert len({s['source_url'] for v in sources.values() for s in v['sources']}) == 84
assert len(questions) == 20
def score(pred, gold):
    assert len(set(pred)) == len(pred) and set(pred) <= set(cases)
    h = len(set(pred) & gold)
    return (h/len(pred) if pred else 0, h/len(gold) if gold else 0,
            2*h/(len(pred)+len(gold)) if len(pred)+len(gold) else 0)
def average(rows):
    return tuple(mean(col) for col in zip(*rows))
values = {}
for q in questions:
    k = q['id']
    ls = labels[k]['cases']
    assert set(ls) == set(cases) and all(v['grade'] in (0,1,2,3) for v in ls.values())
    gold = {i for i,v in ls.items() if v['grade'] >= 2}
    row = ranks[k]['sets']
    p = control['per_question'][k]
    assert len(row['A_BASE']) == len(row['B_MAIN']) == len(row['C_REVIEW']) == p['U']
    for m in ('A_BASE','B_MAIN','C_REVIEW'):
        values.setdefault(m,[]).append(score(row[m],gold))
    for m in ('POOL_ONLY_PTC','SELECTED_CARD_PTC'):
        values.setdefault(m,[]).append(score(p['predictions'][m],gold))
    values.setdefault('RANDOM_CARD_PTC',[]).append(average([score(o['prediction'],gold) for o in p['random_options']]))
expected = {'A_BASE':.3106713593330466,'B_MAIN':.3621111355607837,'C_REVIEW':.3726286256437264,'POOL_ONLY_PTC':.36082891158025054,'SELECTED_CARD_PTC':.3628488537553708,'RANDOM_CARD_PTC':.3279816848517298}
for m, rows in values.items():
    a,b,c = average(rows)
    assert abs(c-expected[m]) < 1e-10, (m,c)
    print(f'{m:24} Precision={a:.4%} Recall={b:.4%} F1={c:.4%}')
print('PASS: 112 cases, 84 URLs, 20 questions, 2240 OpenAI labels; six frozen conditions.')
