"""Clock4 source/environment preparation. No candidate or compiler import."""
import os
from pathlib import Path
import platform
import shutil
import stat
import sys
import sysconfig
import time
import custody as C
import source_guard as Q
import clock_common as K

TOOLS=('python3','git','just','cargo','cargo-nextest','rustc','rustup','ld','ar','cc','protoc','dotslash','bazel','systemd-run','systemctl','sudo','env')

def work_for(a,binding):
    return K.work_for(a,binding)

def admit(capsule,msha):
    _,_,binding,_=K.load_capsule(capsule,msha);K.actions(binding)
    with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as f:
        f.write('production_parent_commit='+binding['production_revision']+'\n');f.flush();os.fsync(f.fileno())

def fixed_python_identity():
    """Bind the setup output, actual interpreter and its single library path.

    Resolving the selected executable is the existing tool-selection contract.
    The full stdlib walker remains no-follow and rejects every link object.
    No old run's interpreter hash is reused as a claim about this new runner.
    """
    selected=os.environ.get('CLOCK_SETUP_PYTHON_PATH','')
    location=os.environ.get('pythonLocation','')
    C.need(type(selected) is str and selected and Path(selected).is_absolute() and
           type(location) is str and location and Path(location).is_absolute(),
           'explicit actual setup-python output and installation root')
    prefix=Path(location)
    C.need(stat.S_ISDIR(prefix.lstat().st_mode) and prefix==Path(sys.base_prefix) and
           sys.prefix==sys.base_prefix and Path(selected)==prefix/'bin/python',
           'one ordinary actual CPython installation, no virtual environment')
    executable=Path(selected).resolve(strict=True)
    C.need(executable==Path(sys.executable).resolve(strict=True) and
           executable.parent==prefix/'bin' and stat.S_ISREG(executable.lstat().st_mode),
           'setup output resolves to the executing ordinary interpreter')
    C.need(sys.implementation.name=='cpython' and platform.python_implementation()=='CPython' and
           tuple(sys.version_info)==(3,12,16,'final',0) and sys.maxsize==(1<<63)-1 and sys.byteorder=='little',
           'exact CPython3.12.16 final x64 little-endian')
    library_dir=prefix/'lib'
    C.need(stat.S_ISDIR(library_dir.lstat().st_mode) and
           os.environ.get('LD_LIBRARY_PATH')==str(library_dir),
           'only the fixed Python library directory; no inherited loader suffix')
    soname=sysconfig.get_config_var('INSTSONAME')
    C.need(type(soname) is str and soname and Path(soname).name==soname and '/' not in soname,
           'actual single Python shared-library soname')
    library=library_dir/soname
    C.need(stat.S_ISREG(library.lstat().st_mode),'ordinary actual Python shared library')
    return {'schema':'hepta.clock4.fixed-python-identity.r3','implementation':'CPython',
            'version':[3,12,16,'final',0],'setup_output_path':selected,'installation_root':str(prefix),
            'executable':{'path':str(executable),**Q.stream_pin(executable,192*C.MiB)},
            'shared_library':{'path':str(library),**Q.stream_pin(library,192*C.MiB)},
            'LD_LIBRARY_PATH':str(library_dir),'byteorder':sys.byteorder,'pointer_bits':64}

