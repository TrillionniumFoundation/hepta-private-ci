"""Optional, opt-in permutation hypotheses. All known original keys bypass.
No evaluation labels, answers, graphs or ground-truth endpoints are consumed."""
from dataclasses import dataclass
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_history_witness import build,require


@dataclass(frozen=True,repr=False)
class Residual:
    witness: object
    ordered: tuple
    bag: tuple
    roles: tuple

    def candidate(self,form,mode='adjacent'):
        from film_adapt import keys
        raw,seq,roles=keys(form)
        if raw in self.witness.protected:return None
        if tuple(sorted(raw[1]))!=self.bag:return None
        if mode=='role_preserving':
            if roles!=self.roles:return None
        elif mode=='adjacent':
            diff=[i for i,(x,y) in enumerate(zip(self.ordered,raw[1])) if x!=y]
            if len(diff)!=2 or diff[0]+1!=diff[1]:return None
        elif mode!='bag':
            raise ValueError('mode')
        return self.witness.path

    def gate(self,form,allowed,current,mode='adjacent',only_empty=True):
        if only_empty and current is not None:return current
        p=self.candidate(form,mode)
        return p if p and allowed and p[0] in allowed else current


def from_witness(w,cohort):
    from film_adapt import keys
    support={keys(t) for _,t,p in cohort if p==w.path}
    contrary={keys(t) for _,t,p in cohort if p!=w.path}
    require(len(support)==len(contrary)==1,'single raw atom per side')
    raw,seq,roles=next(iter(support))
    anti=next(iter(contrary))
    bag=tuple(sorted(raw[1]))
    require(seq==anti[1]==w.key and bag!=tuple(sorted(anti[0][1])),'identifiable on raw bag')
    return Residual(w,raw[1],bag,roles)


def compile_residual(folder,train,pairs):
    return from_witness(*build(folder,train,pairs,True)[:2])
