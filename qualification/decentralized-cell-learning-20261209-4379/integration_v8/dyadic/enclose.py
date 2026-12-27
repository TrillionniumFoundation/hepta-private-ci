"""Enclose exp(A)e_j and first-risk on captured binary64 inputs; compare exact ridge optima."""
from pathlib import Path
from fractions import Fraction as Q
import struct,math,json,sys,hashlib
D=Path(__file__).resolve().parent
def x(h):
    v=struct.unpack('>d',bytes.fromhex(h))[0]
    assert math.isfinite(v)
    return Q(v)
def e36(values):
    A=[list(map(x,values[j:j+6]))for j in range(0,36,6)]
    b=max(sum(abs(z) for z in r)for r in A)
    assert b<1
    y=[Q(i==4)for i in range(6)]
    for k in range(36,0,-1):
        y=[Q(i==4)+sum(aj*vj for aj,vj in zip(row,y))/k for i,row in enumerate(A)]
    tail=b**37/math.factorial(37)/(1-b/38)
    return y[:4],tail
def exact_head(cat,inputs,reg,alternative=False):
    rows=[];targets=[]
    for key,s in cat.items():
        ep,t=map(int,key.split('-'))
        rows.append(list(map(x,s['features']))+[Q(1)])
        if alternative:rows[-1][3]=x(s['newrisk'][0])
        targets.append(x(inputs['ticks'][t]['targets']['bits_hex'][ep]))
    A=[[sum(u[i]*u[j] for u in rows)+reg*int(i==j and i!=7) for j in range(8)]
       +[sum(u[i]*t for u,t in zip(rows,targets))]for i in range(8)]
    for j in range(8):
        assert A[j][j]>0
        r=[z/A[j][j]for z in A[j]]
        A=[r if k==j else [v-a[j]*b for v,b in zip(a,r)]for k,a in enumerate(A)]
    return [z[-1] for z in A]
def gap(a,b):
    return max(abs(u-v)/(1+max(abs(u),abs(v)))for u,v in zip(a,b))
def run(f,base):
    a=json.loads(f.read_bytes())
    assert hashlib.sha256((D/'shape.py').read_bytes()).hexdigest()==a['implemented_source_sha256']
    inputs=json.loads((base/'DATA.json').read_bytes())
    assert hashlib.sha256((base/'DATA.json').read_bytes()).hexdigest()=='32d5146bdf2b3224cb023daa6b2a61753c7d35b9942dfd3e2680c1720a542a37'
    reg=x(json.loads((base/'PROTOCOL.json').read_bytes())['ridge_bits_hex'])
    assert reg==Q(.01)
    R=a['retained']
    control={};methods={};heads={}
    for name,by in R.items():
        rows={}
        for k,r in by.items():
            y,tail=e36(r['A'])
            w=list(map(x,r['alive']))
            mean=x(r['jump'][0])+sum(u*v for u,v in zip(w,y))
            radius=tail*sum(map(abs,w))
            def errors(value):return dict(lower=float(max(Q(0),abs(value-mean)-radius)),upper=float(abs(value-mean)+radius))
            row=dict(series=errors(x(r['newrisk'][0])),observed=errors(x(r['features'][3])),tail=float(tail))
            row['column']={kind:float(max(abs(p-q) for p,q in zip(y,map(x,r[kind])))+tail)for kind in ['series','h']}
            rows[k]=row
        methods[name]=rows
        for stable in (False,True):heads[name,stable]=exact_head(by,inputs,reg,stable)
    differences={b:{field:sum(R['single'][k][field]!=r[field]for k,r in R[b].items())for field in R['single']['0-0']} for b in ('pair','reverse')}
    for k,batch in a['repeated'].items():
        ref=batch['1']['copy']
        counts={name:0 for name in ref}
        exact_copies=0
        for b,v in batch.items():
            for category,z in v.items():
                for name,u in z.items():
                    counts[name]+=u['first']!=ref[name]['first']
                    if category=='copy':exact_copies+=int(b)-u['exact_anchor_copies']
        control[k]=dict(mismatch_across_shapes=counts,mismatched_repeat_copies=exact_copies)
    pairs={}
    for v in ('pair','reverse'):
        for i in (False,True):
            dr=gap(heads['single',i],heads[v,i])
            pairs[v+('_series' if i else '_original')]=dict(scaled_max=float(dr),passed=dr<=Q(1,10**10))
    for k in R:
        dr=gap(heads[k,False],heads[k,True])
        pairs[k+'_changed']=dict(scaled_max=float(dr),passed=dr<=Q(1,10**10))
    baseline=a['dyadic_control']
    out=dict(source=hashlib.sha256(f.read_bytes()).hexdigest(),changes=differences,enclosures=methods,controlled=control,
             exact_head_comparisons=pairs,v3=baseline,ns={b:{k:y['median']for k,y in rows.items()}for b,rows in a['timing'].items()})
    (D/'checked.json').write_text(json.dumps(out,indent=1,sort_keys=True)+'\n')
    print({k:v for k,v in out.items()if k not in ('enclosures','ns')})
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
