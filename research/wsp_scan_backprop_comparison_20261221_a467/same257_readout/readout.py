"""One fixed public SCAN child readout; exact old/new parameter bytes, no fit."""
from pathlib import Path
import datetime,gzip,hashlib,io,json,os,resource,signal,sys,time,traceback
HERE=Path(__file__).resolve().parent
WALL=time.monotonic();CPU=time.process_time()
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
sys.dont_write_bytecode=True
P=json.loads((HERE/'PROTOCOL.json').read_bytes())
COUNTS={'forward_attempts':0,'forward_completed':0,'rows_attempted':0,'rows_completed':0,'gradient_calls':0,'optimizer_steps':0,'base_forward_calls':0}
ASSETS=Path('/home/qian-qi/wsp_weightcode_scan_training_preparation_20261221_a467_v1')

def save(name,value):
    raw=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    with (HERE/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
def event(kind,rows):
    row={'event':kind,'rows':rows,'counts':COUNTS,'wall_seconds':time.monotonic()-WALL,'cpu_seconds':time.process_time()-CPU}
    with (HERE/'FORWARD_LEDGER.jsonl').open('a') as f:f.write(json.dumps(row)+'\n');f.flush();os.fsync(f.fileno())
def alarm(_signum,_frame):raise TimeoutError('frozen readout CPU/wall budget')

def main():
    with (HERE/'RUN_CLAIM.json').open('xb') as f:f.write((json.dumps({'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'protocol_sha256':hashlib.sha256((HERE/'PROTOCOL.json').read_bytes()).hexdigest()})+'\n').encode())
    resource.setrlimit(resource.RLIMIT_CPU,(P['CPU_seconds_cap'],P['CPU_seconds_cap']+1))
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGXCPU,alarm);signal.alarm(P['wall_seconds_cap']-15)
    manifest_raw=(HERE/'SOURCE_MANIFEST.json').read_bytes()
    assert hashlib.sha256(manifest_raw).hexdigest()==P['source_manifest_sha256']
    manifest=json.loads(manifest_raw)
    assert manifest['commit']==P['source_commit']
    for item in manifest['files']:
        raw=(ASSETS/'upstream'/item['path']).read_bytes()
        assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==item['sha'],item['path']
    sys.path.insert(0,str(ASSETS/'upstream'))
    import numpy as np
    from weightcode.baselines.instance_io import load_instance
    from weightcode.common.identity import params_sha256
    from weightcode.data import scan as S
    from weightcode.evalkit import scanskill as K
    instance=load_instance(ASSETS/'archived_instance/ncc5c260f')
    base=instance.params
    assert instance.params_sha256==P['parent_params_sha256']
    assert hashlib.sha256((ASSETS/'archived_instance/ncc5c260f/forward.py').read_bytes()).hexdigest()==P['forward_file_sha256']
    patch_raw=(HERE/'PATCH.json').read_bytes();assert hashlib.sha256(patch_raw).hexdigest()==P['patch_sha256']
    patch=json.loads(patch_raw);assert patch['parent_params_sha256']==P['parent_params_sha256']
    child={k:v.copy() for k,v in base.items()};guarded=0
    for t in patch['tensors']:
        before=child[t['name']]
        assert list(before.shape)==t['shape'] and before.dtype.str==t['dtype']
        indices=np.asarray(t['indices'],dtype=np.int64)
        assert np.unique(indices).size==indices.size and np.all((indices>=0)&(indices<before.size))
        assert before.reshape(-1)[indices].astype('<f4').tobytes().hex()==t['before_hex']
        values=np.frombuffer(bytes.fromhex(t['after_hex']),dtype='<f4')
        assert len(values)==len(indices) and np.isfinite(values).all()
        before.reshape(-1)[indices]=values;guarded+=len(indices)
    assert guarded==257==patch['changed_words']
    assert params_sha256(child)==P['child_params_sha256']==patch['child_params_sha256']
    changed=sum(int(np.count_nonzero(v.view(np.uint32)!=child[k].view(np.uint32))) for k,v in base.items())
    assert changed==257
    with np.load(ASSETS/'splits/historical_sealed.npz',allow_pickle=False) as z:sealed={k:z[k] for k in z.files}
    assert params_sha256(sealed)==P['test_content_sha256']
    new={k:v[sealed['part']==S.PART_NEW] for k,v in sealed.items()}
    old={k:v[sealed['part']==S.PART_OLD] for k,v in sealed.items()}
    assert len(new['x'])==2568 and len(old['x'])==1000
    cache_raw=gzip.decompress((HERE/'base_predictions.npz.gz').read_bytes())
    assert hashlib.sha256(cache_raw).hexdigest()==P['base_predictions_sha256']
    with np.load(io.BytesIO(cache_raw),allow_pickle=False) as z:cache={k:z[k] for k in z.files}
    reference={name:K.part_summary(a['y'],cache[name],cache[name]) for name,a in (('new',new),('old',old))}
    assert reference['new']['em_child']==0 and reference['old']['em_child']==0.996
    save('RECONSTRUCTION.json',{'source_files_verified':len(manifest['files']),'parent_params_sha256':instance.params_sha256,'child_params_sha256':params_sha256(child),'old_bytes_verified':True,'new_bytes_verified':True,'changed_words':changed,'test_content_sha256':params_sha256(sealed),'base_cache_sha256':P['base_predictions_sha256'],'numpy':np.__version__,'python':sys.version,'base_reference':reference,'counts_before_forward':COUNTS})
    predictions=[]
    def forward(parameters,x):
        if params_sha256(parameters)!=P['child_params_sha256']:
            COUNTS['base_forward_calls']+=1
            raise ValueError('only the frozen child may run a new forward')
        COUNTS['forward_attempts']+=1;COUNTS['rows_attempted']+=len(x);event('begin',len(x))
        output=instance.forward(parameters,x)
        predictions.append(np.argmax(output,axis=-1).astype(np.int64))
        COUNTS['forward_completed']+=1;COUNTS['rows_completed']+=len(x);event('complete',len(x))
        return output
    score=K.scan_readout_arrays(new,old,forward,base,child,256,base_pred=cache)
    assert COUNTS['forward_completed']==15 and COUNTS['rows_completed']==3568
    prediction=np.concatenate(predictions)
    target=HERE/'PREDICTIONS.npz';np.savez_compressed(target,new=prediction[:2568],old=prediction[2568:])
    return {'completed':True,'readout':score,'child_params_sha256':params_sha256(child),
            'predictions_file_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'no_parameter_selection':True,
            'no_new_parameters_fitted':True,'source_commit':P['source_commit'],'test_content_sha256':P['test_content_sha256']}

try:result=main()
except BaseException as e:result={'completed':False,'exception_type':type(e).__name__,'error':str(e),'traceback':traceback.format_exc()}
signal.alarm(0)
result.update(counts=COUNTS,wall_seconds=time.monotonic()-WALL,cpu_seconds=time.process_time()-CPU,max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
save('RESULT.json',result)
print(json.dumps(result),flush=True)
sys.exit(0 if result['completed'] else 1)
