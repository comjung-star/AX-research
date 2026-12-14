"""Run from a dedicated pilot directory with PYTHONPATH pointing to ax61."""
import sys, time, gc, resource
from pathlib import Path
import numpy as np
import torch, joblib
from data import external, prepare, F, ML, BASE, save, require, digest, OUT, table
from models import fit_lr, matrix, predict, gte, train_dl, files
from run import assets, timed

device = sys.argv[2]
stage = sys.argv[1]
torch.set_num_threads(4)
b, g = assets(device)
train, val = external()
# Fixed nine intact query pairs for a memory-bounded pilot, no model selection.
starts = [90,94,54,122,292,184,156,404,182]
tiny = [r for j in starts for r in train[j:j+2]]
assert all(a['query_id']==c['query_id'] and a['weak_label']!=c['weak_label']
           for a,c in zip(tiny[::2],tiny[1::2]))
t = prepare(tiny,b,g,'pilot_train')
v = prepare(val[:2],b,g,'pilot_validation')
report = dict(stage=stage, device=device, train_rows=len(t), validation_rows=len(v))
start = time.monotonic()
with timed('pilot_'+stage,device):
    if stage=='ml':
        x,z=matrix(t),matrix(v)
        assert x.shape==(18,2049) and np.array_equal(x,matrix(t))
        lr=fit_lr(x,t,ML['C_grid'][0])
        path=OUT/'pilot.joblib'
        joblib.dump(lr,path)
        scores=lr.decision_function(z)
        after=joblib.load(path).decision_function(z)
        report.update(features=list(x.shape),cache_equal=True,sha256=digest(path))
    elif stage=='dl':
        model=gte(device)
        baseline=predict(model,g,v)
        print("native inference",baseline,flush=True)
        title=(BASE/'experiment_design/EXPERIMENT_DESIGN.ko.md').read_text().splitlines()[0]
        ko=predict(model,g,[dict(q=title,d=v[0]['d'])])
        report.update(native=type(model).__name__,korean_title_finite=bool(np.isfinite(ko).all()))
        del model
        gc.collect()
        state={}
        def callback(epoch,m):
            state['scores']=predict(m,g,v)
            state['steps']=len(steps)
            m.save_pretrained(OUT/'pilot_gte')
        steps=[]
        def track(opt,args,kwargs):
            steps.append(float(opt.param_groups[0]['lr']))
        from torch.optim.optimizer import register_optimizer_step_post_hook
        # Page the two FP32 moment arrays to local disk in this CPU-only test.
        # Leave AdamW math, LR schedule, batch and gradients unchanged.
        import tempfile
        from torch.optim.optimizer import register_optimizer_step_pre_hook
        temp=tempfile.TemporaryDirectory(dir=OUT)
        def moments(opt,args,kwargs):
            print("step",len(steps)+1,"peak KiB",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
            if device!='cpu' or steps: return
            for i,p in enumerate(opt.param_groups[0]['params']):
                if p.grad is None: continue
                assert p.dtype==torch.float32 and p.is_contiguous()
                state=opt.state[p]
                assert not state
                state['step']=torch.tensor(0.)
                for key in ('exp_avg','exp_avg_sq'):
                    path=str(Path(temp.name)/(str(i)+key))
                    state[key]=torch.from_file(path,shared=True,size=p.numel(),dtype=p.dtype).view_as(p)
        pre=register_optimizer_step_pre_hook(moments)
        hook=register_optimizer_step_post_hook(track)
        try:
            train_dl(t,g,F['learning_rate_grid'][0],1,F['seeds'][0],callback,device=device)
        finally:
            hook.remove()
            pre.remove()
            temp.cleanup()
        assert len(steps)==2 and steps[1]>0
        gc.collect()
        scores=state['scores']
        after=predict(gte(device,OUT/'pilot_gte'),g,v)
        assert not np.array_equal(baseline,scores)
        report.update(step_lrs=steps,zero_logits=baseline.tolist(),checkpoint=files(OUT/'pilot_gte'))
    else:
        raise ValueError(stage)
    assert np.isfinite(scores).all() and np.allclose(scores,after,rtol=1e-5,atol=1e-6)
    report.update(logits=scores.tolist(),reload_delta=float(abs(after-scores).max()),
                  elapsed_seconds=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(OUT/(stage+'_pilot.json'),report)
    print(report)
