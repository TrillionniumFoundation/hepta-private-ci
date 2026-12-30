"""Observation checks on a cold, protected first-block output. Uses no fitted parameters."""
import numpy as np
if __package__:
    from . import hia_child as h
else:
    import hia_child as h


def field(bank,latent,logical):
    cfg,w=bank.cfg,bank.w
    require=h.need
    # Reconstruct only the known observation operator for diagnosis. Actual reads use all 24 layers.
    blocks=[]
    for start in range(0,len(bank.x),128):
        x=bank.x[start:start+128]
        hidden=x@w["input_projection.weight"].T+w["input_projection.bias"]
        z=hidden/np.sqrt((hidden*hidden).mean(axis=1,keepdims=True)+cfg.rms_eps)
        def layer(key):
            p="blocks.0."+key
            return z@w[p+".weight"].T+w[p+".bias"]
        drive,clock=layer("drive"),layer("time")
        b=h.m.c.r.flow(drive[:,None],clock[:,None])[:,0]
        gate=h.m.c.r.sigmoid(layer("gate"))
        rows=(gate*(6*(b-.375)))[:,bank.inp]
        blocks.append(rows.astype(float)*cfg.effective_residual_scale/bank.unit)
    g=np.vstack(blocks)
    n,q=g.shape
    require(n==q==h.HEIGHT and bank.unit>0,"operator domain")
    diag=np.diag(g)
    off=(np.abs(g).sum(axis=1)-abs(diag))
    margin=float(np.min(abs(diag)-off))
    identity_error=float(np.max(abs(diag-1)+off))
    singular=np.linalg.svd(g,compute_uv=False)
    # Known design matrix at the physical probes, not a training or inference path.
    calibrated=(latent[:,bank.out].astype(float)-bank.initial)/bank.unit
    residual=float(np.max(np.abs(calibrated-g@logical)))
    require(margin>0 and singular[-1]>0 and identity_error*12+residual<.25,"observability")
    # Remove the final stimulus. Solve a concrete real-valued null direction for remaining rows.
    e=np.zeros(n)
    e[-1]=1.
    direction=np.linalg.solve(g,e)
    response=g@direction
    hidden=float(abs(response[:-1]).max())
    require(hidden<1e-10 and abs(response[-1]-1)<1e-10,"missing-probe witness")
    # Check the physical protected rows. There are no later-layer residual writes to them.
    for i in range(cfg.layers):
        prefix="blocks.%d.out."%i
        require(not w[prefix+"bias"][bank.out].any(),"protected bias")
        if i:
            require(not w[prefix+"weight"][bank.out].any(),"late write")
    require(not w[h.TENSOR][bank.out,:h.m.act.J].any(),"ACT contribution")
    return dict(rows=n,cols=q,margin=margin,min_sv=float(singular[-1]),max_sv=float(singular[0]),
                condition=float(singular[0]/singular[-1]),row_error=identity_error,
                measured_residual=residual,derived_bound=identity_error*12+residual,
                absent_null_max=hidden,missing_response=float(response[-1]),
                offset_unit=float(bank.unit),linear_dimension=n*logical.shape[1])


def role_softmax(table):
    z=table.astype(float)
    a=np.exp(z-z.max(axis=1,keepdims=True))
    return a/a.sum(axis=1,keepdims=True)


def shift(before,after):
    old,new=(h.extract(x,"turn") for x in (before,after))
    expected=np.zeros_like(old)
    expected[0]=1
    h.need(np.array_equal(new-old,expected),"targeted common shift")
    delta=float(abs(role_softmax(new)-role_softmax(old)).max())
    h.need(delta==0,"probability invariance")
    return dict(changed=int(np.count_nonzero(new-old)),probability_delta=delta)
