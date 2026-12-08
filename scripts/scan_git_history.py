"""Read-only heuristic scan of reachable Git blobs. Never print matched bytes."""
import collections, json, re, subprocess, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def git(*a,**kw):return subprocess.check_output(['git','-C',str(root),*a],**kw)
patterns={
 'private_key':rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----',
 'openai_anthropic':rb'(?<![A-Za-z0-9_-])sk-(?:proj-|ant-api[0-9]+-|svcacct-)?[A-Za-z0-9_-]{32,}',
 'google_api':rb'AIza[0-9A-Za-z_-]{35}',
 'github_token':rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{45,})',
 'aws_access_key':rb'(?:AKIA|ASIA)[A-Z0-9]{16}',
 'credential_literal':rb'(?im)(?:OPENAI_API_KEY|ANTHROPIC_API_KEY|GEMINI_API_KEY|DEEPSEEK_API_KEY|GITHUB_TOKEN)\s*["\']?\s*[:=]\s*["\'][A-Za-z0-9_.~+/=-]{24,}["\']',
}
rx={k:re.compile(v) for k,v in patterns.items()}
refs=git('for-each-ref','--format=%(refname)','refs/remotes','refs/heads','refs/tags').splitlines()
objects=git('rev-list','--objects','--all').splitlines()
oid_paths={}
for line in objects:
    oid,_,path=line.partition(b' ')
    oid_paths.setdefault(oid,path)
meta=git('cat-file','--batch-check=%(objectname) %(objecttype) %(objectsize)',input=b'\n'.join(oid_paths)+b'\n')
blobs=[];skip_large=0
for line in meta.splitlines():
    oid,kind,size=line.split()
    if kind!=b'blob':continue
    if int(size)>32*1024*1024:skip_large+=1;continue
    blobs.append(oid)
hits=collections.Counter();text_count=binary_count=0;matched_blobs=0
with tempfile.TemporaryFile() as stdin:
    stdin.write(b'\n'.join(blobs)+b'\n');stdin.seek(0)
    proc=subprocess.Popen(['git','-C',str(root),'cat-file','--batch'],stdin=stdin,stdout=subprocess.PIPE)
    for oid in blobs:
        h=proc.stdout.readline().split()
        if len(h)!=3 or h[0]!=oid:raise RuntimeError('git blob stream mismatch')
        size=int(h[2]);data=proc.stdout.read(size);assert len(data)==size and proc.stdout.read(1)==b'\n'
        if b'\0' in data[:8192]:binary_count+=1
        else:text_count+=1
        # Scan bytes even for binary blobs; does not decompress nested archives.
        found=[name for name,r in rx.items() if r.search(data)]
        if found:matched_blobs+=1;hits.update(found)
    assert proc.wait()==0
result={'refs_scanned':len(refs),'blobs_scanned':len(blobs),'text_blobs':text_count,'binary_blobs_raw_bytes':binary_count,'skipped_over_32MiB':skip_large,'matched_blobs':matched_blobs,'pattern_counts':dict(hits),'limitations':'Heuristic only; nested compressed data, unreachable/deleted refs, GitHub Actions logs and actual secrets store are not inspected.'}
print(json.dumps(result,sort_keys=True))
# A hit is a candidate requiring private review, not proof of an active secret.
if matched_blobs:raise SystemExit(2)
