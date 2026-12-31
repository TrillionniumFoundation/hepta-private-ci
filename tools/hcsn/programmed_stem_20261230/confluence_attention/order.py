"""Post hoc four-event intervention. The goal is the most recently supplied source."""
from check import Hcsn,Lookup,freeze,events,reference,sha,DT,C,R,forward
from pathlib import Path
import numpy as np
import json,sys


def run(path):
    h=Hcsn(path,'child')
    attention=freeze(h.content(),True)
    table=Lookup(h.content())
    truth=reference(path,'child')
    # Two legitimate pairs. The first question is fixed, and both orientations have
    # the same preceding token multiset. Only the order of the two sources changes.
    i,j=np.triu_indices(8,k=1)
    n=len(i)*24*128
    same=0;different_bits=0
    results={}
    peak_correct=0;peak_ties=0
    def add(key,score,correct):
        groups=len(correct)//2
        live=(abs(score)>=.9).all(1)
        signs=(score>0)!=(correct>0)
        hit=~signs.any(1)&live
        d=results.setdefault(key,dict(n=0,right=0,wrong=0,silent=0,both=0,
                                    pair_delta=0.,changed_order_decisions=0))
        d['n']+=len(live)
        d['right']+=int(hit.sum())
        d['wrong']+=int(live.sum()-hit.sum())
        d['silent']+=int((~live).sum())
        d['both']+=int((hit[:groups]&hit[groups:]).sum())
        d['pair_delta']=max(d['pair_delta'],float(np.max(abs(score[:groups]-score[groups:]))))
        decision=np.where(abs(score)>=.9,np.sign(score),0)
        d['changed_order_decisions']+=int((decision[:groups]!=decision[groups:]).any(1).sum())
    for start in range(0,n,128):
        k=np.arange(start,min(n,start+128))
        tag=k//(28*128);slot=k%128
        first=i[k//128%28];last=j[k//128%28]
        previous=np.r_[first,last];recent=np.r_[last,first]
        now=((np.tile(tag,2)*8+recent)*128+np.tile(slot,2))
        seq=np.concatenate((events(previous*128),events(now)),axis=1)
        original=truth[now]
        different=(original[:len(k)]>0)!=(original[len(k):]>0)
        same+=int((~different.any(1)).sum())
        different_bits+=int(different.sum())
        add('tied_no_position',attention.forward(seq,last=True),original)
        add('tied_position',attention.forward(seq,last=True,age=True),original)
        add('shared_hcsn',h.active(seq),original)
        boundaries,_=h.state(seq)
        chosen=boundaries.argmax(1)
        tied=(boundaries==boundaries.max(axis=1,keepdims=True)).sum(1)!=1
        peak_correct+=int(((chosen==recent)&~tied).sum())
        peak_ties+=int(tied.sum())
        estimated=np.zeros_like(seq[:,-2:])
        estimated[np.arange(len(chosen)),0,chosen]=1
        estimated[:,1]=seq[:,-1]
        y=h.contracted(estimated)
        y[tied]=0
        add('hcsn_peak_recode',y,original)
        add('last_pair_table',table.bits(seq[:,-2:]),original)
    for key,d in results.items():
        assert d['n']==2*n==d['right']+d['wrong']+d['silent']
    assert results['tied_no_position']['right']<=n+same
    assert results['last_pair_table']['right']==2*n
    return dict(ordered_sequences=2*n,unordered_pairs=n,identical_targets=same,
                permutation_invariant_upper_bound=n+same,per_bit_mistake_lower_bound_if_forced=different_bits,
                peak_source_correct=peak_correct,peak_source_ties=peak_ties,results=results)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])/'confluence'),indent=1,sort_keys=True))
