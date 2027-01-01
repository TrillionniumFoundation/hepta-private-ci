"""One saved-bytes-only comparison; never execute the Colab entry or science."""
from __future__ import annotations
import ast, builtins, copy, encodings.cp437, hashlib, io, json, os
from pathlib import Path, PurePosixPath
import resource, signal, stat, sys, time, zipfile

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'run_once'
ARCHIVE=Path('/dev/shm/bd719729_wsp/dec9_colab_actual_v1/DEC9_CURRENT_SOURCE_COMPLETE.private.zip')
ARCHIVE_SIZE=17147815
ARCHIVE_SHA='a554fcdd591bf27be0f884bca8f303e4731056f48a8a983197b6b1acc29b7a28'
INNER='execution_once/DIAGNOSIS_CURRENT_SOURCE_EVIDENCE.private.zip'
INNER_SHA='c206d17a6d09291d60a88abb80419d069731976f18a13d872cecaac0f1d22155'
EXECUTION_ID='wsp-bd719729-dec9-finalization-packing-component-v2'
START=time.monotonic()
CURRENT_PHASE='startup'
COUNTS={}
RECORDS=[]

def need(ok,msg):
    if not ok: raise RuntimeError(msg)

def wire(x): return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

def digest(b): return hashlib.sha256(b).hexdigest()

def write_new(p,b):
    p=Path(p); p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb',closefd=False) as f:
            need(f.write(b)==len(b),'short write');f.flush();os.fsync(f.fileno())
    finally: os.close(fd)
    fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return {'path':str(p),'bytes':len(b),'sha256':digest(b)}

def phase(name):
    global CURRENT_PHASE
    CURRENT_PHASE=name
    return COUNTS.setdefault(name,dict(open_calls=0,read_calls=0,read_bytes_returned=0,
        lstat_calls=0,descriptor_attempts=0,descriptor_completed=0,descriptor_content_bytes=0))

def stop(*_): raise TimeoutError('packing-only wall/CPU deadline')

class MeteredFile:
    def __init__(self,f): self.f=f
    def __getattr__(self,name): return getattr(self.f,name)
    def __enter__(self): self.f.__enter__();return self
    def __exit__(self,*args): return self.f.__exit__(*args)
    def read(self,*args,**kw):
        b=self.f.read(*args,**kw);c=phase(CURRENT_PHASE)
        c['read_calls']+=1;c['read_bytes_returned']+=len(b);return b
    def readinto(self,*args,**kw):
        n=self.f.readinto(*args,**kw);c=phase(CURRENT_PHASE)
        c['read_calls']+=1;c['read_bytes_returned']+=n or 0;return n
    def readline(self,*args,**kw):
        b=self.f.readline(*args,**kw);c=phase(CURRENT_PHASE)
        c['read_calls']+=1;c['read_bytes_returned']+=len(b);return b
    def __iter__(self): return self
    def __next__(self):
        b=self.readline()
        if not b: raise StopIteration
        return b

ORIG_IO_OPEN=io.open
ORIG_BUILTIN_OPEN=builtins.open
ORIG_LSTAT=Path.lstat

def counted_open(factory):
    def op(*args,**kw):
        f=factory(*args,**kw);phase(CURRENT_PHASE)['open_calls']+=1
        return MeteredFile(f)
    return op

def counted_lstat(self,*args,**kw):
    r=ORIG_LSTAT(self,*args,**kw);phase(CURRENT_PHASE)['lstat_calls']+=1;return r

def install_io_meter():
    io.open=counted_open(ORIG_IO_OPEN)
    builtins.open=counted_open(ORIG_BUILTIN_OPEN)
    Path.lstat=counted_lstat

def restore_io_meter():
    io.open=ORIG_IO_OPEN;builtins.open=ORIG_BUILTIN_OPEN;Path.lstat=ORIG_LSTAT

def identity(p):
    s=p.lstat();need(stat.S_ISREG(s.st_mode),'regular input')
    h=hashlib.sha256();n=0
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b);n+=len(b)
    need(n==s.st_size,'stable input extent')
    return {'bytes':n,'sha256':h.hexdigest()}

