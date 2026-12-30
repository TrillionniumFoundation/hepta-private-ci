"""Prospective tighter budgets. Published Policy unchanged, independent seed offset 100."""
from pathlib import Path
import sys,json,hashlib
from functools import lru_cache
from fractions import Fraction as F
from collections import Counter
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import risk_model as r
import risk_cases as env
from risk_bounds import ALPHA,Z,tail,timeout

CAPS=(200,224,240,256,300,440)
REPS=range(100,104)
THRESHOLD=ALPHA/(1+ALPHA)


@lru_cache(maxsize=None)
def reserve(m,k):
    c=m*r.HIGH
    while timeout(c,m)+k*Z**4>THRESHOLD:c+=1
    return c


def certify(arm,cap):
    if arm=='majority':return cap>=r.MAJ*40
    if arm=='wald':return cap>=reserve(40,40)
    if arm=='wald_shared':return cap>=reserve(56,56)
    return cap>=reserve(40,66)


class Reserved(r.Policy):
    """The remaining high-confidence fallback shrinks once A is certified."""
    def __init__(self,parent,arm,cap):
        if not certify(arm,cap):raise ValueError('no coverage proof for requested arm and cap')
        self.cap=cap
        self.limit=(cap-reserve(40,66),cap-reserve(20,66))
        # Do not pay for a stage which cannot even poll all 16 unchanged rows.
        if arm in ('cycle','adaptive') and self.limit[0]<32:arm='wald'
        super().__init__(parent,'cycle' if arm=='adaptive' else arm)
        if arm=='cycle':self.limit=(self.limit[0],)*2

    def _bit(self,edge,i,j,tag):
        if self.speculative and self.calls>=self.limit[edge]:
            self.flags['reserve_'+str(edge)]+=1
            raise r.Restart('reserve')
        if self.calls>=self.cap:raise r.Refuse('budget')
        self.spent[tag]+=1
        return (yield (edge,i,j))


def spec():
    return dict(sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          base=hashlib.sha256((ROOT/'risk_protocol.json').read_bytes()).hexdigest(),
          budgets=CAPS,reps=list(REPS),scenes=env.SCENES,one_step=True,
          percent=3,procedures=['majority','wald','wald_shared','cycle','adaptive'],
          alpha=str(ALPHA),threshold=str(THRESHOLD),skip='if no proof',service_actions=0)


def main():
    p=spec()
    raw=(ROOT/'risk_reserve_protocol.json').read_bytes()
    if json.loads(raw)!=json.loads(json.dumps(p)):raise ValueError('unfrozen')
    scores={}
    for cap in CAPS:
        scores[cap]={}
        for arm in p['procedures']:
            if not certify(arm,cap):continue
            stats=Counter(attempts=0,wrong=0,reject=0,cost=0,maximum=0,fast_skipped=0)
            for scene in env.SCENES:
                for rep in REPS:
                    for _,old,target,noise in env.stream(scene,rep,3):
                        s=Reserved(old,arm,cap)
                        while s.next_query() is not None:
                            e,i,j=s.next_query()
                            s.observe((target[e][i]==j)^noise[s.calls])
                        stats.update(s.flags)
                        stats['attempts']+=1
                        stats['wrong']+=s.mapping() is not None and s.mapping()!=target
                        stats['reject']+=s.mapping() is None
                        stats['fast_skipped']+=arm in ('cycle','adaptive') and s.arm=='wald'
                        stats['cost']+=s.calls
                        stats['maximum']=max(stats['maximum'],s.calls)
                        if s.calls>cap:raise ValueError('budget')
            stats['mean']=round(stats['cost']/stats['attempts'],6)
            scores[cap][arm]=stats
    return dict(protocol=hashlib.sha256(raw).hexdigest(),scores=scores,
        sufficient={'wald':reserve(40,40),'wald_shared':reserve(56,56),
                    'full_fallback':reserve(40,66),'one_fallback':reserve(20,66),
                    'majority':440},service_actions=0)


if __name__=='__main__':print(json.dumps(spec() if '--freeze' in sys.argv else main(),sort_keys=True,indent=1))
