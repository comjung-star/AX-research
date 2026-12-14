"""Guard regression tests without loading weights or evaluation data."""
from unittest.mock import patch
from argparse import Namespace
import tempfile,contextlib,sys
from pathlib import Path
from data import OUT,save,read
import run,evaluation

with tempfile.TemporaryDirectory() as tmp,contextlib.chdir(tmp),patch.object(run,'assets',return_value=(None,None)),patch.object(evaluation,'inputs') as access:
    OUT.mkdir()
    for n in ['environment.lock','gte.json','bge.json']:
        save(OUT/n,{})
    save(OUT/'smoke.json',run.signature())
    with patch.object(sys,'argv',['run.py','evaluate']):
        try: run.main()
        except FileNotFoundError as err: assert err.filename.endswith('checkpoint_manifest.json')
        else: raise AssertionError('missing freeze accepted')
    assert read(OUT/'failures.json')[0]['stage']=='evaluate'
    assert read(OUT/'execution_log.json')[0]['success'] is False
    save(OUT/'checkpoint_manifest.json',{'hash':'wrong'})
    with patch.object(run,'checkpoint',return_value={'hash':'expected'}):
        try: run.execute(Namespace(stage='evaluate',device='cpu',paper=Path('absent')))
        except ValueError as err: assert str(err)=='checkpoint drift'
        else: raise AssertionError('bad lock accepted')
    access.assert_not_called()
    print('PASS missing and altered checkpoint rejected before evaluation input, failure and execution logs checked')
