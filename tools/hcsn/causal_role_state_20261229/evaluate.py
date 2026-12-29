"""Retrospective replay. Read both selectors before each update. No cross-file state."""
from bridge import *
import json,tempfile
ARMS=['physical_carry','physical_reset','direct_carry','direct_reset']


def replay(roles,ps,op):
    n=len(ps)
    p=ps.reshape(-1,9)
    rows=roles.reshape(-1)
    need(p.shape==(n*320,9) and len(rows)==len(p) and rows.max()<8,'arrays')
    logs=np.log(p)
    coeffs=[np.stack((q,q),axis=1) for q in encode(logs)]
    before=np.empty((len(p),4,9))
    b=np.full((8,2,9),B0,np.int64)
    a=np.full_like(b,A0)
    f=np.zeros_like(b,dtype=np.float64)
    mx=0.
    for i,r in enumerate(rows):
        if i%320==0:
            b[:,1]=B0
            a[:,1]=A0
            f[:,1]=0.
        before[i,:2]=decode(a[r])
        before[i,2:]=f[r]
        b[r],a[r]=op(tuple(c[i] for c in coeffs),b[r],a[r],int(r),i)
        f[r]=f[r]*RHO+logs[i]
        mx=max(mx,float(abs(decode(a[r])-f[r]).max()))
    loss=-np.log((softmax(before,axis=2)*p[:,None,:]).sum(2)).reshape(n,320,4)
    need(np.array_equal(loss[0,:,0],loss[0,:,1]),'first window')
    delta=abs(loss[:,:,:2]-loss[:,:,2:])
    need(mx<=BOUND and delta.max()<=2*BOUND,'roundoff bound')
    return dict(windows=n,minimum=float(logs.min()),max_logit=mx,max_loss=float(delta.max()),
          whole=loss[n//2:].mean((0,1)).tolist(),first=loss[0].mean(0).tolist(),
          initial=loss[n//2:,:64].mean((0,1)).tolist(),tail=loss[n//2:,256:].mean((0,1)).tolist())


def summarize(files):
    scores=np.array([f['whole'] for f in files])
    gap=scores[:,1]-scores[:,0]
    residual=scores[:,0]-scores[:,2]
    return dict(mean=scores.mean(0).tolist(),gain=float(gap.mean()),wins=int((gap>1e-10).sum()),
           losses=int((gap< -1e-10).sum()),minimum_gain=float(gap.min()),
           min_delete=float((gap.sum()-gap.max())/(len(gap)-1)),
           mean_residual=float(residual.mean()),max_abs_residual=float(abs(residual).max()))


def run(folder):
    ref=json.loads((ONLINE/'LOCALITY.json').read_bytes())['groups']
    groups={k:[] for k in ref}
    with tempfile.TemporaryDirectory() as t:
        op=Native(t)
        for i in range(51):
            with np.load(folder/f'{i:02}.npz',allow_pickle=False) as z:
                g,h=str(z['group']),str(z['blob'])
                prior=ref[g]['files'][len(groups[g])]
                need(h==prior['blob'],'blob')
                record=replay(z['roles'],z['p'][:,:,0,:],op)
            for key in ['whole','initial','tail']:
                need(np.max(abs(np.subtract(record[key][2:],prior[key][2:4])))<1e-11,'reference')
            groups[g].append(dict(blob=h,**record))
            if i%10==0:print('file',i,flush=True,file=sys.stderr)
    return dict(arms=ARMS,bound=BOUND,scale=S,groups={k:dict(files=v,summary=summarize(v))
                for k,v in groups.items()},hia=op.report)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
