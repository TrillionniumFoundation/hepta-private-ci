"""Use the pinned public reference module on synthetic arrays only."""
from pathlib import Path
import sys,hashlib,json,numpy as np
from steering import rms,feature,write
PINS={'rank1_steer.py':'ee654c733f0da6b2b0677657ef6e0a86ce731ca80ebbf10fde0bf1d372167153',
      'saliency.py':'2847ce5e7cbd6cf2399a8fb030537680ab3e039f9ea1ec841ec61fb7ed3261ee'}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def sample(seed):
    rng=np.random.default_rng(415903+seed)
    d=5+seed%13
    m=3*d
    k=3+seed%7
    norm=rng.normal(size=d)*.05
    h=rng.normal(size=(3*k,d))
    a=rng.normal(size=d)
    w=[rng.normal(size=shape)/np.sqrt(d) for shape in [(m,d),(m,d),(d,m)]]
    if seed%10==0:w[0]*=0
    return h,norm,*w,a

def compare(folder):
    from importlib.util import spec_from_file_location,module_from_spec
    from types import ModuleType
    root=folder/'src'/'wsp_toolkit'
    assert all(sha(root/f)==h for f,h in PINS.items())
    sys.modules['pinned_reference']=ModuleType('pinned_reference')
    for mod in ['saliency','rank1_steer']:
        nm='pinned_reference.'+mod
        spec=spec_from_file_location(nm,root/(mod+'.py'))
        src=module_from_spec(spec)
        sys.modules[nm]=src
        spec.loader.exec_module(src)
    errors=[]
    for seed in range(100):
        h,norm,gate,up,down,target=sample(seed)
        kwargs=dict(w_gate=gate,w_up=up,w_down=down,target_dir=target,post_attn_norm=norm,zero_centered_norm=True)
        reference=src.residual_rank1_edit(*np.split(h,3),**kwargs)
        f=feature(h,norm,gate,up)
        u,v,stats=write(f,down,target)
        local={'u':u,'v':v,'delta_w':np.outer(u,v)}
        errors.append({k:float(abs(x.astype('f4')-reference[k]).max()) for k,x in local.items()})
    dst=Path(__file__).resolve().parent
    return dict(tests=len(errors),match={k:sum(r[k]==0 for r in errors) for k in local},
       worst={k:max(r[k] for r in errors) for k in local},sources=PINS,numpy=np.__version__,
       scripts={n:sha(dst/n) for n in ('steering.py','agreement.py')})
if __name__=='__main__':
    assert __debug__
    print(json.dumps(compare(Path(sys.argv[1])),indent=2,sort_keys=True))
