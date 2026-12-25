"""One bounded serialization of the saved step2048 endpoint. No model execution."""
from pathlib import Path
import argparse,copy,ctypes,gzip,hashlib,io,json,os,resource,subprocess,sys,time,traceback,zipfile
from datetime import datetime,timezone
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'
def put(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def pinread(path,pin):
    p=Path(path);s=p.stat();b=p.read_bytes()
    need((len(b),sha(b))==(pin['bytes'],pin['sha256']),str(path)+' pinned bytes')
    need((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==(p.stat().st_dev,p.stat().st_ino,p.stat().st_size,p.stat().st_mtime_ns,p.stat().st_ctime_ns),'stable read')
    return b
def load(protocol_path,expected):
    raw=Path(protocol_path).read_bytes();need(sha(raw)==expected,'frozen serialization protocol')
    p=json.loads(raw);pinread(__file__,p['source']);return raw,p,Path(p['execution_root'])
def worker(protocol_path,expected):
    _,p,root=load(protocol_path,expected);started=time.monotonic();out=root/'output';out.mkdir(exist_ok=False)
    try:
        source=pinread(p['source_archive']['path'],p['source_archive'])
        endpoint=pinread(p['endpoint_archive']['path'],p['endpoint_archive'])
        with zipfile.ZipFile(io.BytesIO(source)) as z:
            original=z.read('protocols/autograd2048.json')
            need(sha(original)==p['original_planning_protocol_sha256'],'original local planning protocol')
            op=json.loads(original)
            for name,pin in op['source_pins'].items():
                b=z.read(name);need((len(b),sha(b))==(pin['bytes'],pin['sha256']),'original source '+name)
                put(root/name,b)
            put(root/'imported_planning/PROTOCOL_FROZEN.json',original)
        with zipfile.ZipFile(io.BytesIO(endpoint)) as z:
            need(len(z.namelist())==8 and len(set(z.namelist()))==8,'complete known endpoint archive')
            qraw=z.read('output/TRAINING_ENDPOINT.npz');tres=z.read('output/TRAINING_RESULT.json')
            trace=z.read('output/TRAINING_TRACE.jsonl');er=z.read('REGEN_EXECUTION_RECEIPT.json')
            for name in z.namelist():
                need(not Path(name).is_absolute() and '..' not in Path(name).parts,'safe imported path')
                b=z.read(name);need(len(b)<262144,'bounded imported member');put(root/'imported_endpoint'/name,b)
            need(z.read('PROTOCOL_FROZEN.json')==original,'training protocol byte identity')
        report=json.loads(tres);last=json.loads(trace.splitlines()[-1])
        need(report['status']=='COMPLETE_2048_TRUE_AUTOGRAD_UPDATES' and report['steps']==last['step']==2048,'saved exact terminal step')
        need(report['exact_continuous_primal']['feasible'] is True,'saved exact continuous gate')
        bpraw=pinread(p['BP4']['path'],p['BP4']);parentraw=pinread(p['parent_template']['path'],p['parent_template'])
        put(root/'INPUTS_FROZEN.json',canonical({'protocol_sha256':expected,'endpoint_npz':{'bytes':len(qraw),'sha256':sha(qraw)},
            'training_result':{'bytes':len(tres),'sha256':sha(tres)},'trace':{'bytes':len(trace),'sha256':sha(trace)},
            'source_archive':p['source_archive'],'endpoint_archive':p['endpoint_archive'],'BP4':p['BP4'],
            'parent_template':p['parent_template'],'counts':{'Actor':0,'solver':0,'backward':0,'DP':0}}))
        sys.path.insert(0,str(root/'source'))
        import numpy as np
        from robust_inner import nearest_f32_exact,fr
        from f32_codec import decode_f32,encode_f32
        need(ctypes.CDLL(None).fegetround()==0,'round-to-nearest')
        with np.load(io.BytesIO(qraw),allow_pickle=False) as z:
            need(set(z.files)=={'Q','multipliers'},'one complete training endpoint')
            q=z['Q'].copy()
        need(q.shape==(147,) and q.dtype==np.float64 and np.isfinite(q).all(),'complete finite final Q147')
        stored=np.asarray([nearest_f32_exact(fr(v)) for v in q],np.float32)
        stored[(q==0)&np.signbit(q)]=np.float32(-0.0)
        q=stored.astype(np.float64).reshape(3,49)
        baseline=decode_f32(bpraw);model=json.loads(gzip.decompress(parentraw));model['network']=copy.deepcopy(baseline)
        model['network']['w2'][:3]=q[:,:48].tolist();model['network']['b2'][:3]=q[:,48].tolist()
        blob,mapping=encode_f32(model);decoded=decode_f32(blob)
        def eq(a,b):return np.asarray(a,np.float64).shape==np.asarray(b,np.float64).shape and np.asarray(a,np.float64).tobytes()==np.asarray(b,np.float64).tobytes()
        need(eq(decoded['w1'],baseline['w1']) and eq(decoded['b1'],baseline['b1']) and eq(decoded['w2'][3],baseline['w2'][3]) and eq(decoded['b2'][3],baseline['b2'][3]),'fixed body and B')
        need(eq(np.c_[np.asarray(decoded['w2'])[:3],np.asarray(decoded['b2'])[:3]],q),'exact single-cast Q words')
        matched=(len(blob),sha(blob))==(p['expected_checkpoint']['bytes'],p['expected_checkpoint']['sha256'])
        put(out/('CANDIDATE_FROZEN.safetensors' if matched else 'REJECTED_HASH_MISMATCH.safetensors'),blob)
        need(matched,'only original checkpoint hash may be recovered')
        put(out/'CANDIDATE_FREEZE.json',canonical({'path':'output/CANDIDATE_FROZEN.safetensors','bytes':len(blob),'sha256':sha(blob),
            'mapping':mapping,'Actor_calls_before_freeze':0,'only_Q147_editable':True,
            'changed_Q_words':int(np.count_nonzero(stored.view('<u4')!=np.c_[np.asarray(baseline['w2'])[:3],np.asarray(baseline['b2'])[:3]].astype('<f4').reshape(-1).view('<u4'))),
            'physical_template_sha256':sha(json.dumps({k:v for k,v in model.items() if k!='network'},sort_keys=True,separators=(',',':'),allow_nan=False).encode())}))
        result={'status':'ORIGINAL_CHECKPOINT_EXACT_SHA_RECOVERED','checkpoint':p['expected_checkpoint'],
                'original_planning_gate':True,'original_Actor_quality':'PENDING','adopted_offline':False,
                'original_logs_recovered':False,'serialization_only':True,'numpy':np.__version__,'python':sys.version,
                'counts':{'Actor':0,'solver':0,'backward':0,'DP':0,'new_scientific_candidates':0},'wall_seconds':time.monotonic()-started}
        code=0
    except BaseException as e:
        result={'status':'SERIALIZATION_FAILED_PRESERVED','error':repr(e),'traceback':traceback.format_exc(),
                'counts':{'Actor':0,'solver':0,'backward':0,'DP':0},'wall_seconds':time.monotonic()-started};code=1
    put(out/'SERIALIZATION_RESULT.json',canonical(result));print(json.dumps(result,sort_keys=True),flush=True);return code
def supervisor(protocol_path,expected):
    raw,p,root=load(protocol_path,expected);root.mkdir(mode=0o700,exist_ok=False)
    put(root/'SERIALIZATION_PROTOCOL_FROZEN.json',raw);put(root/'SERIALIZATION_SOURCE.py',Path(__file__).read_bytes())
    env=os.environ.copy()
    for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):env[k]='1'
    env['PYTHONDONTWRITEBYTECODE']='1'
    def limits():
        resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912));resource.setrlimit(resource.RLIMIT_CPU,(30,30))
    cmd=[p['python_executable'],'-B',__file__,'--worker',protocol_path,expected]
    start=time.monotonic();utc=datetime.now(timezone.utc).isoformat()
    with (root/'worker.log').open('xb') as log:
        proc=subprocess.Popen(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT,preexec_fn=limits)
        try:code=proc.wait(timeout=60);state='exited'
        except subprocess.TimeoutExpired:proc.kill();code=proc.wait();state='wall_timeout'
    receipt={'state':state,'exit_code':code,'command':cmd,'started_utc':utc,'completed_utc':datetime.now(timezone.utc).isoformat(),
             'wall_seconds':time.monotonic()-start,'limits':{'CPU_soft_hard':[30,30],'AS':536870912,'wall':60},
             'counts':{'Actor':0,'solver':0,'backward':0,'DP':0}}
    put(root/'EXECUTION_RECEIPT.json',canonical(receipt))
    paths=[x for x in root.rglob('*') if x.is_file()]
    put(root/'MANIFEST.json',canonical({'files':[{'path':str(x.relative_to(root)),'bytes':x.stat().st_size,'sha256':sha(x.read_bytes())} for x in sorted(paths)]}))
    target=root/'SERIALIZATION_COMPLETE.private.zip'
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for f in sorted(root.rglob('*')):
            if f.is_file() and f!=target:z.write(f,str(f.relative_to(root)))
    b=target.read_bytes()
    print(json.dumps({'receipt':receipt,'archive':{'path':str(target),'bytes':len(b),'sha256':sha(b)}},sort_keys=True),flush=True)
    return code
if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='--worker':sys.exit(worker(sys.argv[2],sys.argv[3]))
    need(len(sys.argv)==3,'protocol path and hash required');sys.exit(supervisor(sys.argv[1],sys.argv[2]))
