"""Independent file, policy-RNG, physical-moment and paired sampling audit of native control."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import random
import sys

import numpy as np
from review_deployment import decode,read,sha


def cells(paths,gram,kt,M):
    n=len(paths)
    modes=defaultdict(lambda:defaultdict(list))
    spent=[]
    for i,path in enumerate(paths):
        h=tuple(tuple(r) for r in path['history_word'])
        for depth,(a,_) in enumerate(h):modes[h[:depth]][a].append(i)
        modes[h]['stop'].append(i)
        spent.append(path['service_account']['spent_service_credits'])
    stop=1/(1+kt+(190-np.array(spent))/760)
    mass={}
    counts={}
    for h in sorted(modes,key=len,reverse=True):
        terms=np.zeros(len(M))
        counts[h]=np.zeros(len(M),dtype=int)
        for a,indices in modes[h].items():
            c=M[:,indices].sum(1)
            counts[h]+=c
            if a=='stop':terms+=M[:,indices]@stop[indices]
            else:
                z=sum(mass[ch] for ch in (h+((a,0),),h+((a,1),)) if ch in mass)
                assert np.array_equal(c,sum(counts[ch] for ch in (h+((a,0),),h+((a,1),)) if ch in counts))
                avg=np.divide(z,c,out=np.zeros_like(z),where=c>0)
                terms+=z/(1+avg/16)
        mass[h]=terms
    assert np.all(counts[()]==n)
    gram_sum=np.sum((M@gram)*M,axis=1)
    return n/mass[()], 1+(gram_sum-n)/(n*(n-1))-2*(M@kt)/n, 1+gram_sum/n**2-2*(M@kt)/n


def distances(rows,target):
    inputs=rows+[target]
    text=np.stack([x['text'] for x in inputs])
    D=np.count_nonzero(text[:,None,:]!=text[None,:,:],axis=-1).astype(float)
    for k,s in [('audio',32767),('image',255),('video',255)]:
        x=np.stack([o[k].ravel().astype(float) for o in inputs])
        assert x.shape[1]*float(np.abs(x).max())**2<2**50
        G=x@x.T
        v=G.diagonal()
        D+=(v[:,None]+v[None,:]-2*G)/(x.shape[1]*s*s)
    K=sum(np.exp(-D*c) for c in (50.,50./9,.5))/3
    return K[:-1,:-1],K[:-1,-1]


def main(t,retained,dest):
    dest.mkdir(exist_ok=False)
    target=decode(retained/'original-data/qualification/templates/config-000/media')
    rng=np.random.default_rng(0x6A0173)
    for kind,d,folds,arms in [('relaxed',t/'native-deployment-v1/real',[('matched',16),('fresh',64)],['feedback','static']),
        ('binding',t/'binding-native-deployment-v1/real',[('',128)],['feedback','fixed'])]:
        source=read(d/'RESULT.json')
        original=d/('FILES.json' if kind=='binding' else 'ORIGINALS.json')
        index=read(original)
        assert sha(original)==source.get('file_manifest',source.get('index_sha256'))
        assert set(index)=={v.relative_to(d).as_posix() for v in d.rglob('*') if v.is_file() and v not in (original,d/'RESULT.json')}
        for name,pin in index.items():
            if isinstance(pin,dict):b,he=pin['bytes'],pin['sha256']
            else:b,he=pin
            assert (d/name).stat().st_size==b and sha(d/name)==he
        result={'source_sha':sha(d/'RESULT.json'),'all_files':len(index),'all_bytes':sum((d/k).stat().st_size for k in index)}
        for fold,n in folds:
            M=np.concatenate([np.ones((1,n),dtype=int),rng.multinomial(n,np.ones(n)/n,size=2000)])
            all_values=[];random_count=0;all_streams=[];decision_count=0
            for arm in arms:
                pol=read(d/(arm+'.json' if kind=='binding' else 'POLICY-'+arm+'.json'))['rows']
                assert len(pol)==1111
                traces=[];obs=[];streams=[]
                for i in range(n):
                    p=d/fold/(f'seed-{i:03d}' if kind=='binding' else f'seed-{i:02d}')/arm
                    path=read(p/'PATH.json');traces.append(path)
                    streams.append(path['owned_streams'])
                    rr=random.Random(streams[-1]['policy_seed']);hist=[]
                    for step in range(len(path['history_word'])+1):
                        decision=read(p/f'DECISION-{step:02d}.json')
                        h=json.dumps(hist,separators=(',',':'))
                        row=pol[h]
                        assert decision['history_key']==h and row==decision['probability_numerators']
                        pos=[a for a in row if int(row[a])>0];assert sum(map(int,row.values()))==2**48
                        if len(pos)==1:
                            a=pos[0];assert decision['draw']['random_integer'] is None
                        else:
                            draw=rr.getrandbits(48);random_count+=1;total=0
                            assert str(draw)==decision['draw']['random_integer']
                            for a in ('shared','image','audio','video','text','stop'):
                                total+=int(row.get(a,0))
                                if draw<total:break
                        assert a==decision['action'];decision_count+=1
                        if a=='stop':assert step==len(path['history_word'])
                        else:
                            core=read(p/f'CORE-{step:02d}.json')
                            assert a==core['action'] and core['core_seed']==streams[-1]['core_seeds'][step]
                            hist.append([a,core['event_bit']])
                    assert hist==path['history_word']
                    assert path['service_account']['spent_service_credits']==65+sum(40 if a=='shared' else 25 for a,_ in hist)
                    x=decode(p/'media')
                    with np.load(p/'OBSERVATION.npz') as orig:assert all(np.array_equal(x[k],orig[k]) for k in x)
                    obs.append(x)
                all_streams.append(streams)
                G,k=distances(obs,target)
                vals=cells(traces,G,k,M)
                reported=(source['empirical'] if kind=='binding' else source['results'][fold])[arm]
                assert abs(vals[0][0]-reported.get('U_plugin',reported.get('U')))<3e-13
                assert abs(vals[2][0]-reported.get('R_V',reported.get('R')))<3e-13
                if kind=='binding':assert abs(vals[1][0]-reported['R_unbiased'])<3e-13
                all_values.append(vals)
            assert all_streams[0]==all_streams[1] and len({v['emission_seed'] for v in all_streams[0]})==n
            summary={}
            for k,a,b in zip(['recursive_U_plugin','joint_R_unbiased','joint_R_V'],*all_values):
                diff=a-b
                summary[k]={'fb_minus_fixed':float(diff[0]),'paired_percentiles_2p5_97p5':np.quantile(diff[1:],[.025,.975]).tolist()}
            summary['distribution_free_95_halfwidth_for_unbiased_risk_diff']=8*math.sqrt(math.log(40)/(2*n))
            summary['seed_count']=n;summary['draws']=random_count;summary['decisions']=decision_count
            result[fold or 'fresh']=summary
        p=dest/(kind+'.json');p.write_text(json.dumps(result,indent=2)+'\n');print(kind,result,flush=True)


if __name__=='__main__':main(*(Path(a) for a in sys.argv[1:]))
