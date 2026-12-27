"""Post hoc gain sensitivity. The paper-style one-shot write in program.py stays fixed."""
import json
from pathlib import Path
import sys
from program import Circuit, compile_edits, gelu, law, np, softmax, quality, control
from scipy.special import log_softmax

def score_actions(db,z):
    ids=db['Y_ix']
    p=db['beta']+db['alpha']*softmax(z,axis=2)
    t=ids%4
    v=law.G*db['V'][t]
    q=np.zeros((len(p),360,3),dtype=np.int8)
    actions=[]
    for r in (1,2):
        vals=[]
        for sign in (1,-1):
            out=(sign*db['M']-db['Y_cost'][:,None]-.1+v[:,r-1,None]).clip(-4,4)
            vals.append((p*out[None]).sum(2)-v[:,r])
        idx=np.argmax(np.stack([np.zeros_like(vals[0]),*vals],-1),axis=-1)
        q[:,ids,r]=np.array([0,1,-1])[idx]
    q=q.reshape(len(p),90,4,3)
    b=np.full((len(p),90),2,dtype=np.int8)
    for j in range(4):
        a=np.take_along_axis(q[:,:,j],b[:,:,None],axis=2)[:,:,0]
        actions.append(a)
        b-=abs(a)
    return np.stack(actions,axis=2)

def calc(acts,pay):
    # Dimension [unique path, date, hour, slot, scenario]
    acts=acts.reshape(len(acts),-1,10,4,1)
    pay=pay.reshape(1,-1,10,4,3,2).repeat(4,axis=-2)
    cash=np.where(acts,acts*pay[...,0]-pay[...,1]-np.tile([0.,.1,.25,.5],3),0.)
    u=0.
    for j in (3,2,1,0):
        u=np.nan_to_num((cash[:,:,:,j]+law.G*u).clip(-4,4),nan=-4.)
    gaps=np.isnan(cash).any((1,2,3))
    daily=np.stack([np.nansum(cash,(2,3)),u.sum(2)],-1)
    total=daily.sum(1)
    leave=total[:,None]-daily
    ok=(~gaps)&(total>1e-10).all(2)
    return np.c_[ok.sum(1),((leave>1e-10).all((1,3))&ok).sum(1),gaps.sum(1),
                 total[:,5],total.min(1),leave.min((1,2))]

def analyze(c,db,k,rows):
    a=c.a
    grid=np.arange(-8192,8193,dtype=int)
    w=rows[0].astype('<f4').astype(float)
    y=gelu(a.Z@w[:-2]+w[-2])
    ref=a.z0.argmax(1)
    # The removed channel is inactive on all observed alternatives.
    assert np.all(a.Hcur[:,:,k]==0)
    policy=[]
    diag=[]
    val=c.dev&(a.y>=0)
    cc=a.day<=a.days[5]
    for block in np.array_split(grid,65):
        z=a.z0[None]+block[:,None,None]/1024*y[None]
        pred=z.argmax(2)
        hit=(ref==a.y)&(a.y>=0)
        miss=(pred!=a.y[None])&hit
        dev=-log_softmax(z[:,val],2)[:,np.arange(val.sum()),a.y[val]].mean(1)
        policy.append(score_actions(db,z))
        diag.append(np.c_[miss[:,~c.tst].sum(1),miss[:,cc].sum(1),miss.sum(1),
                       (pred!=ref[None]).sum(1),dev])
    policy=np.concatenate(policy)
    diag=np.concatenate(diag)
    summary={}
    paths=policy[:,30:90]
    pairs,rev=np.unique(paths,axis=0,return_inverse=True)
    rev=rev.ravel()
    for grp,sl,p in [('C',slice(None,30),db['Y_pay'][120:240]),('F',slice(30,None),db['Y_pay'][240:])]:
        table=calc(pairs[:,sl],p)
        summary[grp]=table[rev]
    both=np.minimum(summary['C'][:,0],summary['F'][:,0])
    bounds={}
    for tag,allowed in [('all',np.ones(len(grid),bool)),('no_lost_hit',diag[:,2]==0),('no_flip',diag[:,3]==0)]:
        b=both[allowed]
        bounds[tag]=dict(grid_points=int(allowed.sum()),paired_paths=int(len(np.unique(rev[allowed]))),
            best_minimum=int(b.max()),full=int((b==12).sum()),
            both_delete_one=int(((np.minimum(summary['C'][:,1],summary['F'][:,1])==12)&allowed).sum()))
    def record(j):
        q=grid[j]/1024
        z=a.z0+q*y
        ref=control(db,z)
        for tag in ('C','F'):
            w=ref[tag]
            m=summary[tag][j]
            assert w['max_gaps']==0 or m[2]>0
            np.testing.assert_allclose(w['nominal'][0],m[3],atol=1.e-10)
            np.testing.assert_allclose(w['nominal'][3],m[4],atol=1.e-10)
        return dict(coefficient=float(q),test=quality(a,z,c.tst),hourly={s:summary[s][j].tolist() for s in ('C','F')})
    nominated=np.flatnonzero(diag[:,0]==0)
    best=min(nominated,key=lambda j:(diag[j,4],abs(grid[j])))
    gate=np.flatnonzero((summary['C'][:,0]==12)&(diag[:,1]==0))
    pin=None
    if len(gate):
        pin=record(max(gate,key=lambda j:(summary['C'][j,6],summary['C'][j,5],-abs(grid[j]))))
    return dict(bounds=bounds,early_classification=record(best),C_retained_count=len(gate),C_choice=pin)

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    path=Path(sys.argv[1])
    circuit=Circuit(path)
    market=law.load(path/'R13/control/sample.npz')
    out={}
    for name,k,rows in compile_edits(circuit):
        if name in ('unit','linear_negative','linear_positive'):
            out[name]=analyze(circuit,market,k,rows)
            print(name,out[name]['bounds'],file=sys.stderr,flush=True)
    print(json.dumps(out,indent=2,allow_nan=False))
