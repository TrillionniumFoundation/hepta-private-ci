"""Exact certificate for the compiled six-address field. Also derive its safe threshold interval."""
from panel import *
from itertools import product
sys.path.insert(0,str(ROOT.parent))
import hia_theta as ht

def derive():
    raw=(ROOT/'field.json').read_bytes()
    field=json.loads(raw)
    f=ht._native_lerp()
    half=field['carry_q24']
    require=check
    require(half==1<<23)
    a=ht.Q
    seq=[a]
    for age in range(1,25):
        a=f(a,0,ht.Q-half)
        require(a==ht.Q>>age)
        seq.append(a)
    require(f(a,0,ht.Q-half)==0 and f(0,0,ht.Q-half)==0)
    lo=seq[5]+1
    hi=seq[4]
    require(lo<=field['support_min_q24']<=hi)
    def evaluate(bits):
        result=[]
        for w,bias in zip(field['weights'],field['bias'],strict=True):
            score=bias+sum(z*b for z,b in zip(w,bits,strict=True))
            result.append(max(0,min(1,score)))
        require(sum(result)==1)
        return result.index(1)
    hist=Counter()
    for bits in product((0,1),repeat=6):
        winner=bits.index(1) if sum(bits)==1 else (7 if sum(bits)==0 else 6)
        require(evaluate(bits)==winner)
        hist[str(winner)]+=1
    return dict(weights=sha(raw),age_values=seq,steps=26,inclusive_cut_interval=[lo,hi],choices=hi-lo+1,
        lower_failure_at=5,upper_failure_at=4,winners=hist,events=sum(hist.values()),authority='DENY_ALL')
if __name__=='__main__':print(json.dumps(derive(),sort_keys=True,indent=1))