def preflight(capsule,msha):
    capsule,_,binding,protocol=K.load_capsule(capsule,msha);a=K.actions(binding);work=work_for(a,binding)
    work.mkdir(mode=0o700)
    for n in ('evidence/control/commands','evidence/stages','evidence/source','evidence/graphs','evidence/products',
              'resources/bin','resources/tools','resources/tmp','resources/bazel-cache','cargo','target','products'):
        (work/n).mkdir(parents=True,mode=0o700)
    e=work/'evidence';K.free_guard(work,start=True);source=Path(sys.argv[4]).resolve(strict=True)
    selected_python=fixed_python_identity();C.save(e/'FIXED_PYTHON_PREFLIGHT.private.json',selected_python)
    C.need(source==Path(os.environ['GITHUB_WORKSPACE']).resolve(strict=True)/'source' and
           source not in work.parents and work not in source.parents,'separate exact source checkout')
    env={'PATH':os.environ['PATH'],'HOME':os.environ['HOME'],'LANG':'C.UTF-8','LC_ALL':'C.UTF-8',
         'GIT_OPTIONAL_LOCKS':'0','PYTHONDONTWRITEBYTECODE':'1'}
    C.need(not any(n.startswith(('CARGO_FEATURE_','CODEX_HIA_','RUSTY_V8_')) for n in os.environ),'no inherited HIA/V8/feature variables')
    C.need(not any(os.environ.get(n) for n in ('RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER')),'no compiler flag injection')
    git=shutil.which('git',path=env['PATH']);C.need(git is not None,'actual Git')
    head,_=Q.control([git,'-C',capsule,'rev-parse','HEAD'],e,'control_head',env=env)
    parent,_=Q.control([git,'-C',capsule,'rev-parse','HEAD^'],e,'control_parent',env=env)
    msg,_=Q.control([git,'-C',capsule,'show','-s','--format=%B','HEAD'],e,'control_message',env=env)
    changed,_=Q.control([git,'-C',capsule,'diff','--name-only','-z','HEAD^','HEAD'],e,'control_changed',env=env)
    C.need(head.decode().strip()==a['sha'] and parent.decode().strip()==binding['trigger_parent'] and
           msg.decode().count(K.MARKER)==1 and sorted(x.decode() for x in changed.split(b'\0') if x)==sorted(binding['trigger_changed_paths']),
           'exact original push/parent/marker/complete changed paths')
    C.save(e/'ORIGINAL_INTENT.json',{'actions':a,'binding':binding,'protocol':protocol,'retry':0,
           'capsule_manifest':C.pin(C.read(capsule/'CAPSULE_MANIFEST.json',2*C.MiB))},4*C.MiB)
    base=Q.tracked_inventory(source,binding['production_revision'],e,'source_base',git,env)
    tree,_=Q.control([git,'-C',source,'rev-parse','HEAD^{tree}'],e,'source_tree',env=env)
    C.need(tree.decode().strip()==binding['production_tree'],'exact original source tree');C.save(e/'SOURCE_BASE_INVENTORY.json',base,32*C.MiB)
    raw=C.read(capsule/'inputs/SOURCE_CAPSULE_R1.original.json',C.MiB)
    C.need(C.pin(raw)=={k:binding['source_capsule'][k] for k in ('bytes','sha256')},'frozen clock4 source')
    package=C.strict(raw);rows=package['files'];parents=package['before_files']
    C.need(len(rows)==len({r['path'] for r in rows})==4 and len(parents)==len({r['path'] for r in parents})==2,'four unique candidate and two parent paths')
    old={r['path']:r for r in parents};wanted={r['path']:r for r in base['files']}
    for r in parents:
        C.need(r['path'] in wanted and all(r[k]==wanted[r['path']][k] for k in ('bytes','sha256','git_blob')),'real production parent')
        C.need(r['content'].encode()==C.read(source/r['path'],C.MiB),'full exact parent bytes')
    for r in rows:
        n=C.relative(r['path']);p=source/n;b=r['content'].encode()
        C.need(C.pin(b)=={k:r[k] for k in ('bytes','sha256')},'new source full bytes')
        if str(n) in old:
            C.need(Q.stream_pin(p,C.MiB,True)=={k:old[str(n)][k] for k in ('bytes','sha256','git_blob')},'unchanged original parent')
            tmp=p.with_name(p.name+'.clock-source-new');C.write_new(tmp,b,C.MiB);os.replace(tmp,p)
        else:
            C.need(str(n) not in wanted and not p.exists(),'new path actually absent');C.write_new(p,b,C.MiB)
        os.chmod(p,0o644);C.fsync_dir(p.parent);got=Q.stream_pin(p,C.MiB,True)
        C.need(got=={k:r[k] for k in ('bytes','sha256','git_blob')},'applied complete source identity')
        wanted[str(n)]={'path':str(n),'mode':'100644',**got}
    final={'revision':base['revision'],'files':sorted(wanted.values(),key=lambda r:r['path']),'bytes':sum(r['bytes'] for r in wanted.values()),'source_capsule':C.pin(raw)}
    Q.recheck_inventory(source,final);C.save(e/'SOURCE_FINAL_INVENTORY.json',final,32*C.MiB)
    C.need(C.read(source/'codex-rs/Cargo.lock',2*C.MiB)==C.read(capsule/'inputs/Cargo.lock.original',2*C.MiB),'original lock before resolver')
    mutable={n:{'content':C.read(source/n,16*C.MiB).decode(),**Q.source_member_pin(source,n)} for n in sorted({r['path'] for r in rows}|set(K.LOCKS))}
    C.save(e/'source/MUTABLE_BEFORE.json',mutable,32*C.MiB)
    values={'CLOCK_WORK':str(work),'CLOCK_SOURCE':str(source),'CLOCK_EVIDENCE':str(e),'CLOCK_CAPSULE':str(capsule),
      'CLOCK_MANIFEST_SHA':msha,'CLOCK_RESOURCE':str(work/'resources'),'CLOCK_PRODUCTS':str(work/'products'),
      'CARGO_HOME':str(work/'cargo'),'CARGO_TARGET_DIR':str(work/'target'),
      'ACT_RESOURCE':str(work/'resources'),'ACT_BAZEL_REAL':str(work/'resources/tools/bazel-real'),
      'BAZEL_OUTPUT_USER_ROOT':str(work/'resources/bazel-cache/output'),'BAZEL_REPO_CONTENTS_CACHE':str(work/'resources/bazel-cache/contents'),
      'BAZEL_REPOSITORY_CACHE':str(work/'resources/bazel-cache/repositories'),'BAZEL_DISK_CACHE':str(work/'resources/bazel-cache/disk'),
      'DOTSLASH_CACHE':str(work/'resources/dotslash-cache'),'TMPDIR':str(work/'resources/tmp'),'TMP':str(work/'resources/tmp'),'TEMP':str(work/'resources/tmp'),
      'CARGO_BUILD_JOBS':'2','CARGO_NET_RETRY':'0','CARGO_HTTP_TIMEOUT':'60','CARGO_PROFILE_DEV_DEBUG':'0','CARGO_PROFILE_TEST_DEBUG':'0',
      'CARGO_INCREMENTAL':'0','PYTHONDONTWRITEBYTECODE':'1','PYTHONNOUSERSITE':'1','RUSTUP_TOOLCHAIN':'1.96.0','GIT_OPTIONAL_LOCKS':'0','NEXTEST_PROFILE':'local',
      'CLOCK_SETUP_PYTHON_PATH':selected_python['setup_output_path'],
      'pythonLocation':selected_python['installation_root'],'LD_LIBRARY_PATH':selected_python['LD_LIBRARY_PATH']}
    C.save(e/'PREPARATION_VALUES.private.json',values)
    with open(os.environ['GITHUB_ENV'],'a',encoding='utf-8') as f:
        for k,v in values.items():C.need('\n' not in v,'single-line environment');f.write(k+'='+v+'\n')
        f.flush();os.fsync(f.fileno())
    C.save(e/'LOG_BOUNDS_AFTER_PREFLIGHT.json',K.log_bounds(e))
    C.save(e/'PREPARATION_RESULT.json',{'status':'source-prepared','files':len(final['files']),'Rust_builds':0,'HIA_B3_builds':0,'clock_test_calls':0,'owner_calls':0})

