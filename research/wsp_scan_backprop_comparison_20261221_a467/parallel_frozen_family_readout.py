"""Independent readout of immutable CE selections; no input channel back to fit.

Resource amendment: each family's selection file must exist before scoring it.
The fitter has fixed source/parameters and never reads this directory. Metrics
are not used to change any still-running candidate, selector, or model.
"""
from pathlib import Path
import datetime,hashlib,json,os,signal,sys,time
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
sys.dont_write_bytecode=True
OLD=Path('/home/agent/.cache/wsp-scan-bp-run-a467-v1/wsp_scan_bp_work')
FIT=Path('/home/agent/.cache/wsp-scan-bp-run-a467-v2/wsp_scan_bp_work/evidence')
OUT=Path('/home/agent/.cache/wsp-scan-bp-run-a467-v2/independent_readout')
OUT.mkdir(exist_ok=False)
START=time.monotonic();CPU=time.process_time()
DEADLINE=(OLD/'evidence/PROTOCOL.json').stat().st_mtime+1200
COUNTS={'attempts':0,'completed':0,'attempt_rows':0,'completed_rows':0}
def save(name,value):
    path=OUT/name;raw=(json.dumps(value,indent=2,sort_keys=True)+'\n').encode()
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
def progress():
    tmp=OUT/'PROGRESS.tmp';tmp.write_text(json.dumps({'counts':COUNTS,'wall_seconds':time.monotonic()-START,'cpu_seconds':time.process_time()-CPU}));tmp.replace(OUT/'PROGRESS.json')
save('PROTOCOL.json',{'schema':'scan-independent-fixed-family-readout-v1','frozen_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
     'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
     'fit_source_sha256':'52bb8c8742010faf9a93cfa6db7339a97abc019f7165b564384760deeaa7de7b',
     'fit_protocol_sha256':'1e885d98ec687e9e7a8d0ea87eab0eacd9e7469ad1cbd609e62b8f7e4296bbab',
     'families':['seq_grad_full','seq_grad_emb_head','seq_grad_new_row','same257'],
     'selector':'Already immutable per-family training-CE selection; no candidate/test-score selection',
     'resource_amendment':'Score immutable per-family selections concurrently with unchanged fitting. Original global all-family-before-test gate is relaxed only in this independent process; no feedback channel into fitter source.',
     'deadline_epoch':DEADLINE,'torch_imported':False,'optimizer_steps':0,'test_scores_not_used_to_modify_fit':True})
def check():
    if time.time()>DEADLINE-3:raise TimeoutError('shared original1200second wall deadline')
def main():
    sys.path.insert(0,str(OLD/'upstream'))
    import numpy as np
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256
    from weightcode.data import scan as S
    from weightcode.evalkit import scanskill as K
    from weightcode.evalkit.patch_check import predict
    inst=load_instance(OLD/'downloads/hf/weights/instances/ncc5c260f')
    assert inst.params_sha256=='9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc'
    base=inst.params
    def forward(params,x):
        check();COUNTS['attempts']+=1;COUNTS['attempt_rows']+=len(x);progress()
        result=inst.forward(params,x)
        COUNTS['completed']+=1;COUNTS['completed_rows']+=len(x);progress()
        return result
    built=S.build_condition_splits(OLD/'downloads/scan','addprim_jump')
    assert params_sha256(built.sealed)=='32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a'
    new={k:v[built.sealed['part']==S.PART_NEW] for k,v in built.sealed.items()}
    old={k:v[built.sealed['part']==S.PART_OLD] for k,v in built.sealed.items()}
    base_pred={name:predict(forward,base,a['x'],256) for name,a in (('new',new),('old',old))}
    results={}
    for family in ('seq_grad_full','seq_grad_emb_head','seq_grad_new_row','same257'):
        path=FIT/'families'/ (family+'.json')
        while not path.is_file():check();time.sleep(1)
        frozen=path.read_bytes();selected=json.loads(frozen)['selected']
        child={k:v.copy() for k,v in base.items()}
        if selected['name']!='base':
            meta=json.loads((FIT/'candidates'/(selected['name']+'.json')).read_bytes())
            arrays_path=FIT/'candidates'/(selected['name']+'.npz')
            assert hashlib.sha256(arrays_path.read_bytes()).hexdigest()==meta['npz']['sha256']
            with np.load(arrays_path,allow_pickle=False) as z:
                for t in meta['tensors']:
                    if t['mode']=='dense_values':child[t['name']]=z[t['key']].copy()
                    else:child[t['name']].reshape(-1)[z[t['index']]]=z[t['value']]
        assert params_sha256(child)==selected['child_params_sha256']
        score=K.scan_readout_arrays(new,old,forward,base,child,256,base_pred=base_pred)
        score.update(family=family,selected=selected,immutable_selection_sha256=hashlib.sha256(frozen).hexdigest(),scorer='original NumPy forward.py and scan_readout_arrays')
        save(family+'.json',score);results[family]=score
        print(json.dumps({'family_completed':family,'elapsed_seconds':time.monotonic()-START}),flush=True)
    return {'completed':True,'results':results}
try:result=main()
except BaseException as e:result={'completed':False,'exception_type':type(e).__name__,'error':str(e)}
result.update(counts=COUNTS,wall_seconds=time.monotonic()-START,cpu_seconds=time.process_time()-CPU,optimizer_steps=0,backward_calls=0)
save('RESULT.json',result)
print(json.dumps({'completed':result['completed'],'counts':COUNTS,'wall_seconds':result['wall_seconds']}),flush=True)
