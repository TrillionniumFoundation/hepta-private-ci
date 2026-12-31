"""Independent integer transfer calculus for the 23-bit observation controller."""
from pathlib import Path
import sys,json,time,hashlib
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r4_exact as r
import r4_live as live

MIX=(16,368,1,4)
def reduce(a):
    c,d=a
    return c,int(24*d>c*(48-c))

def shrink(cell):
    P,G,U=cell
    A={}
    for k,(a,b) in P.items():
        t=reduce(k)
        x,y=A.get(t,(0,0))
        A[t]=x+a,y+b
    return A,G,U

def field(X):
    small=[shrink(v)for v in X]
    edits=r.combine(small,MIX)
    table=bytearray(1666)
    for ((c,d),(q,z))in edits:table[(2*c+d)*17+q]|=1<<z
    return edits,bytes(table)

def compile_direct():
    # Only the four length-64 hypotheses enter the discrete field.
    return field([r.certificate(v)if i in (0,1,2,4)else ({},{},{}) for i,v in enumerate(r.LAWS)])[1]

def asobj(b):
    return {'components':[0,1,2,4],'coefficients':list(MIX),'raw_sha256':hashlib.sha256(b).hexdigest(),
        'layout':'u8 [49,2,17], bit i = i-th last-three code (LSB most recent)',
        'u8_hex':b.hex()}

def compact_bytes(b):
    return (json.dumps(asobj(b),indent=1,sort_keys=True)+'\n').encode()

def out(a):
    lo,hi=a
    assert lo<=hi
    return [(10**9*lo)//1,-((-10**9*hi)//1)]

def score(row):
    return {k:out(row[k])for k in ('old','net','damage','repair','conditional')}

def prove():
    if not __debug__:raise RuntimeError('enable assertions')
    X=[r.certificate(v)for v in r.LAWS]
    E,B=field(X)
    assert B==live.load()==compile_direct()
    assert compact_bytes(B)==(HERE/'r4_weights.json').read_bytes()
    A=r.combine(X)
    tiny=[];original=[];residual={};margins=[]
    for j,(law,part)in enumerate(zip(r.LAWS,X)):
        if law[1]==64:
            tail=r.refinements(law,6)
            small=r.refined(shrink(part),[shrink(v) for v in tail],E)
            strong=r.refined(part,tail,A)
            assert small['old']==strong['old']
            residual[law[0]]=out((small['unresolved'],small['unresolved']))
        else:
            small=strong=r.degree(law,part,E)
        tiny.append(small);original.append(strong)
        gate=F(1,20)if j in (0,3)else F(0)
        for z in (small,strong):
            assert z['net'][0]>gate and z['conditional'][1]<F(1,50)
            assert z['damage'][0]>0
        # Raw integer witnesses. Conditional loss m/u < 1/50 iff u-50m > 0.
        margins.append(dict(name=law[0],
            gain_margin=int((small['net'][0]-gate)*r.DEN),
            condition_margin=int((small['old'][0]-50*small['damage'][1])*r.DEN)))
    dual=r.dual_proof(X,tiny)
    assert dual[11][1]<F(1,20)
    # Every abstract context, including both orientations.
    checks=0
    for length in (64,96,128):
        for c in range(49):
            for bit in (0,1):
                for q in range(17):
                    for z in range(8):
                        if not z.bit_count()<=q<=13+z.bit_count():continue
                        state=length|(c<<8)|(bit<<14)|(q<<15)|(z<<20)
                        change=((c,bit),(q,z))in E if length==64 else c<=20 and q<=8
                        assert live.act(state,1,B)==(-1 if change else 1)
                        rev=length|((48-c)<<8)|(bit<<14)|((16-q)<<15)|((7-z)<<20)
                        assert live.act(rev,-1,B)==(1 if change else -1)
                        checks+=2
    return {'law_order':[law[0]for law in r.LAWS], 'common_denominator':r.DEN,
       'tiny_1e9':list(map(score,tiny)),'full_count_1e9':list(map(score,original)),
       'tiny_exact_margins':margins,'change_bits_set':len(E),'full_count_changes':len(A),
       'old_unresolved_suffix16':len(r.boxes()[1]),'old_unresolved_after_extra6_1e9':residual,
       'dual_upper_1e9':{str(h):out(v) for h,v in dual.items()},
       'dual11_exact_numerator':int(dual[11][1]*r.DEN),
       'terminal_checks':checks,'weights_sha256':hashlib.sha256(B).hexdigest(),
       'source_sha256':{n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in
               ('r4_exact.py','r4_verify.py','r4_live.py','r4_affine.json','r4_weights.json')}}
if __name__=='__main__':print(json.dumps(prove(),sort_keys=True,indent=1))
