"""Precommitted clocks and data separation for direct two-head readout edits."""
from pathlib import Path
from fractions import Fraction as F
import json,sys,hashlib
import numpy as np
from lease_setup import need,sha
from lease_clock_core import binary,Score
from lease_clock_guard import LocalCheck
from edit_gate import tally,UNIT

PINS={'memory_weights.json':'5f504ae5722da0e0a7660b191e0fb3298941ccb357ac2879dd09f67424296a72',
      'memory_field.py':'855b6d13dff3ee45fbc2e7405de51a97ba848335cc035a0d354c7d754c031fec',
      'memory_box.py':'15b5eb68e86c5fc24e572c872209aee81d9881428057f27a90e8c2a992d01b8d',
      'clock_shared.py':'858f26ecb3338c30a7298340786786b8f0783fbd7a4bee45c30e91c458236b74'}
def load_solver(folder):
    root=Path(folder).resolve()
    for k,d in PINS.items():need(sha((root/k).read_bytes())==d,'pin '+k)
    sys.path.insert(0,str(root))
    import clock_shared,memory_box,memory_field
    for mod in [clock_shared,memory_box,memory_field]:
        need(Path(mod.__file__).resolve()==root/(mod.__name__+'.py'),'solver module')
    return clock_shared,json.loads((root/'memory_weights.json').read_bytes())

def x(bit):
    raw=np.zeros(32)
    if bit is not None:raw[1]=2*bit-1
    return raw
def lookup(row):
    return tuple(map(int,bin(row+2)[3:]))
def target(bits):return bits[-1]+(2*bits[-2] if len(bits)>1 else 0)

def pair(bit,dt1,dt2):
    return ((bit,dt1),(None,dt2))

def initial(m,ref):
    W=m.readout.copy()
    for j,d in enumerate(ref['projections']['joint']):W[4+j]=d['weights']
    seed=m.replace_readout(W)
    need(seed.identity==ref['versions']['row'] and seed.parent==m.identity,'seed')
    return seed

def clock_for(seed,bit,r):
    # Chronological training challenge: a 1 takes the shorter interval.
    if seed is None:return 1.-(2*bit-1)*r
    mode,phase,path,half=seed
    msg=f'hepta-clock-causal-v1/{phase}/{mode}/{path}/{half}'.encode('ascii')
    # Separate deterministic clocks. Neither uses solver weights, predictions or feedback.
    h=int.from_bytes(hashlib.sha256(msg).digest()[:6],'little')
    u=(h+.5)/2**48
    if mode=='skew':v=-(2*bit-1)*(.96+.03*u)
    elif mode=='flat':v=.999*(2*u-1)
    else:raise ValueError('clock distribution')
    dt=1.+r*v
    need(0<abs(dt-1)<r,'held clock touched nominal/endpoint')
    return dt
def reserve():
    # No held trajectories are generated during optimization.
    return dict(calibration='all 510 binary words, lengths 1:8, nominal and solver endpoints',
                training='stream anti-bit extremal durations at radii 0.05 and 0.5',
                held=['interior anti-bit 96-99% of radius','interior uniform +/-99.9%'],
                draw='fixed SHA256 per phase, mode, binary prefix and half step',
                unit='510 prefixes per panel, nested trajectories, no IID assumption',
                certificate='coupled interval before rounding admission; two signs and exact other rows')

def solve(alg,clock,root,j,r,event):
    # No archive of candidate weights or witnessed schedules is read.
    sol=alg.coupled(clock,j,r)
    W=root.readout.copy()
    W[4+j]=sol['weights']
    candidate=root.replace_readout(W)
    # Both controls are locked before held schedules are evaluated.
    over=root.readout.copy()
    direction=1 if event['target']&(1<<j)else -1
    over[4+j,-1]+=direction*2**-10
    wide=W.copy();wide[20,-1]+=2
    items=[('biased',root.replace_readout(over)),('other_role',root.replace_readout(wide)),
           ('computed',candidate)]
    details=dict(source='clock_shared.coupled called on current failure',rounds=sol['rounds'],
        constraints=sol['constraints'],selected_round=sol['steps'],lower=sol['lower'],
        nonzero=int(np.count_nonzero(W[4+j])),stored_row=W[4+j].tolist(),row_sha=sha(W[4+j].tobytes()),
        active_parent=root.identity,version=candidate.identity,proposals={tag:m.identity for tag,m in items})
    return items,details

