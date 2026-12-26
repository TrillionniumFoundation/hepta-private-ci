"""Numerical single-request path. Only x and one validated atom enter inference."""
from capped import (c,m,np,sys,Path,json,dataset,scale,NC,N,K,MODE,ACTIONS,
                    stats_for,stats,summary,baseline,build,compact,stressed)
from local_center import residual_bank,design
from draw import counts,active,decode


def fit(train):
    """Persist only the chosen model, which uses acoustic style and spatial corrections."""
    x=train[1]
    im=x[:,182:282]
    offsets=[.35*np.tile(x[:,142:182],(1,24)),im,np.tile(im,(1,6))]
    residual=[y-v[:,None] for y,v in zip(train[2][1:],offsets,strict=True)]
    mean=[g.mean(0) for g in residual]
    z=design(x,True,'accent')
    center=z.mean(0)
    z-=center
    sc=np.maximum(.035,z.std(axis=(0,1)))
    z/=sc
    probes=z.reshape(-1,z.shape[-1])
    sys=probes.T@probes+.1*len(probes)*np.eye(z.shape[-1])
    weights=[]
    for g,b in zip(residual[1:],mean[1:],strict=True):
        e=(g-b).reshape(len(x),4,-1,100).mean(2).transpose(0,2,1).reshape(-1,4)
        weights.append(np.linalg.solve(sys,probes.T@e))
    bank=residual_bank(train,('baseline','accent'))
    return dict(center=center,scale=sc,static=weights[0],motion=weights[1],
              **{f"read{j}":v for j,v in enumerate(mean)},
              **{f"perturb{j}":v for j,v in enumerate(bank[1:])})


def inference(params,x,atom):
    if not isinstance(atom,int) or not 0<=atom<NC or x.shape!=(422,) or not np.all(np.isfinite(x)):
        raise ValueError("one input and legal integer atom required")
    mode,opt=divmod(atom,N)
    im=x[182:282]
    z=(design(x[None],True,'accent')[0]-params['center'])/params['scale']
    heads=[np.tile(.35*x[142:182],24),im,np.tile(im,6)]
    for j in range(3):
        heads[j]=heads[j]+params[f"read{j}"][mode]
    heads[1]+=z@params['static'][:,mode]
    heads[2]+=np.tile(z@params['motion'][:,mode],6)
    if opt:
        amp,donor=divmod(opt-1,K)
        for j,gain in enumerate(ACTIONS[amp]):
            if gain:
                heads[j]+=gain*params[f"perturb{j}"][donor,mode]
    return [np.eye(4)[mode]]+[np.rint(255*y.clip(0.,1.))/255 for y in heads]


def model_digest(params):
    import hashlib
    h=hashlib.sha256()
    for name,values in sorted(params.items()):
        h.update(name.encode())
        h.update(np.asarray(values.shape,dtype='<u8').tobytes())
        h.update(values.astype('<f8').tobytes())
    return h.hexdigest()


def verify(bags):
    from tempfile import TemporaryDirectory
    model=fit(bags[0])
    law=active()
    assert law['spec']==['baseline','accent']
    with TemporaryDirectory(dir=Path.cwd()) as folder:
        path=Path(folder)/"weights.npz"
        np.savez(path,**model)
        with np.load(path,allow_pickle=False) as archive:
            reloaded={k:archive[k] for k in archive.files}
        assert model_digest(model)==model_digest(reloaded)
    report=dict(sha256=model_digest(model),realizations=0,
                scalars=sum(int(v.size) for v in model.values()))
    w=scale(bags[0])
    for tag,bag in zip(('dev','reference','two_phrases'),bags[1:],strict=True):
        a,x,y,_=bag
        # Validate the actual selected readout for each possible choice before scoring.
        outputs=[]
        for obs in x:
            for atom in range(NC):
                outputs.append(inference(reloaded,obs,atom))
        arrays=[np.asarray(u).reshape(len(a),NC,-1) for u in zip(*outputs)]
        report['realizations']+=int(len(a)*NC)
        del outputs
        from local_center import local_mean
        mu=local_mean(bags[0],x,law['spec'])
        changes=[]
        for j in range(1,4):
            b=reloaded[f"perturb{j-1}"].transpose(1,0,2)[None]
            pred=mu[j][:,:,None]
            joined=np.concatenate([pred]+[pred+r[j-1]*b for r in ACTIONS],axis=2)
            byte=np.rint(255*joined.reshape(len(a),NC,-1).clip(0,1))/255
            changes.append(int((byte!=arrays[j]).sum()))
        assert not any(changes),changes
        assert np.all(arrays[0]==np.eye(4)[MODE])
        table=build(bags[0],bag,law['spec'])
        result=dict(different=changes)
        for bits in (8,16):
            u=np.asarray(counts(bits,law))/(1<<bits)
            values,rows=stats_for(table,u)
            record=stats(values,rows)
            h=c.average(table[1],a)
            rho=1.645/np.sqrt(len(h)-1)
            high=stressed(h,u,rho)[0]
            result[bits]=dict(variation=float(abs(compact(law)-u).sum()/2),
                 high=high,mean=record['mean'],limit95=record['h95'],actors_above=record["actors_above"],
                 above=record["out_of_range"])
        report[tag]=result
    return report


if __name__=="__main__":
    print(json.dumps(verify(dataset(*map(Path,sys.argv[1:]))),allow_nan=False))

