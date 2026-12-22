"""One discarded 2,065-row step on exactly the known WSP support."""
from pathlib import Path
import hashlib,json,os,resource,signal,sys,time
HERE=Path(__file__).resolve().parent
ASSET=Path('/home/qian-qi/wsp_scan_strong_cpu_r2_20261222_a467/assets_stage_v1')
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
    t,c=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(120,121));resource.setrlimit(resource.RLIMIT_AS,(7<<30,7<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20));signal.alarm(180)
    for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
    sys.dont_write_bytecode=True
    prepared_raw=(ASSET/'ASSET_RESULT.json').read_bytes()
    assert pin(prepared_raw)['sha256']=='a08158d020642185f186b081291a4a195f4a9a10187d7621700cc44aee256a6a'
    prep=json.loads(prepared_raw)
    for name,p in prep['files'].items():assert pin((ASSET/'assets'/name).read_bytes())==p
    support_raw=(HERE/'SUPPORT_ONLY.json').read_bytes();support=json.loads(support_raw)
    sys.path.insert(0,str(ASSET/'assets/source'))
    import numpy as np,torch
    from weightcode.baselines.instance_io import load_instance
    from weightcode.baselines.fit import seqgrad as SG,scanrefs as R,runner
    from weightcode.common.identity import params_sha256
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.set_flush_denormal(True)
    assert torch.__version__=='2.15.0+cpu' and np.__version__=='2.3.5' and not torch.cuda.is_available()
    instance=load_instance(ASSET/'assets/downloads/hf/weights/instances/ncc5c260f');base=instance.params
    assert instance.params_sha256==support['parent_sha256']
    evidence=runner.load_scan_evidence(instance);fit=R.rulegen_fit_set('addprim_jump','full')
    xx,yy,record=R.fit_rows('rulegen_grad_full',instance,evidence,fit)
    fitpin=params_sha256({'x':xx,'y':yy})
    assert len(xx)==2065 and fitpin=='418c18a2f3418fb2b767d96c6099577b2b9a10cba007d3a4e01626f45730ba4a'
    masks={p['name']:np.zeros(base[p['name']].shape,dtype=bool) for p in support['tensors']}
    for p in support['tensors']:masks[p['name']].reshape(-1)[p['indices']]=True
    assert sum(int(v.sum()) for v in masks.values())==257
    x,y=(torch.from_numpy(np.ascontiguousarray(v)) for v in (xx,yy))
    s0,c0=time.monotonic(),time.process_time()
    snapshots=SG.adam_checkpoints(base,x,y,trainable=sorted(masks),lr=.001,checkpoints=(1,),seed=0,masks=masks,device='cpu')
    sc,sw=time.process_time()-c0,time.monotonic()-s0
    assert len(snapshots)==1 and snapshots[0][0]==1
    _,child,loss=snapshots[0];changed=0
    for name,value in base.items():
        actual=child[name];assert np.isfinite(actual).all()
        bits=actual.view(np.uint32)!=value.view(np.uint32)
        legal=masks.get(name,np.zeros(value.shape,dtype=bool))
        assert not np.any(bits&~legal),name
        changed+=int(bits.sum())
    assert 0<changed<=257
    r={'completed':True,'fit_rows':2065,'fit_sha256':fitpin,'support':pin(support_raw),
       'parent_sha256':instance.params_sha256,'discarded_probe_child_sha256':params_sha256(child),
       'allowed_coordinates':257,'changed_coordinates':changed,'outside_support_changes':0,
       'optimizer_updates':1,'training_ce':loss,'dev_queries':0,'test_queries':0,'candidate_for_selection':False,
       'step_CPU_seconds':sc,'step_wall_seconds':sw,'CPU_seconds':time.process_time()-c,'wall_seconds':time.monotonic()-t,
       'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'torch':torch.__version__,'numpy':np.__version__}
    with (HERE/'QUALIFICATION_RESULT.json').open('x') as f:json.dump(r,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(r),flush=True)
if __name__=='__main__':main()