def stdlib_failure(evidence,phase,roots,unique,total,detail):
    """Save only complete pinned prefix rows; never fabricate an unpinned entry."""
    prefix=[{"path":p,**unique[p]} for p in sorted(unique)]
    C.save(Path(evidence)/"STDLIB_INVENTORY_FAILURE.private.json",{
        "schema":"fee-act.production.stdlib-inventory-failure.r0",
        "phase":phase,"qualification_accepted":False,"roots":list(roots),
        "limits":{"files":4096,"aggregate_bytes":192*C.MiB,
                  "ordinary_files_only":True,"follow_links":False},
        "used_bytes":total,"remaining_bytes":192*C.MiB-total,
        "complete_prefix_count":len(prefix),"complete_prefix":prefix,
        "trigger":detail,"diagnostic_itself":{"candidate_calls":0,"official_calls":0,"native_calls":0},
        "caller_prior_execution_counts_not_inferred":True})
    C.fsync_dir(Path(evidence))


def stdlib_lstat_record(st):
    value=Q.source_object_identity(st)
    value["file_type"]=( "regular" if stat.S_ISREG(st.st_mode) else
        "directory" if stat.S_ISDIR(st.st_mode) else
        "symlink" if stat.S_ISLNK(st.st_mode) else
        "fifo" if stat.S_ISFIFO(st.st_mode) else
        "socket" if stat.S_ISSOCK(st.st_mode) else
        "character_device" if stat.S_ISCHR(st.st_mode) else
        "block_device" if stat.S_ISBLK(st.st_mode) else "other")
    return value


