"""Exact ex-post four-gain ceiling for the newly generated panel. No label used by inference."""
from collections import Counter,defaultdict
from pathlib import Path
import sys,tempfile,hashlib,json
from run_scope import hashes,LOCK,HERE,address,generate,evaluate,generations,ALL
from editor import Q,inequalities,ceil
from scope import g


def target_band(p,i):
    # Every rival's slope in the normal channel is no larger than the target's.
    # Setting k0=Q therefore cannot lose any correct case in this panel.
    m=p.strength[i] if p.channel[i]==0 else 0.
    assert all(z<=m for z,t in zip(p.strength,p.channel) if t==0)
    distinct={k for k,z in zip(p.channel,p.strength) if k and z}
    assert len(distinct)<=1
    col=next(iter(distinct),1)
    low,high=0,Q
    for s,t,a,b,h in inequalities([(p,i)],4):
        c=a*int(s==col)-b*int(t==col)
        r=h-Q*(a*int(s==0)-b*int(t==0))
        if c>0:low=max(low,ceil(r,c))
        elif c<0:high=min(high,(-r)//(-c))
        elif r>0:return col,None
    if low>high:return col,None
    for x in (low-1,low,high,high+1):
        if 0<=x<=Q:
            gains=[Q,0,0,0];gains[col]=x
            assert (p.winner(gains)==i)==(low<=x<=high)
    return col,(low,high)


def peak(rows):
    weights=[Q]
    counts=[]
    for col in (1,2,3):
        markers=Counter({0:0,Q+1:0})
        for k,v,_,_ in rows:
            if k==col and v is not None:
                markers[v[0]]+=1
                markers[v[1]+1]-=1
        sweep=0
        top=-1
        pick=None
        for t in sorted(markers):
            sweep+=markers[t]
            if t<=Q and sweep>top:pick,top=t,sweep
        weights.append(pick);counts.append(top)
    measured=sum(p.winner(weights)==i for _,_,p,i in rows if i is not None)
    assert measured==sum(counts)
    return dict(n=len(rows),oracle=measured,example=weights,
          impossible=sum(v is None for k,v,p,i in rows),eligible=sum(i is not None for k,v,p,i in rows))


def main():
    tempfile.tempdir=str(HERE)
    assert hashes()==json.loads(LOCK.read_bytes())
    source=json.loads((HERE/'RESULT.json').read_bytes())
    digest=hashlib.sha256(LOCK.read_bytes()).digest()
    seed=int.from_bytes(digest[:7],'big')
    rows=defaultdict(list)
    counts=defaultdict(lambda:defaultdict(Counter))
    views={}
    recompute=hashlib.sha256()
    for case in generate(seed):
        text,q,y,panel,key=[case[k] for k in ('text','q','target','panel','key')]
        if key not in views:views[key]=generations(key)[-1]
        scores,_,f=evaluate(text,q,views[key])
        assert not f.empty
        idx=f.target(y) if y else None
        col,v=target_band(f.profile,idx) if y else (1,None)
        target=address(text,y)
        tags=['all',panel,panel+'/case/'+case['label'],panel+'/target/'+('given' if y else 'absent'),
              panel+'/interference/'+str(case['length']),panel+'/key/'+key]
        for tag in tags:
            rows[tag].append((col,v,f.profile,idx))
            for arm,p in scores.items():
                counts[tag][arm].update(n=1,hit=int(p==target),reject=int(p==(-1,-1)))
        recompute.update(g.pack([case,scores]))
    assert source['new']['trace']==recompute.hexdigest()
    for name in ('all','paired','alone'):
        for arm in ALL:
            assert all(source['new']['groups'][name][arm][k]==v for k,v in counts[name][arm].items())
    oracles={k:peak(v) for k,v in rows.items() if '/case/' not in k}
    report=dict(lock=digest.hex(),trace=recompute.hexdigest(),oracles=oracles,counts=counts)
    with Path(sys.argv[1]).open('x') as out:out.write(json.dumps(report,sort_keys=True,indent=1)+'\n')


if __name__=='__main__':
    assert __debug__
    main()