def pressure_rows(m,n,reference):
    # Reconstruct all nominal training traces via HIA instead of a host copy.
    g=LocalCheck(m)
    frontier=[(m.initial(),(),())]
    ft=[];idx=[];us=[];targets=[];rows=[]
    for length in range(1,9):
        more=[]
        for before,path,bits in frontier:
            for bit in (0,1):
                ps=bits+(bit,)
                y,mid,v=m.step(x(bit),before,elapsed=1.,native=n)
                g.observe(m,before,1.,y,mid,v)
                z,after,h=m.step(x(None),mid,elapsed=1.,native=n)
                g.observe(m,mid,1.,z,after,h)
                t=(2*bit-1,2*(bits[-1] if bits else 0)-1)
                u=np.array([mid.boundary[-1,:4],after.boundary[-1,:4]])
                need(min(u.flat)>0 and max(u.flat)<1 and max(abs(h))<=1,'trace domain')
                trace=path+tuple(tuple(map(binary,a))for a in u)
                rows.append((tuple(map(binary,h[:64])),trace,t))
                idx.append(-1 if not bits else int('1'+''.join(map(str,bits)),2)-2)
                need(lookup(len(ft))==ps,'ordering')
                ft.append(h);us.append(u);targets.append(t)
                more.append((after,trace,ps))
        frontier=more
    features=np.array(ft)
    need(sha(features.astype('<f8').tobytes())==reference['features'] and
         sha(np.array(targets,dtype='<i2').tobytes())==reference['spec'],'fixed stream')
    return rows,(features,np.array(targets),np.array(idx),np.array(us)),g.stats()

def robustness(candidate,rows,k,mass,r):
    bounds=[]
    for j in (0,1):
        sc=Score(k,mass,candidate.readout[4+j],j)
        pr=sc.assess(rows,r)
        q=(F(pr['robust'])*UNIT)//1
        bounds.append(dict(continuous_safe=pr['robust'],reserve=pr['numerical_reserve'],units=q,
                           endpoint_failures=pr['negative_vertex'],unresolved=pr['undecided']))
    return bounds

def panel(root,items,native,gate,mode,r,phase):
    # One shared physical recurrent transition. Evaluate all F32 projections on its immutable state.
    guards=[LocalCheck(root) for _ in range(1+len(items))]
    stats=[tally()for _ in items]
    history=[(root.initial(),())]
    digest=hashlib.sha256()
    before=native.calls
    for length in range(1,9):
        more=[]
        for state,bits in history:
            for bit in (0,1):
                path=bits+(bit,)
                key=''.join(map(str,path))
                prev=state
                for i,u in enumerate((bit,None)):
                    dt=clock_for((mode,phase,key,i),bit,r)
                    digest.update(dt.hex().encode()+b'/')
                    y,cur,f=root.step(x(u),prev,elapsed=dt,native=native)
                    guards[0].observe(root,prev,dt,y,cur,f)
                    for j,(_,candidate)in enumerate(items):
                        need(candidate.core_id==root.core_id,'holdout core')
                        z=candidate.readout.astype(float)@f
                        guards[j+1].observe(candidate,prev,dt,z,cur,f)
                        if i==1:gate.apply(target(path),y,z,stats[j])
                    prev=cur
                more.append((cur,path))
        history=more
    need(all(z[0]==510 for z in stats)and native.calls-before==1020*376,'held count')
    return stats,dict(mode=mode,phase=phase,time_hash=digest.hexdigest(),events=1020,physical_calls=native.calls-before,
                      projected_extra_vectors=len(items)*1020,checks=[z.stats()for z in guards])

def review(root,items,gate,nominal,r,stage,native,event,archived,epoch,rows,k,mass):
    checks=[];logs=[]
    for name in ('skew','flat'):
        tallys,log=panel(root,items,native,gate,name,r,stage)
        checks.append(tallys);logs.append(log)
    result=[]
    for ix,(tag,candidate) in enumerate(items):
        bound=robustness(candidate,rows,k,mass,r)
        nominal_count=tally()
        for i,f in enumerate(nominal):
            y=root.readout.astype(float)@f;z=candidate.readout.astype(float)@f
            gate.apply(target(lookup(i)),y,z,nominal_count)
        trigger=tally()
        obs=event['observation']
        state=None;guard=LocalCheck(candidate)
        for b,dt in obs:
            start=candidate.initial()if state is None else state
            z,state,features=candidate.step(x(b),start,native=native,elapsed=dt)
            guard.observe(candidate,start,dt,z,state,features)
        gate.apply(event['target'],event['scores'],z,trigger)
        groups=[c[ix] for c in checks]
        total=[sum(v)for v in zip(*groups)]
        mask=sum(1<<j for j,(a,b)in enumerate(zip(root.readout,candidate.readout))if a.tobytes()!=b.tobytes())
        nwords=int((candidate.readout.view('u4')!=root.readout.view('u4')).sum())
        same=(root.core_id==candidate.core_id and root.identity==candidate.parent and root.contract==candidate.contract)
        profile=bool(all(abs(sum(abs(F(float(v))) for v in row[:-1])-1)<F(1,2**20)and
                         abs(float(row[-1]))<.01 and not any(row[68:70]) for row in candidate.readout[4:6]))
        inputs=[*trigger,*nominal_count,*total,event['index'],mask,int(same),epoch,event['epoch'],
               *[p['units']for p in bound],-((-F(archived)*UNIT)//1),(F(r)*UNIT)//1,int(profile)]
        accepted,failmask=gate.commit(*inputs)
        need(bool(accepted)==(failmask==0),'gate')
        result.append(dict(name=tag,id=candidate.identity,trigger=trigger,protected=nominal_count,
               held_skew=groups[0],held_flat=groups[1],held=total,changed_mask=mask,delta_words=nwords,
               trigger_check=guard.stats(),guards=bound,policy_operands=inputs,accepted=bool(accepted),
               reject_mask=failmask))
    return result,logs