def normalized_member(name):
    p=PurePosixPath(name)
    need(bool(p.parts) and not p.is_absolute() and '..' not in p.parts and '.' not in p.parts and p.as_posix()==name
         and not name.endswith('/'),'canonical regular archive member')
    return p

def archive_members(z,expected):
    info=z.infolist();need(len(info)==expected,'fixed archive count')
    names=[x.filename for x in info]
    need(len(set(names))==len(names),'unique members')
    need(sum(x.file_size for x in info)<=100*1024**2,'bounded saved archive')
    for i in info:
        normalized_member(i.filename)
        need(not i.is_dir() and not i.flag_bits&1,'regular unencrypted member')
        mode=(i.external_attr>>16)&0xffff
        need(not stat.S_ISLNK(mode) and (not stat.S_IFMT(mode) or stat.S_ISREG(mode)),
             'saved archive has special member')
    return set(names)

def copy_member(z,name,target,expected=None):
    target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    h=hashlib.sha256();n=0
    if target.exists():
        with z.open(name) as f:
            for b in iter(lambda:f.read(1048576),b''):h.update(b);n+=len(b)
        d={'bytes':n,'sha256':h.hexdigest()}
        need(identity(target)==d,'duplicate saved paths differ')
    else:
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        try:
            with z.open(name) as src,os.fdopen(fd,'wb',closefd=False) as dst:
                for b in iter(lambda:src.read(1048576),b''):
                    n+=len(b);need(n<=100*1024**2,'member extent');h.update(b)
                    need(dst.write(b)==len(b),'short fixture write')
                dst.flush();os.fsync(dst.fileno())
        finally:os.close(fd)
        d={'bytes':n,'sha256':h.hexdigest()}
    if expected is not None:
        need(d=={'bytes':expected['bytes'],'sha256':expected['sha256']},'saved member identity')
    return d

def restore_fixture(task):
    phase('fixture_saved_bytes')
    need(identity(ARCHIVE)=={'bytes':ARCHIVE_SIZE,'sha256':ARCHIVE_SHA},'original saved ZIP')
    task.mkdir(mode=0o700,parents=True,exist_ok=False);mapping={};source_reads=[]
    with zipfile.ZipFile(ARCHIVE) as outer:
        names=archive_members(outer,26)
        manifest=json.loads(outer.read('CLOUD_EXPORT_MANIFEST.json'))
        rows=manifest['members'];need(len(rows)==25,'outer originals')
        old_root=PurePosixPath(rows[0]['path']).parent
        need(rows[0]['member']=='CLOUD_METADATA.json','fixed root derivation')
        need(names=={r['member'] for r in rows}|{'CLOUD_EXPORT_MANIFEST.json'},'outer membership')
        for d in rows:
            rel=normalized_member(d['member']).as_posix()
            need(PurePosixPath(d['path'])==old_root/rel,'old task path identity')
            got=copy_member(outer,rel,task/rel,d);mapping[rel]=got
            source_reads.append({'archive':'outer','member':rel,'target':rel,**got})
    inner_path=task/INNER
    need(identity(inner_path)=={'bytes':16763032,'sha256':INNER_SHA},'inner original')
    with zipfile.ZipFile(inner_path) as inner:
        names=archive_members(inner,1700)
        raw_manifest=inner.read('actual/ARTIFACT_MANIFEST.json')
        manifest=json.loads(raw_manifest);rows=manifest['members']
        need(len(rows)==1699 and names=={d['member'] for d in rows}|{'actual/ARTIFACT_MANIFEST.json'},
             'inner manifest complete')
        for d in rows:
            p=PurePosixPath(d['path']);need(p.is_relative_to(old_root),'inner path outside saved task')
            rel=normalized_member(p.relative_to(old_root).as_posix()).as_posix()
            got=copy_member(inner,d['member'],task/rel,d)
            need(rel not in mapping or mapping[rel]==got,'duplicate mapping identity')
            mapping[rel]=got;source_reads.append({'archive':'inner','member':d['member'],'target':rel,**got})
        rel='execution_once/ARTIFACT_MANIFEST.json'
        got=write_new(task/rel,raw_manifest);mapping[rel]={'bytes':got['bytes'],'sha256':got['sha256']}
        source_reads.append({'archive':'inner','member':'actual/ARTIFACT_MANIFEST.json','target':rel,**mapping[rel]})
    need(len(mapping)==1707,'frozen saved reconstruction membership')
    for p in sorted([task,*[q for q in task.rglob('*') if q.is_dir()]],reverse=True):
        fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    write_new(RUN/'FIXTURE_CUSTODY.json',wire({'files':mapping,'copy_origins':source_reads,
        'original_task_reconstructed_only_from_saved_members':True,
        'unknown_unsaved_original_files_not_claimed':True,'array_decodes':0}))
    return mapping

