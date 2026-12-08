"""Validate the original 104 request files; optionally execute ONE request with your own key."""
import argparse, hashlib, json, os, urllib.request, urllib.error
from pathlib import Path
root=Path(__file__).resolve().parents[1]
d=root/'docs/perspective-omission-validation20-20261110'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def verify():
    inventory=read(root/'prompts/request_inventory.json')
    files=inventory['files']; assert len(files)==104
    labels=read(d/'labels.json')
    reg=read(root/'docs/dense-bm25-candidates-2026-10-27/case_registry.json')['cases']
    qs={q['id']:q['question'] for q in read(d/'fresh-questions.json')['questions']}
    counts={'author':0,'fresh':0,'judge':0}
    for f in files:
        p=root/f['path']; data=p.read_bytes()
        assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==f['git_blob_sha'],p.name
        j=json.loads(data); b=j['body']; ident=j['id']; kind=ident.split('_')[0]
        counts[kind]+=1
        assert b['model']=='gpt-5.4' and b['instructions']==j['system']
        assert json.loads(b['input'])==j['payload']
        assert b['text']['format']['schema']==j['schema']
        assert set(b)<=set(('model','instructions','input','store','reasoning','max_output_tokens','text','temperature','seed'))
        if kind=='judge':
            _,q,batch=ident.split('_'); offset=int(batch[1:])*28
            ids=list(labels[q]['cases'])[offset:offset+28]
            assert len(ids)==len(j['payload']['cases'])==28
            assert j['payload']['question']==qs[q]
            for i,(cid,c) in enumerate(zip(ids,j['payload']['cases'])):
                assert c['position']==i
                assert all(c[f]==reg[cid][f] for f in ('problem','task','context'))
        elif kind=='fresh':assert j['payload']['question']==qs[ident.split('_')[1]]
    assert counts=={'author':4,'fresh':20,'judge':80}
    print('PASS: all 104 frozen requests, Git blob hashes, and 2,240 judge input positions.')
def prepare(j,provider):
    b=j['body']; model={'openai':'gpt-5.4','claude':'claude-sonnet-5-5','gemini':'gemini-3.1-pro-preview','deepseek':'deepseek-v4-pro'}[provider]
    system=j['system']; data=b['input']; schema=j['schema']; cap=b['max_output_tokens']
    if provider=='openai':
        return 'https://api.openai.com/v1/responses',{'Authorization':'Bearer '+os.environ['OPENAI_API_KEY']},b
    if not j['id'].startswith('judge_'):raise ValueError('Only the original OpenAI model authored questions and selected perspectives.')
    if provider=='claude':
        return 'https://api.anthropic.com/v1/messages',{'x-api-key':os.environ['ANTHROPIC_API_KEY'],'anthropic-version':'2023-06-01'},{'model':model,'system':system,'max_tokens':cap,'messages':[{'role':'user','content':data}],'output_config':{'format':{'type':'json_schema','schema':schema}}}
    if provider=='gemini':
        return 'https://generativelanguage.googleapis.com/v1beta/models/'+model+':generateContent',{'x-goog-api-key':os.environ['GEMINI_API_KEY']},{'systemInstruction':{'parts':[{'text':system}]},'contents':[{'role':'user','parts':[{'text':data}]}],'generationConfig':{'maxOutputTokens':cap,'responseMimeType':'application/json','responseJsonSchema':schema}}
    return 'https://api.deepseek.com/chat/completions',{'Authorization':'Bearer '+os.environ['DEEPSEEK_API_KEY']},{'model':model,'max_tokens':32768,'response_format':{'type':'json_object'},'messages':[{'role':'system','content':system},{'role':'user','content':data+'\n\nReturn JSON matching this output schema:\n'+json.dumps(schema,ensure_ascii=False)}]}
def main():
    p=argparse.ArgumentParser();p.add_argument('--request');p.add_argument('--provider',choices=['openai','claude','gemini','deepseek'],default='openai');p.add_argument('--execute',action='store_true');p.add_argument('--output',type=Path)
    a=p.parse_args()
    if not a.execute:verify();return
    if not a.request or not a.output:p.error('--execute requires --request and --output; API costs may apply.')
    if Path(a.request).name!=a.request or not a.request.endswith('.json'):p.error('Use a frozen request basename.')
    out=a.output.resolve()
    if out.is_relative_to(root):p.error('Write live responses outside the repository.')
    j=read(d/'planned-requests'/a.request);url,headers,body=prepare(j,a.provider)
    req=urllib.request.Request(url,data=json.dumps(body,ensure_ascii=False).encode(),headers={'Content-Type':'application/json',**headers},method='POST')
    try:
        with urllib.request.urlopen(req,timeout=850) as resp:result=json.load(resp)
    except urllib.error.HTTPError as e:raise SystemExit('HTTP error '+str(e.code)+'; no credentials or response body logged.')
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print('Saved response outside repository. Fresh results are not the original paper data.')
if __name__=='__main__':main()
