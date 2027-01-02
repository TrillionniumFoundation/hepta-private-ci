import os,resource,time
START=time.perf_counter()
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
resource.setrlimit(resource.RLIMIT_CPU,(20,20))
resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024**2,2*1024**2))
import ast,difflib,hashlib,json,platform,runpy,sys,traceback
from pathlib import Path
BASE=Path('/home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_uniform_r7r2_replica_v3')
OLD='hcsn-ctmc-uniform-r7r2-20261231-v2-durable'
NEW='hcsn-ctmc-uniform-r7r2-20261231-v3-durable'
FENCE=Path('/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2cce7d20f-13a23-5096/launch.json')
def write(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:
        f.write(text.encode('utf-8'));f.flush();os.fsync(f.fileno())
    if path.read_text()!=text:raise IOError('byte readback mismatch')
def dump(path,value):write(path,json.dumps(value,ensure_ascii=False,indent=2)+'\n')
record={'request_id':NEW,'status':'started','scientific_modules_imported':0,'new_scientific_evaluations':0,'stages':[]}
try:
    inp=json.load(sys.stdin)
    expected={'old_payload':'bfa787911496c0562d26181bdab735e93a29fb33ab8b6c8d53c40bc222b4d2aa','old_child':'efcf4ac5ae6e5e464a1507e47112a5b342f7a25cdea50e7b6766bdf8eaf1c595','old_controller':'fb2c7415214cbf1ff8f0661b6c254795055505f033fde4a0a345e03e25c66bb5','old_builder':'07030a641a69008e8456eb7ea47da11512e0b6a4fc3118472c801582ec71e4f1'}
    for name,sha in expected.items():
        assert hashlib.sha256(inp[name].encode()).hexdigest()==sha
    fence_raw=FENCE.read_bytes()
    assert hashlib.sha256(fence_raw).hexdigest()=='01c537c9cb43a35c5271c6a87b165b1d746c9dfa4639e5b74865400f50b2dca2'
    fence=json.loads(fence_raw)
    assert fence['backend']=='retired_unobserved' and fence['original_request_must_not_be_replayed'] is True
    assert fence['request_digest']=='c6fbcef98f2b645c542051a0b51c52e73df1f6449fa2f40137cbe4c0f6a53e95'
    assert BASE.parent.is_dir() and BASE.parent.resolve()==BASE.parent and not BASE.exists()
    v=os.statvfs(BASE.parent);free=v.f_bavail*v.f_frsize
    assert free>=256*1024**2
    matches=[]
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        left,right=line.split(' - ',1);mount=left.split()[4]
        for a,b in (('\\040',' '),('\\011','\t'),('\\012','\n'),('\\134','\\')):mount=mount.replace(a,b)
        p=Path(mount)
        if BASE==p or p in BASE.parents:matches.append((len(p.parts),mount,right.split()[0]))
    depth=max(r[0] for r in matches);selected=[r for r in matches if r[0]==depth]
    assert len(set(r[2] for r in selected))==1 and selected[-1][2] not in ('tmpfs','ramfs')
    BASE.mkdir()
    dump(BASE/'PREPARATION_STARTED.json',record)
    for name,value in inp.items():write(BASE/(name+'.py'),value)
    child=inp['old_child'].replace(OLD,NEW)
    controller=inp['old_controller'].replace('_replica_v2','_replica_v3')
    assert inp['old_child'].count(OLD)==1 and inp['old_controller'].count('_replica_v2')==1
    assert child.replace(NEW,OLD)==inp['old_child']
    assert controller.replace('_replica_v3','_replica_v2')==inp['old_controller']
    for name,value in (('child.py',child),('controller.py',controller)):write(BASE/name,value)
    comp={name:hashlib.sha256((BASE/name).read_bytes()).hexdigest() for name in ('child.py','controller.py')}
    builder=inp['old_builder'].replace(OLD,NEW)
    lines=builder.splitlines(keepends=True)
    indices=[i for i,line in enumerate(lines) if line.startswith('COMPONENT_HASHES = ')]
    assert len(indices)==1
    lines[indices[0]]='COMPONENT_HASHES = '+repr(comp)+'\n'
    builder=''.join(lines);write(BASE/'build_payload.py',builder)
    tree=ast.parse(inp['old_payload'])
    assignments={n.targets[0].id:n.value for n in tree.body if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)}
    def get_json(node):
        assert isinstance(node,ast.Call) and len(node.args)==1
        return json.loads(ast.literal_eval(node.args[0]))
    sources=get_json(assignments['FILES']);hashes=get_json(assignments['FILE_SHA256'])
    source_rows=[]
    for relative,text in sources.items():
        p=Path(relative);assert not p.is_absolute() and '..' not in p.parts
        raw=text.encode();assert hashlib.sha256(raw).hexdigest()==hashes[relative]
        write(BASE/'fixed_source'/relative,text)
        source_rows.append({'path':relative,'bytes':len(raw),'sha256':hashes[relative]})
    sys.argv=[str(BASE/'build_payload.py'),'--source-root',str(BASE/'fixed_source'),'--output',str(BASE/'cloud_payload.py')]
    runpy.run_path(str(BASE/'build_payload.py'),run_name='__main__')
    payload=(BASE/'cloud_payload.py').read_text()
    expected_payload=inp['old_payload'].replace(OLD,NEW).replace('_replica_v2','_replica_v3').replace(expected['old_child'],comp['child.py'])
    assert payload==expected_payload
    receipt=json.loads((BASE/'cloud_payload.STATIC.json').read_text())
    receipt.update(preparation_elapsed_seconds_including_static_restore=time.perf_counter()-START,
        actual_resources={'affinity':sorted(os.sched_getaffinity(0)),'as':resource.getrlimit(resource.RLIMIT_AS),'cpu':resource.getrlimit(resource.RLIMIT_CPU),'fsize':resource.getrlimit(resource.RLIMIT_FSIZE)},
        source_rows=source_rows,original_source_bytes_identical=True,all_scientific_parameters_gates_budgets_unchanged=True,
        payload_exact_identity_and_directory_substitution_verified=True,
        earlier_v2_job='1a2cce7d20f-13a23-5096',
        earlier_v2_fence_sha256=hashlib.sha256(fence_raw).hexdigest(),
        earlier_v2_history='unknown; future original launch fenced; current quiescence unverified',
        original_v1_archive_gap_preserved=True,independent_replication_not_historical_recovery=True,
        persistent_mount={'mount':selected[-1][1],'type':selected[-1][2]},free_bytes_before=free,
        component_minimal_diffs={name:''.join(difflib.unified_diff(inp[{'child.py':'old_child','controller.py':'old_controller','build_payload.py':'old_builder'}[name]].splitlines(keepends=True),(BASE/name).read_text().splitlines(keepends=True),fromfile='replica_v2/'+name,tofile='replica_v3/'+name)) for name in ('child.py','controller.py','build_payload.py')})
    dump(BASE/'PREPARATION.json',receipt)
    dump(BASE/'OWNER.json',{'request_id':NEW,'payload_sha256':receipt['payload_sha256'],'source_commit':receipt['scientific_source_commit'],'scientific_started':False,'historical_v1_v2_not_reconstructed':True})
    (BASE/'run').mkdir()
    export={name:(BASE/name).read_text() for name in ('child.py','controller.py','build_payload.py','cloud_payload.py','PREPARATION.json')}
    dump(BASE/'EXPORT.json',export)
    record.update(status='completed',elapsed_seconds=time.perf_counter()-START)
    dump(BASE/'PREPARATION_TERMINAL.json',record)
    print(json.dumps({'status':'prepared_not_dispatched','base':str(BASE),'payload_sha256':receipt['payload_sha256'],'payload_bytes':receipt['payload_bytes'],'runner_component_sha256':comp,'builder_sha256':receipt['builder_sha256'],'preparation_seconds':record['elapsed_seconds'],'new_scientific_evaluations':0,'exact_minimal_payload_diff':True},sort_keys=True),flush=True)
except BaseException as exc:
    record.update(status='failed',error=repr(exc),elapsed_seconds=time.perf_counter()-START)
    if BASE.exists():
        try:dump(BASE/'PREPARATION_FAILURE.json',record)
        except BaseException as save_error:record['save_error']=repr(save_error)
    print(json.dumps(record,sort_keys=True),flush=True);raise
