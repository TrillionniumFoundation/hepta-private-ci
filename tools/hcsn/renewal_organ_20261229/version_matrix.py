"""Check readback records of three complete sizes and both source versions. No inference here."""
import json
from pathlib import Path
D=Path(__file__).resolve().parent/'results'

def read(n):
    return json.loads((D/('version_'+n+'.json')).read_bytes())
def require(value,msg):
    if not value:raise ValueError(msg)
def run():
    b=read('build')
    out={}
    for size,tag in [('0.1B','01'),('0.5B','05'),('1B','1')]:
        expected=b['rebuilt'][size]
        if tag!='01':
            alt=read('build_'+tag)
            require(alt['profiles']==b['profiles'],'source profiles')
            require(alt['rebuilt'][size]==expected,'external rebuild '+size)
        r=read('probe_'+tag)
        require(r['export'] and r['optimization_steps']==0 and r['inputs']==[2,7,32],'mode')
        require(set(r['profiles'])=={'v1','v2'},'pair')
        for key,v in r['profiles'].items():
            p=v['profiles'][size]
            require(p['assigned_payload']==expected['ordered_payload'],'bytes')
            require(p['rng_unchanged'] and v['cross_profile_rejected'] and p['rejected_states']==3,'guards')
            require(p['tensors']==expected['tensors'],'complete tensors')
            require(p['assigned']==p['exported_parameters']==expected['counts']['parameter_scalars'],'size')
            require(len(p['heads'])==7 and p['export_nodes']>0,'heads')
            for name in ['parallel','continuation','export']:
                a=p[name+'_max_abs']
                require(set(a)=={'heads','state','hidden'} and all(0<=x<5e-5 for x in a.values()),'drift')
            require(p['reset_max_abs']['state']>.1,'reset control')
        diff=r['differences'][size]
        require(all(0<=v['absolute_max']<5e-5 and 0<=v['unequal']<=v['elements'] for v in diff.values()),'pair')
        out[size]=dict(parameters=expected['counts']['parameter_scalars'],tensors=expected['tensors'],
                       chunks=expected['equal_chunks'],head_differences=diff['heads']['unequal'])
    return out
if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2))