def stdlib_inventory(roots,evidence,phase):
    unique={};total=0
    def reject(code,path,message,st=None,error=None):
        stdlib_failure(evidence,phase,roots,unique,total,{
            "error_code":code,"path":str(path),"original_message":message,
            "lstat_before":None if st is None else stdlib_lstat_record(st),
            "exception":None if error is None else {"type":type(error).__name__,
                "message":str(error),"errno":getattr(error,"errno",None)}})
        C.need(False,message)
    def inspect(path,code):
        try:return path.lstat()
        except OSError as error:
            reject(code,path,"stdlib lstat failed",error=error)
    def walk_error(error):
        reject("DIRECTORY_ENUMERATION_ERROR",error.filename,
               "complete stdlib directory enumeration failed",error=error)
    def pin_failure(detail):
        stdlib_failure(evidence,phase,roots,unique,total,detail)
    for root_name in roots:
        root=Path(root_name)
        if not root.is_absolute():reject("ROOT_NOT_ABSOLUTE",root,"frozen stdlib root")
        st=inspect(root,"ROOT_LSTAT_ERROR")
        if not stat.S_ISDIR(st.st_mode):reject("ROOT_NOT_DIRECTORY",root,"frozen stdlib root",st)
        for here,ds,fs in os.walk(root,followlinks=False,onerror=walk_error):
            ds[:]=[d for d in ds if d not in ("site-packages","dist-packages","__pycache__")]
            for name in ds:
                directory=Path(here)/name;st=inspect(directory,"DIRECTORY_LSTAT_ERROR")
                if not stat.S_ISDIR(st.st_mode):
                    reject("DIRECTORY_NOT_ORDINARY",directory,"ordinary stdlib directory",st)
            for name in fs:
                p=Path(here)/name
                if p.suffix in (".pyc",".pyo"):continue
                if str(p) in unique:continue
                if len(unique)>=4096:
                    try:st=p.lstat();error=None
                    except OSError as error_value:st=None;error=error_value
                    reject("STDLIB_COUNT_EXCEEDED",p,"complete stdlib count bound",st,error)
                value=Q.stream_pin(p,192*C.MiB-total,on_failure=pin_failure)
                total+=value["bytes"];unique[str(p)]=value
    return [{"path":p,**unique[p]} for p in sorted(unique)]

