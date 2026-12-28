"""Cross-teacher evaluation. Frozen V1 models only, no training on V2 samples."""
from sources import *
from collections import defaultdict
def fit():
    data,_=dataset('dev')
    regs=json.loads((D/'dev.json').read_bytes())['selection']
    frozen=json.loads((D/'transfer.json').read_bytes())['domains']
    heads={}
    for dm,d in data.items():
        W={}
        for s in ('g','s','gs'):
            W[s]=direct(*mass(*d.batch(d.train(s))),regs[dm][s])
        W['logistic'],report=empirical(*d.batch(d.train()),regs[dm]['logistic'],kind='logistic')
        assert report['converged']
        assert sha(np.rint(W['gs']*2**24).astype('<i8').tobytes())==frozen[dm]['diag']['weights_sha']
        heads[dm]=(list(d.acts),W)
    return heads
def mapped(row,dm,c):
    xs=[];by={}
    for z in row['messages']:
        role=z['role']
        item={'role':role}
        if role in ('user','tool'):item['content']=z.get('content')or''
        if role=='assistant':
            if z.get('tool_calls'):
                calls=z['tool_calls'];c['extra_calls']+=len(calls)-1
                for arg in calls:by[arg['id']]=arg['name']
                item['tool_calls']=[{'function':{'name':arg['name']}}for arg in calls]
            elif z.get('content'):item['content']='reply marker'
        if role=='tool':
            item['name']=by.get(z['id'],'unknown')
            c['tool_missing_name']+=int(item['name']=='unknown')
        xs.append(item)
    yield from parse(dict(traj=xs),dm,c)
def score(records,y,pred,reply):
    assert len(records)==len(y)==len(pred)
    hit=(y==pred)
    eps=defaultdict(list)
    for j,(p,t,task,trial)in enumerate(records):eps[p,t,task,trial].append(j)
    cells=defaultdict(lambda:defaultdict(list));ed=[]
    for (p,t,task,trial),ids in eps.items():
        cells[p][t].append(float(hit[ids].mean()))
        ed.append(bool(hit[ids].all()))
    by={p:float(np.mean([np.mean(a)for a in g.values()]))for p,g in cells.items()}
    assert all(len(g)==3 for g in cells.values())
    teachers={t:float(np.mean([np.mean(g[t])for g in cells.values()]))for t in next(iter(cells.values()))}
    tool=y!=reply
    return dict(actions=len(hit),correct=int(hit.sum()),tool_count=int(tool.sum()),tool_correct=int(hit[tool].sum()),
          episodes=len(eps),exact=sum(ed),profiles=len(cells),per_teacher=teachers,balanced=float(np.mean(list(by.values()))),by=by)
def run():
    heads=fit()
    lookup=groups()
    out={};audit={};aggregate=defaultdict(lambda:defaultdict(dict))
    for dm,(acts,W)in heads.items():
        c=Counter()
        roster_cache[dm]=acts+(['get_flight_status']if dm=='airline'else[])
        content=[]
        for t,p,why,row in iterate(dm):
            c['archived_episodes']+=1
            split=lookup.get(p,'unlinked')
            ep=(p if split!='unlinked'else 'unknown/'+str(row['task_id']),t,row['task_id'],row['trial'])
            events=list(mapped(row,dm,c))
            for j,(px,a)in enumerate(events):
                content.append((split,dm,ep,j,px,a));c['unsupported']+=int(a not in acts)
            c['empty']+=int(not events)
        assert not any(v for k,v in c.items()if k.startswith('unknown_'))
        audit[dm]=dict(c)
        X=design(content);y=np.array([acts.index(r[5]) if r[5]in acts else -1 for r in content])
        pred={k:(X@w).argmax(1)for k,w in W.items()}
        pred['reply']=np.full(len(y),acts.index('reply'))
        out[dm]={}
        for split in ('test','train','dev','unlinked'):
            out[dm][split]={}
            for metric in ('all','after_open'):
                ids=[j for j,r in enumerate(content)if r[0]==split and not(metric=='after_open' and r[3]==0 and not r[4][4] and r[5]=='reply')]
                previous=[content[j][2]for j in ids]
                if not ids:continue
                scoped={}
                for k,u in pred.items():
                    r=score(previous,y[ids],u[ids],acts.index('reply'))
                    by=r.pop('by')
                    if split=='test':aggregate[metric][k].update(by)
                    scoped[k]=r
                scoped['unsupported']=int((y[ids]<0).sum())
                out[dm][split][metric]=scoped
        print(dm,audit[dm],out[dm]['test']['all']['gs'],flush=True)
        del content,X
    summary={}
    for name,g in aggregate.items():
        summary[name]=dict(means={k:np.mean(list(z.values()))for k,z in g.items()},pairs={k:paired(g['gs'],q)for k,q in g.items()})
    print(summary['all'])
    (ROOT/'test.json').write_text(json.dumps(dict(domains=out,audit=audit,summary=summary,plan_sha=sha((ROOT/'plan.json').read_bytes())),sort_keys=True,indent=1)+'\n')
if __name__=='__main__':run()