def load_selected(path,patched,task):
    raw=path.read_bytes();tree=ast.parse(raw,filename=str(path))
    names={'need','sha','wire','descriptor','all_task_files','LimitedFile','export_artifact'}
    if patched:names.add('_inventory_signature')
    functions=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names]
    need({n.name for n in functions}==names,'exact selected function set')
    constants=[]
    if patched:
        expected={'TASK_INVENTORY_ENTRY_LIMIT':8192,'TASK_INVENTORY_DEPTH_LIMIT':32}
        for n in tree.body:
            if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in expected:
                need(ast.literal_eval(n.value)==expected[n.targets[0].id],'actual inventory constant')
                constants.append(n)
        need(len(constants)==2,'exact inventory constants')
    nodes=constants+functions
    ns={'__builtins__':builtins,'Path':Path,'hashlib':hashlib,'json':json,'os':os,
        'stat':stat,'time':time,'zipfile':zipfile,'TASK':task,
        'KEY':EXECUTION_ID,'SUCCESS':START+28,'TRANSPORT':{'attempts':0,'completed':0,
        'compressed_bytes_completed':0,'uncompressed_bytes_completed':0},'CHILD_ATTEMPTS':0}
    # Only these exact source AST definitions are compiled; no module body,
    # execute_package, submission_main, transport, worker, or model is evaluated.
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),'exec'),ns)
    need('execute_package' not in ns and 'submission_main' not in ns,'science entry absent')
    descriptor=ns['descriptor']
    def measured_descriptor(p):
        c=phase(CURRENT_PHASE);c['descriptor_attempts']+=1
        d=descriptor(p);c['descriptor_completed']+=1;c['descriptor_content_bytes']+=d['bytes']
        return d
    ns['descriptor']=measured_descriptor
    return ns

def selected(mapping,inner_present):
    result={}
    for rel,d in mapping.items():
        if rel.startswith(('raw/','official/')):continue
        if rel.startswith('execution_once/') and inner_present and rel not in (
            INNER,'execution_once/OWNER_TERMINAL.json'):continue
        result[rel]=d
    return result

def run_case(label,original,patched,mapping,inner_present):
    expect=selected(mapping,inner_present)
    need(len(expect)==(25 if inner_present else 1673),'frozen selector membership')
    results=[]
    for name,ns in (('original',original),('patched',patched)):
        stage=label+'_'+name;phase(stage)
        out=RUN/stage;out.mkdir(mode=0o700,exist_ok=False)
        old_cwd=Path.cwd();t=time.monotonic();cpu=time.process_time()
        try:
            os.chdir(out)
            archive=ns['export_artifact'](0 if inner_present else 1,
                None if inner_present else {'type':'DeclaredPackingFixture','message':'saved scientific prefixes; no child executed'},
                {'packing_component_only':True,'no_scientific_execution':True})
            work_bytes=sum(d['bytes'] for d in ns['all_task_files']())
            need(work_bytes==sum(d['bytes'] for d in mapping.values()),'same final work-byte semantics')
            counts=copy.deepcopy(COUNTS[stage])
            results.append({'implementation':name,'archive':archive,'work_bytes':work_bytes,
                'wall_seconds':time.monotonic()-t,'cpu_seconds':time.process_time()-cpu,
                'io':counts,'expected_members':len(expect)})
        finally:os.chdir(old_cwd)
    phase(label+'_independent_archive_comparison')
    checked=[]
    with zipfile.ZipFile(results[0]['archive']['path']) as a,zipfile.ZipFile(results[1]['archive']['path']) as b:
        expected_names=set(expect)|{'CLOUD_EXPORT_MANIFEST.json'}
        need(set(a.namelist())==set(b.namelist())==expected_names,'exact same archive namespaces')
        need(len(a.namelist())==len(b.namelist())==len(expected_names),'no duplicate export members')
        for name in sorted(expected_names):
            x=a.read(name);y=b.read(name);need(x==y,'member byte mismatch')
            d={'bytes':len(x),'sha256':digest(x)}
            if name!='CLOUD_EXPORT_MANIFEST.json':need(d==expect[name],'export differs from saved original')
            else:
                ma,mb=json.loads(x),json.loads(y);need(ma==mb,'manifest semantic mismatch')
                need(ma['one_scientific_child_attempts']==0,'component no child')
            checked.append({'member':name,**d,'raw_equal':True})
    need(results[1]['io']['descriptor_content_bytes']<results[0]['io']['descriptor_content_bytes'],
         'patch did not remove excluded/repeated content hashing')
    record={'case':label,'pass':True,'inner_archive_present':inner_present,'runs':results,
        'all_member_bytes_equal':True,'manifest_semantics_equal':True,'checked_members':checked}
    RECORDS.append(record);write_new(RUN/(label+'.json'),wire(record))