def kernel_observation():
    """Only read real kernel interfaces; no namespace or clock mutation."""
    p=Path('/proc/self/ns/time');before=p.stat();fd=os.open(p,os.O_RDONLY|os.O_CLOEXEC)
    try:
        held=os.fstat(fd);link=os.readlink(p)
        C.need((before.st_dev,before.st_ino)==(held.st_dev,held.st_ino) and link=='time:['+str(held.st_ino)+']','held real time namespace')
        boot=C.read_kernel('/proc/sys/kernel/random/boot_id',128)
        offsets=C.read_kernel('/proc/self/timens_offsets',4096);rows={}
        for line in offsets.decode('ascii').splitlines():
            k,s,n=line.split();C.need(k in ('monotonic','boottime') and k not in rows,'exact clock offset names')
            rows[k]=[int(s),int(n)];C.need(0<=int(n)<1000000000,'canonical nanoseconds')
        C.need(set(rows)=={'monotonic','boottime'},'two complete offsets')
        import uuid
        C.need(str(uuid.UUID(boot.decode().strip()))+'\n'==boot.decode(),'complete canonical boot UUID')
        nanos=time.clock_gettime_ns(time.CLOCK_BOOTTIME);C.need(0<nanos//1000<1<<64,'checked boottime microseconds')
        after=p.stat();C.need((after.st_dev,after.st_ino)==(held.st_dev,held.st_ino),'same actual namespace')
        return {'boot_id_hex':boot.hex(),'time_namespace_link':link,'namespace_dev':held.st_dev,'namespace_ino':held.st_ino,
                'offsets_original_hex':offsets.hex(),'offsets':rows,'CLOCK_BOOTTIME_ns':nanos,
                'scope':'read-only readiness; not Rust qualification'}
    finally:os.close(fd)

def environment(capsule,msha):
    capsule,_,binding,_=K.load_capsule(capsule,msha);a=K.actions(binding);work=work_for(a,binding);e=work/'evidence'
    K.free_guard(work);K.log_bounds(e);values=C.strict(C.read(e/'PREPARATION_VALUES.private.json'))
    C.need(all(os.environ.get(k)==v for k,v in values.items()),'original prepared values')
    C.need(not any(k.startswith(('CARGO_FEATURE_','CODEX_HIA_','RUSTY_V8_')) for k in os.environ),'no HIA/V8 environment')
    path=str(work/'cargo/bin')+os.pathsep+str(work/'resources/bin')+os.pathsep+os.environ['PATH']
    env={k:os.environ[k] for k in ('HOME','RUSTUP_HOME') if k in os.environ};env.update(values)
    env.update(PATH=path,LANG='C.UTF-8',LC_ALL='C.UTF-8',RUST_BACKTRACE='1',RUST_MIN_STACK='8388608')
    selected_python=fixed_python_identity()
    C.need(selected_python==C.strict(C.read(e/'FIXED_PYTHON_PREFLIGHT.private.json')),'same selected Python since preflight')
    tools=Q.tool_inventory(TOOLS,path);versions={}
    C.need(str(Path(sys.executable).resolve(strict=True))==tools['python3']['path'],'same observed Python executable')
    for name,argv,token in (('rustc',['-vV'],'release: 1.96.0'),('cargo',['--version'],'cargo 1.96.0'),
                           ('just',['--version'],'just 1.58.0'),('cargo-nextest',['--version'],'cargo-nextest 0.9.143')):
        out,_=Q.control([tools[name]['selected_path'],*argv],e,'version_'+name.replace('-','_'),env=env)
        C.need(token in out.decode(),'fixed actual version');versions[name]=out.decode()
    rust={}
    for name in ('cargo','rustc','rustfmt','clippy-driver'):
        out,_=Q.control([tools['rustup']['selected_path'],'which','--toolchain','1.96.0',name],e,'actual_'+name.replace('-','_'),env=env)
        p=Path(out.decode().strip()).resolve(strict=True);rust[name]={'path':str(p),**Q.stream_pin(p,192*C.MiB)}
    real=work/'resources/tools/bazel-real';bazel={'path':str(real),**Q.stream_pin(real,192*C.MiB)}
    C.need(bazel['bytes']==65942537 and bazel['sha256']=='7668a95db1250f12c40407251e4e203b4ec8bf39bc495d2f485b2d8c99048694','fixed actual Bazel')
    roots=sorted({str(Path(sysconfig.get_path(k)).resolve()) for k in ('stdlib','platstdlib')})
    frozen={'schema':'hepta.clock4.actual-environment.r0','actions':a,'environment':env,'tools':tools,
            'actual_rust_toolchain_executables':rust,'versions':versions,'Bazel_real':bazel,'stdlib_roots':roots,
            'stdlib':[],'python_version':sys.version,'fixed_python':selected_python,
            'uname':dict(zip(('system','node','release','version','machine'),os.uname())),
            'machine':os.uname().machine,'byteorder':sys.byteorder,'affinity':sorted(os.sched_getaffinity(0)),
            'kernel_readiness':kernel_observation(),'Rust_compiler_library_closure_claimed':False,
            'HIA_B3_functions':0,'Rust_candidate_builds':0,'clock_test_calls':0}
    C.save(e/'ENVIRONMENT_PARTIAL.private.json',frozen,4*C.MiB)
    frozen['stdlib']=stdlib_inventory(roots,e,'initial_freeze')
    C.need(os.uname().sysname=='Linux' and os.uname().machine=='x86_64' and sys.byteorder=='little' and len(frozen['affinity'])>=2,'actual Linux target')
    C.save(e/'LOG_BOUNDS_AFTER_ENVIRONMENT.json',K.log_bounds(e))
    C.save(e/'FROZEN_ENVIRONMENT.private.json',frozen,4*C.MiB)
    C.save(e/'ENVIRONMENT_RESULT.json',{'status':'prepared','environment':C.pin(C.read(e/'FROZEN_ENVIRONMENT.private.json',4*C.MiB)),
           'Rust_candidate_builds':0,'clock_test_calls':0,'HIA_B3_builds':0})

def audit_environment(frozen):
    selected_python=fixed_python_identity()
    C.need(selected_python==frozen["fixed_python"],"same exact selected interpreter and Python library")
    Q.verify_tools(frozen["tools"])
    actual=stdlib_inventory(frozen["stdlib_roots"],Path(os.environ["CLOCK_EVIDENCE"]),"frozen_audit")
    if actual!=frozen["stdlib"]:
        current={r["path"]:{k:r[k] for k in ("bytes","sha256")} for r in actual}
        wanted={r["path"]:{k:r[k] for k in ("bytes","sha256")} for r in frozen["stdlib"]}
        path=next(p for p in sorted(set(current)|set(wanted)) if current.get(p)!=wanted.get(p))
        try:st=Path(path).lstat();observation=stdlib_lstat_record(st);stat_error=None
        except OSError as error:
            observation=None;stat_error={"type":type(error).__name__,"message":str(error),"errno":error.errno}
        stdlib_failure(Path(os.environ["CLOCK_EVIDENCE"]),"frozen_audit",frozen["stdlib_roots"],
            current,sum(r["bytes"] for r in actual),{
                "error_code":"FROZEN_STDLIB_NAMESPACE_OR_PIN_MISMATCH","path":path,
                "original_message":"complete frozen stdlib namespace and bytes unchanged",
                "lstat_before":observation,"lstat_exception":stat_error,
                "expected_pin":wanted.get(path),"actual_pin":current.get(path)})
    C.need(actual==frozen["stdlib"],"complete frozen stdlib namespace and bytes unchanged")
    for r in [frozen['Bazel_real'],*frozen['actual_rust_toolchain_executables'].values()]:
        C.need(Q.stream_pin(r['path'],192*C.MiB)=={k:r[k] for k in ('bytes','sha256')},'actual tool unchanged')
    now=kernel_observation();before=frozen['kernel_readiness']
    for k in ('boot_id_hex','time_namespace_link','namespace_dev','namespace_ino','offsets_original_hex','offsets'):
        C.need(now[k]==before[k],'retained kernel domain '+k)
    return {'tools':len(frozen['tools']),'stdlib_files':len(actual),'stdlib_bytes':sum(r['bytes'] for r in actual),
            'actual_rust_tools':4,'HIA_B3_builds':0,'kernel_domain_unchanged':True,'fixed_python':selected_python}
