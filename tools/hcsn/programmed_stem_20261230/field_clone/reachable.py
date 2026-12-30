"""Post hoc exact support union for every binary detector of width at most three."""
import sys
from collections import Counter
from pathlib import Path
from run import read_dev,pack,load
from slots import N

def all_masks(names,obs,bits,before,y):
    good=[i for i,z in enumerate(before) if z>0 and y[i]>0]
    bad=[i for i,z in enumerate(before) if z>0 and y[i]<0]
    groups={}
    for i,k in enumerate(bad):groups[obs[k][2]]=groups.get(obs[k][2],0)|(1<<i)
    # Independent truth tables, bit j is one when that row is still compatible.
    rows=[]
    for i in range(N):
        family=names[i].split('.')[0]
        a=sum(1<<j for j,k in enumerate(good) if bits[k]>>i&1)
        b=sum(1<<j for j,k in enumerate(bad) if bits[k]>>i&1)
        rows.append([(a,b,family),(((1<<len(good))-1)^a,((1<<len(bad))-1)^b,family)])
    found={name:Counter() for name in ('unary','pair','three','any_three')}
    for i,col in enumerate(rows):
        for u,v,f in col:
            if not v:continue
            if not u:found['unary'][v]+=1
            for j in range(i+1,N):
                for w,x,g in rows[j]:
                    use=x&v
                    if not use:continue
                    protect=u&w
                    if not protect:found['pair'][use]+=1
                    for k in range(j+1,N):
                        for p,q,h in rows[k]:
                            if protect&p:continue
                            hit=use&q
                            if not hit:continue
                            found['any_three'][hit]+=1
                            if 'language' in (f,g,h) and not f==g==h:
                                found['three'][hit]+=1
    def inspect(counter):
        summary={}
        for requirement in (1,2,3):
            total=0
            maximum=0
            n=patterns=0
            for mask,count in counter.items():
                if sum(bool(mask&v) for v in groups.values())<requirement:continue
                total|=mask
                maximum=max(maximum,mask.bit_count())
                n+=count
                patterns+=1
            summary[str(requirement)]=dict(patterns=patterns,detectors=n,best_single=maximum,union=total.bit_count())
        return summary
    out={k:inspect(v) for k,v in found.items()}
    for k,parts in [('joint',['unary','pair']),('triplet',['unary','pair','three'])]:
        all_supported=sum((found[z] for z in parts),Counter())
        out[k]=inspect(all_supported)
        assert out[k]['1']['patterns']==load('EDITS.json')[k]['possible_support_patterns']
        assert out[k]['2']['union']>=load('DEV.json')['stats'][k]['averted']
    return dict(positive=len(good),false_positive=len(bad),trajectories=len(groups),families=out)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    _,D,y,*_=read_dev(Path(sys.argv[1]).resolve())
    print(pack(all_masks(*D,y)).decode())
