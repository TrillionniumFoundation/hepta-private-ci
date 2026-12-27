"""Fixed matched token and generation comparisons. Keep token IDs only on the host."""
from driver import *
import math
OUT=Path('generation')
GROUP=5
LENGTH=128
def groups(items):
    for j in range(0,len(items),GROUP):
        yield j,items[j:j+GROUP]

def choose(model,tok,rows):
    import torch
    x=batch(tok,[r['query'] for r in rows],False)
    z=next_token(model,x)
    # f64 only for scoring the fixed model output
    a=torch.log_softmax(z[:,15:25].double(),dim=-1)
    data=dict(logits=sha(z.numpy().tobytes()),inputs=sha(x['input_ids'].numpy().tobytes()),
              restricted=a.argmax(1).tolist(),argmax=z.argmax(1).tolist(),scores=a.tolist())
    return data

def generation(model,tok,rows,flag):
    x=batch(tok,[r['query'] for r in rows],flag)
    ids=greedy(model,x,LENGTH)
    return dict(inputs=sha(x['input_ids'].numpy().tobytes()),ids=ids)

def valid(path,context):
    x=json.loads(path.read_bytes())
    require(x['digest']==sha(pack(x['body'])) and x['body']['context']==context,'entry')
    return x['body']['result']

def emit(path,context,fn):
    if not path.exists():
        headroom()
        wall=time.monotonic_ns()
        cpu=time.process_time_ns()
        r=fn()
        result=dict(context=context,result=r,elapsed_ns=time.monotonic_ns()-wall,cpu_ns=time.process_time_ns()-cpu)
        store(path,dict(digest=sha(pack(result)),body=result))
    return valid(path,context)

def session(job):
    require(job in ('pilot','tokens','primary','single'),'job')
    model,tok,tensors,meta=boot()
    tasks=probes()
    config=dict(meta=meta,probe=sha(Path(__file__).read_bytes()),batch=GROUP,length=LENGTH)
    target=OUT if job!='pilot' else OUT/'pilot'
    store(target/'config.json',config)
    modes=['base','both'] if job=='primary' else (['lower','upper'] if job=='single' else list(ARMS))
    phases=['next'] if job=='tokens' else ['off','on']
    if job=='pilot':
        tasks=[dict(query=SMOKE+' '*i) for i in range(GROUP)]
        phases=['off'];modes=['base','both']
    first=choose(model,tok,tasks[:GROUP])
    record=[]
    for k in modes:
        with change(tensors,k) as hashed:
            for phase in phases:
                for j,rows in groups(tasks):
                    context=dict(config=sha(pack(config)),arm=k,phase=phase,j=j,weights=hashed)
                    path=target/f'{k}-{phase}-{j:02d}.json'
                    def fn():
                        if phase=='next':return choose(model,tok,rows)
                        return generation(model,tok,rows,phase=='on')
                    r=emit(path,context,fn)
                    if phase=='next' and k=='base' and j==0:require(r==first,'fresh consistency')
                    record.append([path.name,sha(path.read_bytes())])
                    print('recorded',k,phase,j,flush=True)
        headroom()
        require(first==choose(model,tok,tasks[:GROUP]),'restored forward')
    verify_assets()
    m=dict(job=job,inputs=sha(pack(config)),records=record,reloaded=first['logits'],
        base_verified=True,restored=True,activation=False)
    store(target/f'{job}.json',m)
    print(json.dumps(dict(digest=sha(pack(m)),records=len(record),job=job)),flush=True)

def outcome(ids,limit,thinking,tok,target):
    z=ids[:limit]
    ended=bool(z and z[-1] in END)
    finished=(THINK_END in z) if thinking else True
    tail=z[z.index(THINK_END)+1:] if thinking and finished else z
    s=tok.decode(tail[:-1] if ended else tail,skip_special_tokens=False).strip() if finished else ''
    digit=int(s) if len(s)==1 and s in '0123456789' else -1
    return dict(tokens=len(z),stop=int(ended),exit_think=int(finished),format=int(ended and digit!=-1),
       correct=int(ended and digit==int(target)))

def roll(rows):
    return {k:sum(r[k] for r in rows) for k in rows[0]}

