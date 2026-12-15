"""Independent integer certificate for tied output protection. Standard library only."""
import argparse
import hashlib
import json
from fractions import Fraction as F
from math import isqrt
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
TRANSFER = HERE.parent/'transfer'
if not TRANSFER.exists():
    TRANSFER = HERE.parent/'r20'/'transfer'
N,D = 244,32
EDIT = tuple(range(243,258))
KEEP = tuple(k for k in range(259) if k not in EDIT)
ORIGINAL = {
    'parent':'2371b500a497a9ababa6b6c88fbdc11401c9524e6d71bfd6121ed4c718ec7f63',
    'candidate':'cb0b15f33d4a11acc5ea2b6008640b08e6ba91b750cfd6da1c5e5af472860776',
}
U,ETA,HM = F(1,2**24),F(1,2**150),F(1,2**100)
GAMMA = 64*U/(1-64*U)
ADDITIVE = 64*ETA/((1-64*U)*HM)
PREC=10**12


def sha(b):
    return hashlib.sha256(b).hexdigest()


def rows(raw, name, shape):
    off=8+struct.unpack_from('<Q',raw)[0]
    meta=json.loads(raw[8:off])
    head=meta['transformer.'+name]
    assert head['dtype']=='F32' and head['shape']==shape
    left,right=[off+j for j in head['data_offsets']]
    assert 0<=left<right<=len(raw)
    values=[tuple(F(x) for x in r) for r in struct.iter_unpack('<32f',raw[left:right])]
    assert len(values)==(shape[0] if len(shape)==2 else 1)
    return values,left


def extract(raw):
    v,b=rows(raw,'wte.weight',[259,32])
    return [v[j] for j in KEEP],[v[j] for j in EDIT],b


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


def adjugate(g):
    """Integer Gauss-Jordan with exact division by previous pivot."""
    n=len(g)
    a=[list(r)+[int(i==j) for j in range(n)] for i,r in enumerate(g)]
    last=1
    for k in range(n):
        pivot=a[k][k]
        assert pivot>0  # Corresponding leading principal determinant.
        for i in range(n):
            if i==k:continue
            multiplier=a[i][k]
            for j in range(2*n):
                v=pivot*a[i][j]-multiplier*a[k][j]
                a[i][j],rem=divmod(v,last)
                assert rem==0
        last=pivot
    q=[r[n:] for r in a]
    assert q==list(map(list,zip(*q)))
    for i in range(n):
        for j in range(n):
            assert a[i][j]==dot(g[i],q[j])==int(i==j)*last
    return q,last


