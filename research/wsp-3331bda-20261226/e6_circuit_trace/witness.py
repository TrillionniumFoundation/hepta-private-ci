"""A known pair of bridge hypotheses and the sharp erasure/outlier threshold."""
from fixtures import *
from inverse import solve
from copy import deepcopy


def crossing(cfg):
    correction=Diagnosis((36,37),tuple((0,0.,0.)for _ in range(4)))
    return reload_cfg(dict(cfg,network=amend(cfg['network'],correction)))


def identify(exe,cfg):
    rival=crossing(cfg)
    panel=probes(DATA[4],12,True)
    q=measure(cfg,panel)
    # Permuting equal inputs still changes the order of additions after
    # materializing a column swap into W1. Compare the telemetry contract.
    assert np.max(abs(q-measure(rival,panel)))<1.e-12
    levels={}
    for count in (0,3,4):
        p=deepcopy(panel)
        for j in range(count):
            row=p[0][j][0]
            row['drive'][:2]=[-1,1]
            CTX.validate_public(row)
        x=inputs(cfg,p)
        a=measure(cfg,p,x)
        b=measure(rival,p,x)
        left=np.rint(a*(1<<BUDGET)).astype(np.int64)
        right=np.rint(b*(1<<BUDGET)).astype(np.int64)
        assert np.all(left[1:]==right[1:]) and np.array_equal(left[0,count:],right[0,count:])
        different=abs(left[0]-right[0])>2
        assert np.count_nonzero(different)==count
        measured=left[:,1:].copy()
        if count:measured[0,0]=right[0,1]
        mistakes=[np.count_nonzero(abs(measured-z[:,1:])>1,axis=1).tolist()for z in (left,right)]
        hypotheses,_,meta=solve(exe,cfg['network'],Samples(x[:,1:],measured,BUDGET),linear=False)
        if count<4:
            assert all(max(m)<=1 for m in mistakes)
            assert len(hypotheses)==2
        else:
            assert mistakes[1][0]==2 and max(mistakes[0])==1
        levels[str(count)]=dict(mistakes=mistakes,first_codes=left[0,:4].tolist(),
          second_codes=right[0,:4].tolist(),recovered=[h.bridge for h in hypotheses],**meta)
    return rival,levels
