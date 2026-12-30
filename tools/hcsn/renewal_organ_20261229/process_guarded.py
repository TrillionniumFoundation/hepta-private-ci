"""Two linear readouts controlling an exact three-address change."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_variants import compile_gate
from process_online import *
GUARD=(-2,-2,0,4,-4,4,0,-4,-4,-4,0,0)
BIAS=-5
TARGETS=(2093,2156,2158)
def check_linear_separation():
    # Any affine map has equal summed scores on opposite corners of this parallelogram.
    a,b,c,d=2156,2351,2412,2095
    require(all(x>=2048 and not any(feature(x)[i]for i in (4,7,10))for x in (a,b,c,d)))
    require(np.array_equal(np.add(feature(a),feature(b)),np.add(feature(c),feature(d))))
    spec=lambda k:int(score(COEFS,k)>0 or k in TARGETS)
    require([spec(k)for k in (a,b,c,d)]==[1,1,0,0])
    return dict(positive=[a,b],negative=[c,d],bitwise_sum=np.add(feature(a),feature(b)).tolist())
def gate_blob():
    g=json.loads(freeze(GUARD));g['bias']=BIAS
    return encode(g)
def write(parent,p,e):
    updated,one=local(parent,p,e)
    assert_old=digest(freeze(COEFS))=='9c08ea931e4ad0a9ce990460317c9d0b227d78f1eb790d6828f083b3dff9ddae'
    require(assert_old)
    plain=np.array([score(COEFS,k)for k in range(4096)])
    cert=check_linear_separation()
    checks=[]
    for n in (24,30,38):
        v,rv=compile_gate(freeze(updated),n)
        h,rh=compile_gate(gate_blob(),n)
        approved=h+BIAS>0
        selected=np.where(approved,v,plain)
        subset=np.flatnonzero((selected>0)!=(plain>0)).tolist()
        require(tuple(subset)==TARGETS and min(abs(h+BIAS))>=1)
        checks.append(dict(n=n,gate=rh,proposal=rv,flips=subset,decision=digest(np.packbits(selected>0,bitorder='little').tobytes()),
                        single_changes=int(((plain>0)!=(v>0)).sum()),eligible=int(approved.sum())))
    return selected,dict(certificate=cert,checks=checks,selector=digest(gate_blob()),proposal=one['gate'],
          active_cost=one['optimum']['cost']+sum(i+1 for i,w in enumerate(GUARD)if w),
          changed=[k for k in range(4096)if (selected[k]>0)!=(plain[k]>0)])
def tests():
    parent,p,e=start(ROOT/'story_admitted.json',ROOT/'lexical_head.json',ROOT/'eventfield.b64')
    v,a=write(parent,p,e)
    model=Gate(parent,p,e,v,False)
    seed=Tracker(p,e,variant(parent,24),False)
    repairs=unmet=lost=0
    for kind,n,x,y in probe_rows():
        ref=seed.track(x,n)[-1]
        lost+=model.track(x,n)[-1]!=ref
        unmet+=model.track(y,n)[-1]!=ref
        repairs+=seed.track(y,n)[-1]!=ref and model.track(y,n)[-1]==ref
    require(lost==unmet==0 and repairs==320)
    return dict(**a,short_probes=480,repaired=repairs,unstable=unmet,anchor_loss=lost,program=digest(Path(__file__).read_bytes()))
if __name__=='__main__':
    a=tests()
    with Path(sys.argv[1]).open('xb')as f:f.write(gate_blob())
    print(json.dumps(a,sort_keys=True,indent=1))