def audit(event,args):
    if event=='import' and args:
        name=str(args[0])
        need(name.split('.')[0] not in ('numpy','torch','scipy','torchvision','random','secrets'),
             'forbidden numerical or RNG import')
    if event.startswith(('socket.','subprocess.','ctypes.')) or event in ('os.system','os.posix_spawn','os.fork'):
        raise PermissionError('packing component forbids network/native/process work')
    if event=='open' and len(args)>2 and isinstance(args[0],(str,bytes)):
        flags=args[2] if isinstance(args[2],int) else 0
        if flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):
            p=os.path.abspath(os.fsdecode(args[0]))
            need(p.startswith(str(RUN)+os.sep),'component writes only under new run_once')

def main():
    if RUN.exists():raise RuntimeError('one-shot output already exists; no retry')
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    resource.setrlimit(resource.RLIMIT_CPU,(9,10))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(100*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));os.sched_setaffinity(0,{0})
    signal.setitimer(signal.ITIMER_REAL,max(.001,START+28-time.monotonic()))
    need(not any(x in sys.modules for x in ('numpy','torch','scipy','torchvision','random','secrets')),
         'fresh stdlib-only component')
    RUN.mkdir(mode=0o700,exist_ok=False);sys.addaudithook(audit)
    error=None;success=False;first_failure=None
    try:
        sf_raw=(ROOT/'SOURCE_FREEZE.json').read_bytes();sf=json.loads(sf_raw)
        need(sf['execution_count_authorized']==1,'one component authorization')
        for d in sf['files']:
            b=(ROOT/d['path']).read_bytes();need(len(b)==d['bytes'] and digest(b)==d['sha256'],'frozen source bytes')
        env=json.loads((ROOT/'ENVIRONMENT.json').read_bytes())
        need(sys.version==env['python_version'] and sys.executable==env['python_executable'],'actual interpreter')
        for d in env['runtime_key_files']:
            need(identity(Path(d['path']))=={'bytes':d['bytes'],'sha256':d['sha256']},'runtime key bytes')
        write_new(RUN/'INTENT.json',wire({'execution_id':EXECUTION_ID,'source_freeze_sha256':digest(sf_raw),
            'input_zip':{'path':str(ARCHIVE),'bytes':ARCHIVE_SIZE,'sha256':ARCHIVE_SHA},
            'packaging_only':True,'new_scientific_calls':0,'resource':{'wall_external_s':30,'cpu_soft_hard_s':[9,10],
             'address_space_bytes':512*1024**2,'affinity':[0]},'runtime_key_count':len(env['runtime_key_files'])}))
        install_io_meter()
        mapping=restore_fixture(RUN/'private_fixture'/'TASK')
        task=RUN/'private_fixture'/'TASK'
        original=load_selected(ROOT/'original/cloud_entry.py',False,task)
        patched=load_selected(ROOT/'source/cloud_entry.py',True,task)
        run_case('complete_inner_archive',original,patched,mapping,True)
        phase('withhold_inner_only_in_private_fixture')
        held=RUN/'private_fixture'/'held_original_inner.zip'
        os.rename(task/INNER,held);removed=mapping.pop(INNER)
        try:run_case('saved_prefix_without_inner',original,patched,mapping,False)
        finally:
            os.rename(held,task/INNER);mapping[INNER]=removed
        phase('declared_symlink_rejection')
        link=task/'000_DECLARED_SYMLINK_NEGATIVE';os.symlink(task/'CLOUD_METADATA.json',link)
        rejection=[]
        try:
            for name,ns in (('original',original),('patched',patched)):
                t=time.monotonic();cpu=time.process_time()
                try:ns['all_task_files']()
                except RuntimeError as exc:
                    need(str(exc)=='no task symlink','unexpected rejection')
                    rejection.append({'implementation':name,'rejected':True,'error':str(exc),
                        'wall_seconds':time.monotonic()-t,'cpu_seconds':time.process_time()-cpu})
                else:raise RuntimeError('symlink accepted')
        finally:link.unlink()
        RECORDS.append({'case':'declared_symlink_rejection','pass':True,'observations':rejection})
        phase('fixture_postcheck')
        after={p.relative_to(task).as_posix():identity(p) for p in task.rglob('*') if p.is_file()}
        need(after==mapping,'fixture original saved bytes not restored')
        need(identity(ARCHIVE)=={'bytes':ARCHIVE_SIZE,'sha256':ARCHIVE_SHA},'input original ZIP changed')
        for d in sf['files']:
            b=(ROOT/d['path']).read_bytes();need(len(b)==d['bytes'] and digest(b)==d['sha256'],'source changed')
        need(len(RECORDS)==3 and all(x['pass'] for x in RECORDS),'complete predeclared cases')
        success=True
    except BaseException as exc:
        first_failure={'phase':CURRENT_PHASE,'type':type(exc).__name__,'message':str(exc),
            'elapsed_s':time.monotonic()-START,'process_cpu_s':time.process_time(),
            'cpu_limit':list(resource.getrlimit(resource.RLIMIT_CPU))}
        error=first_failure
    finally:
        restore_io_meter();signal.setitimer(signal.ITIMER_REAL,0)
        result={'schema':'hepta.dec9.finalization-packing-component-result.v1','execution_id':EXECUTION_ID,
            'pass':success,'first_failure':first_failure,'records':RECORDS,'actual_io_by_phase':COUNTS,
            'read_byte_definition':'Bytes actually returned by wrapped file read/readinto/readline APIs; ZIP container reads are compressed bytes. Not kernel physical IO. Descriptor bytes separately count successful whole-file content hashes; do not sum overlapping categories.',
            'wall_before_result_fsync_s':time.monotonic()-START,'process_cpu_before_result_fsync_s':time.process_time(),
            'peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
            'actor_model_forward_gradient_rng_H_SDK_calls':0,'execute_package_calls':0,'submission_main_calls':0,
            'original_cloud_failure_unchanged':True,'new_cloud_workflow_qualified':False,
            'new_colab_execution_requires_new_source_and_admission_identity':True,
            'same_saved_input_not_complete_original_task_custody_claim':True,
            'reconstructed_private_fixture_restored':success}
        result_desc=write_new(RUN/'RESULT.json',wire(result))
        terminal={'schema':'hepta.dec9.finalization-packing-component-terminal.v1',
            'exit_code':0 if success else 1,'result':result_desc,'success':success,
            'elapsed_before_terminal_fsync_s':time.monotonic()-START,
            'cpu_before_terminal_fsync_s':time.process_time()}
        write_new(RUN/'TERMINAL.json',wire(terminal))
        need(time.monotonic()-START<30,'component final wall cap')
        need(time.process_time()<10,'component final CPU cap')
        print(json.dumps({'exit_code':0 if success else 1,'result':result_desc,
             'elapsed_after_terminal_fsync_s':time.monotonic()-START,
             'cpu_after_terminal_fsync_s':time.process_time(),'scope':'packing-only; no science'},sort_keys=True),flush=True)
    return 0 if success else 1

if __name__=='__main__':raise SystemExit(main())
