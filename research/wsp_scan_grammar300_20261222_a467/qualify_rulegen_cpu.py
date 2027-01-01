"""One discarded original full-batch Adam step for resource qualification only."""
from pathlib import Path
import hashlib,json,os,resource,signal,sys,time,traceback
HERE=Path(__file__).resolve().parent
ASSET=Path('/home/qian-qi/wsp_scan_strong_cpu_r2_20261222_a467/assets_stage_v1')
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
    start,cpu=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(120,121));resource.setrlimit(resource.RLIMIT_AS,(6*1024**3,6*1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
    def expire(*args):raise TimeoutError('180s resource qualification limit')
    signal.signal(signal.SIGALRM,expire);signal.alarm(180)
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS'):os.environ[key]='1'
    sys.dont_write_bytecode=True
    assets=json.loads((ASSET/'ASSET_RESULT.json').read_bytes())
    assert assets['completed'] and assets['git_blobs']==558
    for name,identity in assets['files'].items():assert pin((ASSET/'assets'/name).read_bytes())==identity,name
    frozen=json.loads((ASSET/'FROZEN.json').read_bytes())
    sys.path.insert(0,str(ASSET/'assets/source'))
    import numpy as np,torch
    from weightcode.baselines.instance_io import load_instance
    from weightcode.baselines.fit import seqgrad as SG,scanrefs as R,runner
    from weightcode.common.identity import params_sha256
    torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.set_flush_denormal(True)
    assert torch.__version__=='2.15.0+cpu' and not torch.cuda.is_available()
    instance=load_instance(ASSET/'assets/downloads/hf/weights/instances/ncc5c260f');base=instance.params
    assert instance.params_sha256==frozen['parent_sha256'] and instance.forward_sha256==frozen['forward_sha256']
    assert params_sha256(instance.evidence)==frozen['experience_sha256']
    evidence=runner.load_scan_evidence(instance);fit=R.rulegen_fit_set('addprim_jump','full')
    xx,yy,record=R.fit_rows('rulegen_grad_full',instance,evidence,fit)
    assert len(xx)==2065 and params_sha256({'x':xx,'y':yy})=='418c18a2f3418fb2b767d96c6099577b2b9a10cba007d3a4e01626f45730ba4a'
    counts={'optimizer_started':0,'optimizer_completed':0,'backward_started':0,'backward_completed':0,'torch_forward_rows':0}
    rb=SG.rebuild;back=torch.Tensor.backward;step=torch.optim.Adam.step
    def rebuild(params):
        m=rb(params)
        def hook(m,args,out):counts['torch_forward_rows']+=len(args[0])
        m.register_forward_hook(hook);return m
    def backward(self,*args,**kwargs):
        counts['backward_started']+=1;r=back(self,*args,**kwargs);counts['backward_completed']+=1;return r
    def update(self,*args,**kwargs):
        counts['optimizer_started']+=1;r=step(self,*args,**kwargs);counts['optimizer_completed']+=1;return r
    SG.rebuild=rebuild;torch.Tensor.backward=backward;torch.optim.Adam.step=update
    x,y=(torch.from_numpy(np.ascontiguousarray(a)) for a in (xx,yy))
    t,c=time.monotonic(),time.process_time()
    snapshots=SG.adam_checkpoints(base,x,y,trainable=R.trainable_for('rulegen_grad_full',base),lr=.001,
                                 checkpoints=(1,),seed=0,masks=None,device='cpu')
    step_cpu,step_wall=time.process_time()-c,time.monotonic()-t
    assert len(snapshots)==1 and snapshots[0][0]==1 and counts['optimizer_completed']==1
    child=snapshots[0][1]
    assert all(np.isfinite(v).all() for v in child.values())
    result={'completed':True,'schema':'hepta.scan.rulegen-cpu-resource-qualification.v1',
        'parent_sha256':instance.params_sha256,'discarded_probe_child_sha256':params_sha256(child),
        'fit_rows':len(xx),'fit_sha256':params_sha256({'x':xx,'y':yy}),
        'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'counts':counts,'dev_queries':0,'test_queries':0,'candidate_for_selection':False,
        'step_CPU_seconds':step_cpu,'step_wall_seconds':step_wall,
        'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,
        'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'torch':torch.__version__,'numpy':np.__version__,'python':sys.version}
    signal.alarm(0)
    with (HERE/'RULEGEN_RESOURCE_QUALIFICATION.json').open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(result),flush=True)
if __name__=='__main__':
    try:main()
    except BaseException as exc:
        with (HERE/'RULEGEN_RESOURCE_FAILURE.json').open('x') as f:json.dump({'error':repr(exc),'traceback':traceback.format_exc()},f,indent=2)
        raise