def encode(row,scale):
    assert all(scale%z.denominator==0 for z in row)
    return [z.numerator*(scale//z.denominator) for z in row]


def frame(keep,scale):
    assert len(keep)==N
    k=[encode(q,scale) for q in keep]
    totals=list(map(sum,zip(*k)))
    def center(row):
        return [N*b-a for a,b in zip(totals,row,strict=True)]
    x=[center(v) for v in k]
    cols=list(zip(*x))
    g=[[dot(u,v) for u in cols] for v in cols]
    adj,den=adjugate(g)
    # ell_i = N scale u_i / den, where u_i = adj(G_integer) x_i.
    directions=[[dot(row,t) for row in adj] for t in x]
    assert not any(map(sum,zip(*directions)))
    for i,col in enumerate(zip(*directions)):
        for j,t in enumerate(cols):
            assert dot(col,t)==den*int(i==j)
    l2=[dot(r,r) for r in directions]
    inv_trace=F((N*scale)**2*sum(adj[i][i] for i in range(D)),den)
    return k,center,directions,l2,den,inv_trace


def lower_root(v):
    return isqrt(v.numerator*PREC**2//v.denominator)


def upper_root(v):
    z=lower_root(v)
    return z+int(F(z*z,PREC**2)<v)


def certificate(keep,new,scale,texture):
    k,center,directions,l2,den,inv_trace=texture
    q=N*den
    cases=[]
    min_weight=q
    row_norm=max(dot(v,v) for v in keep+new)
    for token,row in zip(EDIT,new,strict=True):
        w=encode(row,scale)
        y=center(w)
        num=[den+N*dot(y,u) for u in directions]
        assert min(num)>0 and sum(num)==q
        for i,col in enumerate(zip(*k)):
            assert dot(col,num)==w[i]*q
        min_weight=min(min_weight,min(num))
        # min lambda_i^2 / ||ell_i||^2 by exact cross products.
        witness=None
        for i,x in enumerate(num):
            if l2[i]==0:continue
            if witness is None or x*x*l2[witness]<num[witness]**2*l2[i]:
                witness=i
        assert witness is not None
        a=F(num[witness]**2,(N**4)*(scale**2)*l2[witness])
        assert all((t*t)*a.denominator>=a.numerator*N**4*scale**2*b for t,b in zip(num,l2))
        cases.append((a,token,KEEP[witness]))
    minimum=F(min_weight,q)
    weak=N*minimum**2/((N-1)*inv_trace)
    strong,token,opponent=min(cases)
    assert strong>=weak>0
    # 2 times each absolute error divided by ||h||, squared, upper
    # bounded using (a+b)^2 <= 2(a^2+b^2). No logarithms or float tests.
    loss_sq=8*(GAMMA**2*row_norm+ADDITIVE**2)
    assert strong>loss_sq
    strong_floor=lower_root(strong)
    loss_ceiling=upper_root(loss_sq)
    assert strong_floor>loss_ceiling
    return dict(n_positive=N*len(EDIT),weight_min=float(minimum),
                weak_floor=lower_root(weak),radius_floor=strong_floor,
                per_edit_floor=[lower_root(r[0]) for r in cases],
                limiting_edit=token,limiting_kept_coordinate=opponent,
                fp32_two_scores_ceiling=loss_ceiling,
                certified_surplus_floor=strong_floor-loss_ceiling,
                squared_radius_sha256=sha(str(strong).encode()),
                stored_row_norm_ceiling=upper_root(row_norm))


def ln_floor(raw):
    g=rows(raw,'ln_f.weight',[32])[0][0]
    b=rows(raw,'ln_f.bias',[32])[0][0]
    normal=[1/t for t in g]
    v=dot(b,normal)**2/dot(normal,normal)
    assert v>HM**2
    return lower_root(v)


def round32(x):
    return F(struct.unpack('<f',struct.pack('<f',float(x)))[0])


def example():
    # One dimension, full affine rank. Both positive logits finite,
    # normal, exactly constructed, within one FP32 rounding interval.
    h=F(3,2)
    hi=h+F(3,2**23)
    lo=F(0)
    z=h+F(2,2**23)
    alpha=z/hi
    assert 0<alpha<1 and z==alpha*hi+(1-alpha)*lo
    old=[-F(1),hi,lo]
    new=[z,hi,lo]
    assert all(round32(v)==v for v in old+new+[h])
    def arg(values):
        return values.index(max(values))
    def discrete(rows):
        return [round32(h*r) for r in rows]
    assert arg(discrete(old))==1 and arg([h*r for r in new])==1
    assert arg(discrete(new))==0 and discrete(new)[0]==discrete(new)[1]
    return dict(h=str(h),rows_before=list(map(str,old)),rows_after=list(map(str,new)),
                alpha=str(alpha),old_fp32_winner=1,new_real_winner=1,new_fp32_winner=0,
                new_fp32_score=list(map(str,discrete(new))))


def run(root,compact):
    truth=json.loads((TRANSFER/'hull.json').read_bytes())
    result={}
    for arm,expected in ORIGINAL.items():
        raw=(root/(arm+'-checkpoint')/'model.safetensors').read_bytes()
        assert sha(raw)==expected
        keep,_,offset=extract(raw)
        scale=max(v.denominator for u in keep for v in u)
        body=frame(keep,scale)
        start=offset+4*D*EDIT[0]
        stop=start+4*D*len(EDIT)
        result[arm]=dict(checkpoint=expected,common_scale=scale,
                         exact_layernorm_norm_floor=ln_floor(raw),profiles={})
        for m in ('basis','train205','white','random'):
            key=arm+'_'+m
            child=(compact/(key+'.safetensors')).read_bytes()
            assert sha(child)==truth[key]['sha256']
            assert child[:start]==raw[:start] and child[stop:]==raw[stop:]
            untouched,new,c=extract(child)
            assert c==offset and keep==untouched
            detail=certificate(keep,new,scale,body)
            assert detail['weight_min']==truth[key]['exact']['minimum']
            result[arm]['profiles'][m]=dict(detail,checkpoint=sha(child))
    return dict(checkpoints=result,rounding_counterexample=example(),fixed_point_scale=PREC,
        design_sha256=sha((HERE/'design.md').read_bytes()),profiles=8,rank=D,edited_rows=list(EDIT),
        binary32_rounds=64,unit_roundoff=str(U),minimum_hidden_norm=str(HM),
        assumes_identical_hidden=True,assumes_retained_winner=True,
        guarantees_softmax=False,guarantees_changed_input=False)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('compact',type=Path)
    p.add_argument('--print',dest='show',action='store_true')
    args=p.parse_args()
    if not (args.compact/'parent_basis.safetensors').exists():
        p.error('missing compact checkpoints. Rebuild via transfer/hull.py --emit as documented in README.zh-CN.md')
    message=json.dumps(run(args.root,args.compact),indent=2,sort_keys=True)+'\n'
    if args.show:sys.stdout.write(message)
    else:
        assert (HERE/'results.json').read_text()==message
        print('verified 8 distance certificates, 120 stored rows and an FP32 counterexample')
