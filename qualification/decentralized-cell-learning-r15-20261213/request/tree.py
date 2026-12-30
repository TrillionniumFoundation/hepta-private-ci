"""Compile a reply-dependent request policy on complete calibration responses."""
import json,sys,hashlib
from pathlib import Path
from collections import Counter,defaultdict
from functools import lru_cache
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'organize'))
from run import d,np,y,X,encode,streams

def train(f):
    _,blocks,_=list(d.splits(True))[f]
    outer=np.concatenate(blocks)
    link=outer[d.fold[outer]==(f%5+1)%5]
    alias=np.unique(X,axis=0,return_inverse=True)[1]
    fit=outer[(d.fold[outer]!=(f%5+1)%5)&~np.isin(d.prefix[outer],d.prefix[link])&~np.isin(alias[outer],alias[link])]
    heads=np.stack([d.scores(d.rebuild(fit[d.source[fit]==s]),link) for s in sorted(set(d.source[fit]))],axis=1)
    return list(zip(np.frombuffer(encode(heads,False),'u1').reshape(-1,3).astype(int).tolist(),y[link].astype(int).tolist()))

def context(s):
    names={0:0}
    return tuple((i,names.setdefault(v//9,len(names)),int(v%9>=4)) for i,v in sorted(s.items()))

def answer(s,op):
    if op=='stop':return 0
    if op!='vote':return s[op]//9
    if not s:return 0
    w=Counter()
    for v in s.values():w[v//9]+=2*(v%9)+1
    return min(w,key=lambda t:(-w[t],t))

def reward(a,b):return int(a==b)-int(b==0 and a!=0)

def fit(rows,cost,m):
    groups=defaultdict(list)
    for msg,label in rows:
        for mask in range(8):
            s={i:v for i,v in enumerate(msg) if mask>>i&1}
            groups[context(s)].append((msg,label,s))
    policy={}
    @lru_cache(None)
    def value(k):
        records=groups[k]
        opened=sorted(records[0][-1])
        choices=['stop','vote']+opened
        gains=[64*sum(reward(answer(s,op),label) for _,label,s in records) for op in choices]
        best=max(gains)
        action=('emit',choices[gains.index(best)])
        for i in range(3):
            if i in opened:continue
            kids={context({**s,i:msg[i]}) for msg,_,s in records}
            assert sum(len(groups[h]) for h in kids)==len(records)
            if any(len(groups[h])<m for h in kids):continue
            v=sum(value(h) for h in kids)-cost*len(records)
            if v>best:
                action=('query',i)
                best=v
        policy[k]=action
        return best
    target=value(())
    assert target==sum(64*reward(a,t)-cost*len(path) for msg,t in rows for a,path in [serve(policy,msg)])
    return policy

def serve(policy,mailbox):
    s={}
    while True:
        op,i=policy.get(context(s),('emit','vote'))
        if op=='emit':return answer(s,i),tuple(s)
        assert i in range(3) and i not in s
        s[i]=mailbox[i]
        assert 0<=s[i]<243

def check_unread(policy,mailbox):
    a,path=serve(policy,mailbox)
    class Guard:
        def __getitem__(self,k):
            assert k in path
            return mailbox[k]
    assert serve(policy,Guard())==(a,path)
    return a,path

def main():
    stats=defaultdict(Counter)
    roots=defaultdict(Counter)
    hashed=hashlib.sha256()
    for f,te,acts,buckets,msg in streams():
        calib=train(f)
        mail=np.frombuffer(msg,'u1').reshape(-1,3).astype(int).tolist()
        source=max(range(3),key=lambda i:sum(reward(v[i]//9,t) for v,t in calib))
        for cost in [0,1,4]:
            trees={m:fit(calib,cost,m) for m in (1,32)}
            for m,tree in trees.items():
                roots[str(cost)+'_'+str(m)][str(tree[()])]+=1
            for j,row in enumerate(mail):
                a=answer(dict(enumerate(row)),'vote')
                assert a==acts[j,5]
                pred={'one':(row[source]//9,[source]),'full':(a,[0,1,2]),
                  'agree':(a if sum(v//9==a for v in row)>=2 else 0,[0,1,2])}
                for m,tree in trees.items():pred[str(m)]=check_unread(tree,row)
                t=int(y[te[j]])
                for name,(v,path) in pred.items():
                    hashed.update(bytes([v,len(path),*path]))
                    k=stats[str(cost)+'_'+name]
                    k['hits']+=int(v==t)
                    k['false']+=int(t==0 and v!=0)
                    k['messages']+=len(path)
                    k['queries_'+str(len(path))]+=1
                    k['net64']+=64*reward(v,t)-cost*len(path)
    assert stats['1_full']['hits']==10459 and stats['1_agree']['hits']==10407
    return dict(results=stats,roots=roots,trace=hashed.hexdigest())

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(main(),indent=2,sort_keys=True))
