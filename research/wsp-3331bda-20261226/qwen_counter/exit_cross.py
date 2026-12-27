"""Separate controlled exit experiment; no raw answers leave the inference host."""
from pathlib import Path
from counter import HERE,sha,encode,load,UPSTREAM,SLOTS,WEIGHTS,TASKS
from analyse import END,EXIT,CAP,table,tally
import itertools,sys,json,zlib

KEEP=64
REPLY=2
ARMS2=('base','both')
CELLS=('00','01','10','11')
METRICS=('first_digit','canonical','stop','format','correct','tokens')
EDGES=(('00','01'),('10','11'),('00','10'),('01','11'),('00','11'),('01','10'))


def request(rows,tok,up,batches,j,origin,suffix):
    import torch
    x=up.batch(tok,[row['query'] for row in rows],True)
    donor=batches[origin,'on',j]
    assert sha(x['input_ids'].numpy().tobytes())==donor['inputs']
    prefixes=[]
    for ids in donor['ids']:
        assert len(ids)>=KEEP and not set(ids[:KEEP]).intersection((*END,EXIT))
        prefixes.append(ids[:KEEP]+suffix)
    tail=torch.tensor(prefixes,dtype=x['input_ids'].dtype)
    mask=torch.ones_like(tail,dtype=x['attention_mask'].dtype)
    return dict(input_ids=torch.cat([x['input_ids'],tail],1),
                attention_mask=torch.cat([x['attention_mask'],mask],1)),prefixes


def response(up,tok,prefix,reply,target):
    assert len(reply) in (1,2) and not set(END).intersection(reply[:-1])
    assert len(reply)==2 or reply[-1] in END
    obs=up.outcome(prefix+reply,CAP,True,tok,str(target))
    brief=up.outcome(reply,2,False,tok,str(target))
    assert all(obs[k]==brief[k] for k in ('stop','format','correct'))
    first=int(reply[0]==15+target)
    canonical=int(first and len(reply)==2 and reply[1] in END)
    assert canonical<=obs['correct']
    return dict(first_digit=first,canonical=canonical,stop=obs['stop'],format=obs['format'],
                correct=obs['correct'],tokens=len(reply))


def decompose(data):
    n=len(data['00'])
    assert all(len(data[k])==n for k in CELLS)
    totals={k:tally(data[k]) for k in CELLS}
    effects={};paired={}
    for tag in METRICS:
        a,b,c,d=[totals[k][tag] for k in CELLS]
        second=[i[tag]-j[tag]-k[tag]+l[tag] for i,j,k,l in zip(*(data[x] for x in CELLS),strict=True)]
        effects[tag]=dict(twice_history=c-a+d-b,twice_answer=b-a+d-c,interaction=d-c-b+a,
            positive=sum(v>0 for v in second),negative=sum(v<0 for v in second))
        if tag!='tokens':
            paired[tag]={s+'_'+t:table([v[tag] for v in data[s]],[v[tag] for v in data[t]]) for s,t in EDGES}
    return dict(n=n,totals=totals,effects=effects,paired=paired)


def run(up):
    batches,provenance=load(up.OUT)
    model,tok,tensors,meta=up.boot()
    cfg=json.loads((up.OUT/'config.json').read_bytes())
    assert meta==cfg['meta'] and meta['tasks']==TASKS
    suffix=tok.encode('</think>\n\n',add_special_tokens=False)
    assert suffix[0]==EXIT and 1<=len(suffix)<=8 and suffix.count(EXIT)==1
    assert tok.decode(suffix,skip_special_tokens=False)=='</think>\n\n'
    assert not set(suffix).intersection(END)
    tasks=up.probes()
    assert len(tasks)==40
    for arm in ARMS2:
        for j in SLOTS:
            for ids in batches[arm,'on',j]['ids']:
                assert len(ids)>=KEEP and not set(ids[:KEEP]).intersection((*END,EXIT))
    calls=0
    steps=0
    answers={}
    same=[]
    for target_index,target_arm in enumerate(ARMS2):
        with up.change(tensors,target_arm) as weights:
            assert weights==WEIGHTS[target_arm]
            for origin_index,origin_arm in enumerate(ARMS2):
                cell=f'{origin_index}{target_index}'
                output=[]
                for j,group in up.groups(tasks):
                    up.headroom()
                    x,prefixes=request(group,tok,up,batches,j,origin_arm,suffix)
                    ids=up.greedy(model,x,REPLY)
                    calls+=1
                    steps+=max(map(len,ids))
                    for i,(before,after) in enumerate(zip(prefixes,ids,strict=True)):
                        output.append((before,after))
                assert len(output)==40
                answers[cell]=output
                print('sealed arm',cell,flush=True)
    assert calls==32 and steps<=64
    assert all(sha(z[0].tobytes())==h for z,h in zip(tensors,WEIGHTS['base'],strict=True))
    up.verify_assets()
    for i in range(40):
        assert all(answers[k+'0'][i][0]==answers[k+'1'][i][0] for k in ('0','1'))
        identical=answers['00'][i][0]==answers['10'][i][0]
        if identical:
            assert all(answers['0'+k][i][1]==answers['1'+k][i][1] for k in ('0','1'))
        same.append(int(identical))
    baseline={}
    for arm in ARMS2:
        for phase in ('off','on'):
            values=[z for j in SLOTS for z in batches[arm,phase,j]['ids']]
            baseline[arm,phase]=[up.outcome(z,CAP,phase=='on',tok,row['target'])['correct']
                                  for z,row in zip(values,tasks,strict=True)]
    scored={cell:[response(up,tok,p,r,int(q['target'])) for (p,r),q in zip(v,tasks,strict=True)]
            for cell,v in answers.items()}
    groups={}
    for tag in ('all',*dict.fromkeys(r['kind'] for r in tasks)):
        indices=[i for i,q in enumerate(tasks) if tag=='all' or q['kind']==tag]
        data={cell:[v[i] for i in indices] for cell,v in scored.items()}
        result=decompose(data)
        result['same_prefix']=sum(same[i] for i in indices)
        result['natural']={}
        for arm,cell in [('base','00'),('both','11')]:
            for phase in ('off','on'):
                result['natural'][phase+'_'+arm]=table([baseline[arm,phase][i] for i in indices],
                                                [r['correct'] for r in data[cell]])
        groups[tag]=result
    return dict(source=provenance,groups=groups,checks=dict(calls=calls,decode_steps=steps,restored=True,
                       prefix=KEEP,reply=REPLY,suffix_length=len(suffix),no_selection=True),
                scripts={k:sha((HERE/k).read_bytes()) for k in ['counter.py','analyse.py','exit_cross.py']})


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    assert all(sha(Path(k).read_bytes())==h for k,h in UPSTREAM.items())
    sys.path.insert(0,str(Path.cwd()))
    import probe
    data=run(probe)
    raw=encode(data)
    with Path(sys.argv[1]).open('xb') as f:
        f.write(zlib.compress(raw,9))
    print(json.dumps(dict(receipt=sha(raw),checks=data['checks'],
               correct={k:v['correct'] for k,v in data['groups']['all']['totals'].items()})))
