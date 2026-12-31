"""Read-only verification of clock_shared and memory_box. No LP needed."""
import sys,json,tempfile
from fractions import Fraction as F
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from lease_setup import load,HERE,sha,need
from lease_clock_core import S,A,kernels,synthetic,Score,exact
from lease_clock_box import replay_boxes
from lease_clock_guard import LocalCheck
PINS={'clock_shared':'f972f4c1025db4a175441a4550ead3d6fe2a85aea9ca607c04cb14861b83f812',
      'memory_box':'8814540352e282862935f09ee6522a943865bcbe37b46055f075fd3ef606bf30',
      'memory_weights':'5f504ae5722da0e0a7660b191e0fb3298941ccb357ac2879dd09f67424296a72'}
SCRIPTS=['lease_setup','lease_elapsed','lease_theta','lease_clock_guard','lease_clock_core','lease_clock_box','lease_clock_verify']

def read(p):
    out={}
    for k,digest in PINS.items():
        raw=(Path(p)/(k+'.json')).read_bytes()
        need(sha(raw)==digest,k+' data')
        out[k]=json.loads(raw)
    return out

def follow(m,n,samples,arm,score,ix,dt):
    from lease_clock_core import binary
    W=m.readout.copy()
    for j in range(2):W[4+j]=arm[j]['weights']
    child=m.replace_readout(W)
    need(m.core_id==child.core_id and child.parent==m.identity,'core change')
    h,trace,t=samples[ix]
    bits=bin(ix+2)[3:]
    need(len(dt)==2*len(bits)==len(trace),'history length')
    state=m.initial();calls=n.calls;guard=LocalCheck(m)
    for a,d in enumerate(dt):
        x=np.zeros(32)
        if not a%2:x[1]=2*int(bits[a//2])-1
        previous=state
        y,state,f=child.step(x,state,elapsed=d,native=n)
        guard.observe(child,previous,d,y,state,f)
        need(trace[a]==tuple(map(binary,state.boundary[-1,:4])),'drive mismatch')
    need(h==tuple(map(binary,f[:64])) and state.cursor==len(dt),'hidden')
    C,D=score.decompose(samples[ix])
    lo,hi=score.value(C,D,[exact(v) for v in dt])
    measured=F(float(y[4+score.j]))*t[score.j]*A/score.n
    need(F(lo-score.error,score.norm)<=measured<=F(hi+score.error,score.norm),'numerical reserve')
    return dict(child=child.identity,history=bits,index=ix,elapsed=dt,target=t[score.j],
         checked=guard.stats(),normalized=float(measured),ideal=float(F(lo,score.norm)),calls=n.calls-calls)

def inward(r,pattern):
    q=F(r)
    out=[]
    for bit in pattern:
        a=1+(2*bit-1)*q
        v=float(a)
        if abs(F(v)-1)>q:v=float(np.nextafter(v,1.))
        need(abs(F(v)-1)<=q,'admissible endpoint')
        out.append(v)
    return out

def critical(m,n,rows,initial,score):
    # Finite bracketing values, not estimates from a random sweep.
    bracket=[]
    for s in ['0.0202093544049504','0.0202093544049505']:
        a=F(s)*S
        need(a.denominator==1,'scale')
        x=score.assess(rows,s,exact_r=a.numerator)
        bracket.append(dict(radius=s,interval=x['real_min'],case=x['lower_case']))
    need(bracket[0]['interval'][0]>0>bracket[1]['interval'][1],'real transition')
    safe='0.02020929';bad='0.02020942'
    y=score.assess(rows,safe)
    need(y['robust']>0,'positive real reserve')
    ix=474
    pat=list(map(int,'1111001010100000'))
    z=follow(m,n,rows,initial,score,ix,inward(bad,pat))
    need(z['normalized']<0 and z['ideal']+y['numerical_reserve']<0,'admissible sign reversal')
    return dict(real=bracket,all_positive_radius=safe,protected_margin=y['robust'],failure_radius=bad,
                failing_example=z)

def proof(m,n,rows,ref,methods):
    k,mass=kernels(m)
    first=ref['projections']['joint']
    cuts=[];interior=[];extra=[]
    for fixture in methods:
        r=fixture['r'];cut=dict(radius=r)
        for name,arm in [('nominal',first),('edited',fixture['edited'])]:
            records=[]
            for j,entry in enumerate(arm):
                sc=Score(k,mass,entry['weights'],j)
                d=sc.assess(rows,r,tight=r in (.01,.02))
                estimate=fixture[name][j]
                d['published_lower']=estimate['lower']
                extra.append(d['taylor']-d['published_lower'])
                need(extra[-1]>=0,'published first-order lower not certified')
                if name=='edited' and j==1 and r in (.01,.02):
                    ix,pattern=d['schedule']
                    # These two measured radii have symmetric rounded dyadic endpoints.
                    need(2*S==exact(1+r)+exact(1-r),'endpoint symmetry')
                    dt=[float(F(v)) for v in pattern]
                    need(all(1-r<=v<=1+r for v in dt),'interior')
                    visit=follow(m,n,rows,arm,sc,ix,dt)
                    ey,ep=d['endpoint_only']['schedule']
                    corner=follow(m,n,rows,arm,sc,ey,[1+r if v else 1-r for v in ep])
                    gap=d['endpoint_only']['real_min'][0]-d['numerical_reserve']-visit['normalized']
                    if r==.02:need(gap>7e-11 and d['endpoint_only']['interior_gain_lower']>7e-11,'endpoint test')
                    interior.append(dict(radius=r,interior=visit,endpoint=corner,diagnostic_difference=gap,
                                    first_order_vertex_example=estimate['actual']))
                records.append(d)
            cut[name]=records
        cuts.append(cut)
    old=Score(k,mass,first[1]['weights'],1)
    return dict(first_order_certificates=len(extra),smallest_residual=min(extra),domains=cuts,
           second_edited_examples=interior,old_second_transition=critical(m,n,rows,first,old))
def guard_fixtures(m,n):
    from dataclasses import replace
    initial=m.initial()
    guard=LocalCheck(m)
    rejected=[]
    for dt in [0.,float.fromhex('0x0.0000000000001p-1022'),.02,1.,1e6]:
        y,s,f=m.step(np.zeros(32),initial,elapsed=dt,native=n)
        guard.observe(m,initial,dt,y,s,f)
        for ix in range(3):
            a=s.memory.copy();b=f.copy();c=y.copy()
            if ix==0:a[0,0]+=1e-10
            elif ix==1:b[64]+=1e-10
            else:c[4]+=1e-10
            try:guard.observe(m,initial,dt,c,replace(s,memory=a),b)
            except ValueError as e:
                need(str(e)=='numeric guard residual '+str(ix),'unexpected rejection')
                rejected.append(ix)
            else:raise AssertionError('corruption undetected')
    return dict(controls=guard.stats(),rejections=len(rejected))

def run(src,deps,artifacts):
    files=read(artifacts)
    receipt=dict(protocol='hepta-lease-shared-clock-check-v1',inputs=PINS,
                 scripts={s+'.py':sha((HERE/(s+'.py')).read_bytes()) for s in SCRIPTS})
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        m,n,receipt['identity']=load(src,deps,tmp)
        ref=files['memory_weights']
        guard=LocalCheck(m)
        rows=synthetic(m,n,ref,guard)
        receipt['graph']=dict(checked=guard.stats(),samples=len(rows),feature_sha=ref['features'],spec_sha=ref['spec'],
                              calls=n.calls,events=2*len(rows))
        receipt['box']=replay_boxes(m,rows,ref,files['memory_box'])
        receipt['shared']=proof(m,n,rows,ref,files['clock_shared'])
        receipt['reject_corruption']=guard_fixtures(m,n)
        receipt['calls']=n.calls
    return receipt
if __name__=='__main__':
    if len(sys.argv)!=4:raise SystemExit('python3 -IB lease_clock_verify.py SOURCE_TREE HEPTA_ROOT ARTIFACTS')
    print(json.dumps(run(*sys.argv[1:]),indent=2,sort_keys=True,allow_nan=False))
