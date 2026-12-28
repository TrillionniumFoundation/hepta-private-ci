"""Negative control. Permute only fitting labels inside each of the two fitting days."""
from alter import Protocol, Path, sys, json, np

def study(root,count=127):
    out={}
    for joint in (False,True):
        p=Protocol(root,joint)
        def once(flag):
            weight={l.k:l.calculate(1.,'alter',l.stats(flag[p.fit])) for l in p.layers}
            z,info=p.preview(weight)
            return p.error(z,p.test)+[int(info['budget'])]
        observed=once(p.flag)
        controls=np.array([once(p.permute()) for _ in range(count)])
        out[('readout','joint')[joint]]=dict(observed=observed,draws=len(controls),
            inverses=p.undone,below_or_equal=int((controls[:,2]<=observed[2]).sum()),
            below_uniform=int((controls[:,2]<=.25).sum()),budget=int(controls[:,3].sum()),
            joint_error_quantiles=np.quantile(controls[:,2],[0,.05,.5,.95,1]).tolist())
    return out
if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    print(json.dumps(study(Path(sys.argv[1])),indent=1,allow_nan=False))