def paired(x,y):
    return dict(gain=sum(int(j and not i) for i,j in zip(x,y,strict=True)),
         loss=sum(int(i and not j) for i,j in zip(x,y,strict=True)),
         both=sum(int(i and j) for i,j in zip(x,y,strict=True)),
         neither=sum(int(not i and not j) for i,j in zip(x,y,strict=True)))

def collect(extra=False):
    from transformers import AutoTokenizer
    verify_assets()
    tok=AutoTokenizer.from_pretrained(str(ROOT),local_files_only=True,trust_remote_code=False)
    tasks=probes()
    cfg=(OUT/'config.json').read_bytes()
    info=json.loads(cfg)
    require(info['probe']==sha(Path(__file__).read_bytes()) and info['meta']['code']==sha(Path('driver.py').read_bytes()),'binding')
    jobs=['tokens','primary']+(['single'] if extra else [])
    reports={}
    for job in jobs:
        bar=(OUT/(job+'.json')).read_bytes()
        r=json.loads(bar)
        require(r['inputs']==sha(cfg) and r['restored'] and r['base_verified'] and not r['activation'],'seal')
        require(all(sha((OUT/k).read_bytes())==v for k,v in r['records']),'invalid entry')
        reports[job]=dict(file=sha(bar),n=len(r['records']),forward=r['reloaded'])
    require(len(set(v['forward'] for v in reports.values()))==1,'cold reload')
    doc=dict(config=info,jobs=reports,next={},generation={},comparisons={})
    groupset=['all',*dict.fromkeys(x['kind'] for x in tasks)]
    obs={}
    weights={}
    inputs={}
    for k in ARMS:
        for phase in ['next','off','on']:
            if phase!='next' and not extra and k not in ('base','both'):continue
            raw=[];cpu=wall=0
            for j,rows in groups(tasks):
                path=OUT/f'{k}-{phase}-{j:02d}.json'
                item=json.loads(path.read_bytes())['body']
                m=weights.setdefault(k,item['context']['weights'])
                data=valid(path,dict(config=sha(cfg),arm=k,phase=phase,j=j,weights=m))
                prev=inputs.setdefault((phase,j),data['inputs'])
                require(prev==data['inputs'],'tokens')
                cpu+=item['cpu_ns'];wall+=item['elapsed_ns']
                if phase=='next':
                    for u,v,w in zip(data['restricted'],data['argmax'],data['scores'],strict=True):
                        a=int(tasks[len(raw)]['target'])
                        raw.append(dict(correct=int(u==a),top1=int(v==15+a),nll=-w[a]))
                else:raw.extend(data['ids'])
            require(len(raw)==len(tasks),'n')
            result=dict(n=len(raw),cpu_s=cpu/1e9,wall_s=wall/1e9,results={})
            for t in ([0] if phase=='next' else [16,64,128]):
                answers=raw if t==0 else [outcome(z,t,phase=='on',tok,u['target']) for z,u in zip(raw,tasks)]
                a={}
                for label in groupset:
                    sub=[q for q,u in zip(answers,tasks) if label=='all' or u['kind']==label]
                    s=roll(sub)
                    if t==0:s['nll']/=len(sub)
                    a[label]=s
                obs[k,phase,t]=[u['correct'] for u in answers]
                result['results'][str(t)]=a
            if phase=='next':doc['next'][k]=result
            else:doc['generation'][k+'_'+phase]=result
    for phase,ts in [('next',[0]),('off',[16,64,128]),('on',[16,64,128])]:
        for t in ts:
            for k in ARMS[1:]:
                if (k,phase,t) in obs:
                    doc['comparisons'][f'{phase}_{t}_base_to_{k}']=paired(obs['base',phase,t],obs[k,phase,t])
            if phase=='on':
                for k in ('base','both'):
                    doc['comparisons'][f'{k}_{t}_on_to_off']=paired(obs[k,'on',t],obs[k,'off',t])
    doc['tensors']=weights
    target=OUT/('report-extra.json' if extra else 'report.json')
    store(target,doc)
    print(json.dumps(dict(report=sha(pack(doc)),bytes=len(pack(doc)))))
if __name__=='__main__':
    if sys.argv[1] in ('score','extra'):collect(sys.argv[1]=='extra')
    else:session(sys.argv[1])
