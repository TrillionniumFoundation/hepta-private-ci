"""Observer-independent retention certificates for noisy binary Markov streams."""
from pathlib import Path
from fractions import Fraction as F
from math import ceil,floor
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r9_recover import f,j,c,a,need,original,edge,m
from r9_rule import LOCK,PANEL,design,shift
from r9_shift import TEST
S=m.S
def confidence(law,width=12):
    _,n,p,h,sw=law
    need(10<p<20 and 0<h<8 and not sw and n>width>=1,'Markov family')
    u=F(min(h,8-h),8)
    M=F(1)
    # Include any prehistory before the last width emissions.
    for _ in range(width):
        q=u+(1-2*u)*M
        M=p*q/(p*q+(20-p)*(1-q))
    return M
def lower(A,B,H,M):
    # Conservative integer ppb inputs: lower reference accuracy A,
    # upper retained-model accuracy B, lower reference damage H.
    K=M/(1-M)
    alpha=F(1,100)
    beta=F(1,1000)
    gap=max(0,A-B)
    repair=max(F(0),F(H)-alpha*A)
    # H >= alpha * actual A needs the *upper* reference accuracy.
    # The caller passes H adjusted by alpha*(A_upper-A_lower).
    restore=repair/(K*B)
    parity=gap/((K-1)*B)
    needed=max(restore,parity)
    # No anchored cap across generations here, only an immediate-parent cap.
    cap=F(B);steps=0
    while cap<A:
        cap*=1+(K-1)*beta
        steps+=1
        need(steps<5000,'step count')
    return dict(reference_floor=A,retained_ceiling=B,restore_floor=floor(S*restore),
             parity_floor=floor(S*parity),combined_floor=floor(S*needed),
             retention_conflict=needed>beta,parity_conflict=parity>beta,
             net_ceiling=ceil((K-1)*beta*B-gap)if gap else None,
             steps_to_parity=steps,steps_to_restore=ceil(repair/(K*beta*S*M)))
def row(law,M,z,w):
    lo,hi=z['old']
    p=w['old'][1]
    damage=max(F(0),F(z['damage'][0])-F(hi-lo,100))
    ret=lower(lo,p,damage,M)
    ret.update(reference_ceiling=hi,nominal_damage_floor=z['damage'][0])
    return ret
def main():
    _,o,n=c.p.cases()[0]
    blocks=a.parts(o,n,16)
    post=shift()
    data={}
    for k,law in enumerate(f.TRIALS+TEST):
        if not law[3]:continue
        M=confidence(law)
        name=law[0]
        q=design()[name]if k<16 else post[k-16]
        u=q['original'if k<16 else 'vs_original']
        D,A,B,C,_=j.refine(law,blocks,j_ids(law))
        stages={}
        for tag,X in [('R6',A),('R8',B),('R9',C)]:
            z=original(D,X)
            if tag=='R9':need(z['damage']==u['damage']and z['net']==u['net'],'same law')
            own=edge(D,X,X)
            stages[tag]=row(law,M,z,own)
        data[name]=dict(law=law,confidence=[M.numerator,M.denominator],
                     odds=[M.numerator,M.denominator-M.numerator],retention=stages)
        print(name,[(s['combined_floor'],s['parity_floor'],s['steps_to_parity'],s['steps_to_restore'])for s in stages.values()],file=sys.stderr,flush=True)
    need(all(z['retention_conflict']and z['parity_conflict']for z in data['long_hazard']['retention'].values()),'conflict')
    return dict(locked=LOCK,panel=PANEL,conditioning_width=12,results=data)
def j_ids(law):
    from r9_shift import source
    return source()['picks'][f.NAMES.index(law[1])]
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
