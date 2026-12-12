"""Observed probes only: absolute scores vs within-task contrasts."""
from fractions import Fraction as F
import json,lzma,sys
from pathlib import Path
from itertools import combinations
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'observed_action_stream'))
from observe_id_join import read, source
from evaluate import digest, run_public
from slots import Circuit, visible


def solve(A,b):
    n=len(b)
    m=[row[:]+[t] for row,t in zip(A,b,strict=True)]
    for i in range(n):
        p=m[i][i]
        assert p>0
        m[i]=[v/p for v in m[i]]
        for j in range(n):
            if j!=i and (v:=m[j][i]):
                m[j]=[x-v*z for x,z in zip(m[j],m[i],strict=True)]
    return [r[-1] for r in m]


def design(fit,logs):
    c=Circuit('shared')
    raw=[]
    for (rid,o,*_),r in zip(fit,logs,strict=True):
        assert rid==r['task']
        contract,actions=visible(o)
        pairs=[]
        for a,verdict in zip((a for a in r['steps'] if a in 'ABCD'),r['probes'],strict=True):
            pairs.append((Counter(c.entries(contract,actions[a])),int(all(verdict))))
        raw.append(pairs)
    return c,raw


def analyze(data,test,mode,cut):
    c,raw=data
    vocab=sorted(set(k for row in raw for features,_ in row for k in features),key=repr)
    d=len(vocab)
    block=[key for key,z in vocab]
    A=[[F(2*int(i==j)) for j in range(d)] for i in range(d)]
    b=[F(0)]*d
    energy=F(0)
    for trial in raw:
        if mode=='omit_singletons' and len(trial)==1:
            continue
        features=[[F(m[k]) for k in vocab]+[F(y)] for m,y in trial]
        mean=[sum(t)/len(features) for t in zip(*features)]
        for r in features:
            if mode=='contrasts':
                r=[v-u for v,u in zip(r,mean)]
            else:
                r[-1]-=F(1,2)
            for i,val in enumerate(r[:-1]):
                if not val:
                    continue
                b[i]+=val*r[-1]
                for j,u in enumerate(r[:-1]):
                    A[i][j]+=val*u
            energy+=r[-1]**2
    edges=sorted(set(tuple(sorted((repr(block[i]),repr(block[j]))))
        for i,j in combinations(range(d),2) if block[i]!=block[j] and A[i][j]))
    used=[[a if not cut or block[i]==block[j] else F(0) for j,a in enumerate(r)] for i,r in enumerate(A)]
    w=solve(used,b)
    res=[sum(x*y for x,y in zip(r,w))-t for r,t in zip(A,b)]
    if not cut:
        assert not any(res)
    obj=(energy+sum(a*(r-z) for a,r,z in zip(w,res,b)))/2
    weights=dict(zip(vocab,w))
    outputs=[]
    for rid,o,*_ in test:
        text,actions=visible(o)
        scores={a:sum((weights.get(k,F(0)) for k in c.entries(text,code)),F(0))
                for a,code in actions.items()}
        best=[a for a in actions if scores[a]==max(scores.values())]
        outputs.append([rid,best[0] if len(best)==1 else None,[str(scores[a]) for a in 'ABCD']])
    return {'dimension':d,'edges':edges,'weights':[[repr(k),str(v)] for k,v in weights.items()],
            'loss':str(obj),'normal_residual_sq':str(sum(u*u for u in res)),'outputs':outputs}

def main(path):
    fit,test=source(path)
    q=Path(__file__).resolve().parent.parent/'observed_action_stream'
    last=json.loads(lzma.decompress(read(q/'LAST_RESULT.json.xz',
       '7315f1d095fd6005f3532f8d479896a2a679ef6227ab2469e5d28a70b03126d5')))
    data=design(fit,last['extended'])
    rules={mode+('_cut' if cut else ''):analyze(data,test,mode,cut)
           for mode in ['contrasts','absolute','omit_singletons'] for cut in [False,True]}
    frozen=digest(rules)
    cache={}
    old=json.loads(lzma.decompress(read(q/'ID_JOIN_RESULT.json.xz',
        'd700443862d06e3f3de537806b428239450bf0f7588b62a5bc71ba0657e9d68e')))
    for arm in old['arms'].values():
        for x in arm['select']:
            if x['choice'] is not None:
                cache[x['task'],x['choice']]=x['public']
    for rid,a,grades in last['additional_select_probes']:
        cache[rid,a]=grades
    probes=[]
    summary={}
    for name,r in rules.items():
        tried=correct=0
        for (rid,a,scores),(rid2,obs,*_) in zip(r['outputs'],test,strict=True):
            assert rid==rid2
            if not a:
                continue
            tried+=1
            if (rid,a) not in cache:
                cache[rid,a]=run_public(obs,a)
                probes.append([rid,a,cache[rid,a]])
            correct+=all(cache[rid,a])
        summary[name]=[len(r['edges']),tried,correct,2*tried+correct,r['loss'],r['normal_residual_sq']]
    assert frozen==digest(rules)
    print(json.dumps({'schema':'hepta.singleton-observations.v1','sealed':frozen,'fits':rules,
                 'summary':summary,'new_public_probes':probes,'new_encoder_calls':0,'new_users':0},indent=2))


if __name__=='__main__':
    main(Path(sys.argv[1]))
