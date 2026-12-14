from data import external,prepare,norm,save,OUT
from run import assets
b,g=assets('cpu')
def length(r):return len(g(norm(r['query']),norm(r['case_text']),truncation=False)['input_ids'])
for r in sorted(external()[0],key=length):
    q,d=norm(r['query']),norm(r['case_text'])
    def size(tok,*args):return len(tok(*args,truncation=False)['input_ids'])
    if 512<size(g,q,d):
        a=prepare([r],b,g,'boundary')[0]
        s=a['d']
        assert q==a['q'] and d.startswith(s) and len(s)<len(d)
        assert max(size(b,s),size(g,q,s))<=512
        assert all(max(size(b,d[:j]),size(g,q,d[:j]))>512 for j in range(len(s)+1,len(d)+1))
        result=dict(original_tokens=size(g,q,d),pair_tokens=size(g,q,s),bge_tokens=size(b,s),query_preserved=True,longest_prefix=True)
        save(OUT/'boundary.json',result)
        print(result)
        break
else:raise AssertionError()
