"""Bounded metadata helpers; no candidate, sampling or scoring imports."""
import hashlib,json,os,stat,time
from pathlib import Path

MIB=1024**2
PACKAGE=Path(__file__).resolve().parents[1]

def need(ok,message):
    if not ok:raise ValueError(message)

def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,'DUPLICATE_JSON_KEY');out[k]=v
    return out

def loads(raw):
    def bad(s):raise ValueError('NONFINITE_JSON_CONSTANT:'+s)
    return json.loads(raw,object_pairs_hook=unique,parse_constant=bad)

def wire(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()

def exact_path(raw):
    need(type(raw) is str and '\x00' not in raw,'PATH_STRING')
    p=Path(raw);need(p.is_absolute() and p.resolve()==p,'ABSOLUTE_NO_SYMLINK_PATH')
    return p

def identity(p,limit=128*MIB):
    p=Path(p);st=p.lstat();need(stat.S_ISREG(st.st_mode) and st.st_size<=limit,'BOUNDED_REGULAR_FILE')
    h=hashlib.sha256();n=0
    with p.open('rb') as f:
        need((os.fstat(f.fileno()).st_dev,os.fstat(f.fileno()).st_ino)==(st.st_dev,st.st_ino),'OPENED_SAME_INODE')
        for block in iter(lambda:f.read(MIB),b''):
            n+=len(block);need(n<=limit,'READ_BYTE_BOUND');h.update(block)
        after=os.fstat(f.fileno())
    need((after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)==(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns) and n==st.st_size,'FILE_CHANGED_DURING_READ')
    return {'bytes':n,'sha256':h.hexdigest()}

def read_desc(d,limit=8*MIB):
    need(type(d) is dict and set(d)=={'path','bytes','sha256'},'EXACT_DESCRIPTOR')
    p=exact_path(d['path']);need(identity(p,limit)=={k:d[k] for k in ('bytes','sha256')},'DESCRIPTOR_MISMATCH')
    raw=p.read_bytes();need(len(raw)==d['bytes'] and sha(raw)==d['sha256'],'READBACK_IDENTITY')
    return raw

def create(p,raw):
    p=Path(p);need(len(raw)<=8*MIB,'METADATA_FILE_CAP')
    with p.open('xb') as f:
        os.fchmod(f.fileno(),0o600);f.write(raw);f.flush();os.fsync(f.fileno())
    fsync_dir(p.parent)
    return {'path':str(p),**identity(p,8*MIB)}

def fsync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def package_check(expected_sha):
    p=PACKAGE/'SOURCE_FREEZE.v4.json';raw=p.read_bytes()
    need(len(raw)<=65536 and sha(raw)==expected_sha,'SOURCE_FREEZE_IDENTITY')
    f=loads(raw);need(f['schema']=='hepta.pred-fresh-seed-source-freeze.v4','FREEZE_SCHEMA')
    seen=set()
    for x in f['files']:
        rel=x['path'];parts=Path(rel).parts
        need(not Path(rel).is_absolute() and '..' not in parts and rel not in seen,'UNIQUE_SAFE_RELATIVE_FILE')
        seen.add(rel);p=PACKAGE/rel
        need(p.resolve()==p and identity(p)=={k:x[k] for k in ('bytes','sha256')},'FROZEN_SOURCE_OR_INPUT_CHANGED')
    actual=set()
    for p in PACKAGE.rglob('*'):
        need(not p.is_symlink(),'PACKAGE_SYMLINK')
        if p.is_file():actual.add(str(p.relative_to(PACKAGE)))
    need(actual==seen|{'SOURCE_FREEZE.v4.json'},'EXACT_PACKAGE_CLOSURE')
    return f

def runtime_check(entries):
    need(type(entries) is list and 1<=len(entries)<=8192,'BOUNDED_RUNTIME_CLOSURE')
    total=0;seen=set()
    for d in entries:
        p=exact_path(d['path']);need(str(p) not in seen,'UNIQUE_RUNTIME_PATH');seen.add(str(p))
        got=identity(p,128*MIB);need(got=={k:d[k] for k in ('bytes','sha256')},'RUNTIME_FILE_CHANGED')
        total+=got['bytes'];need(total<=512*MIB,'RUNTIME_CLOSURE_BYTE_CAP')
    return {'files':len(entries),'bytes':total,'all_hashes_equal':True}

def tree_sizes(root):
    total=count=0
    for p in Path(root).rglob('*'):
        need(not p.is_symlink(),'OUTPUT_SYMLINK')
        if p.is_file():
            st=p.stat();need(st.st_size<=128*MIB,'OUTPUT_PER_FILE_CAP')
            total+=st.st_size;count+=1
            need(total<=512*MIB and count<=512,'OUTPUT_COMPLETE_WORK_CAP')
    return {'files':count,'bytes':total}

def executable_route(raw):
    # Invocation spelling and resolved binary are separate identities.
    need(type(raw) is str and raw and os.path.isabs(raw) and os.path.normpath(raw)==raw,'NOMINAL_ABSOLUTE_EXECUTABLE')
    current=Path(raw);links=[];seen=set()
    for _ in range(40):
        requested=str(current);current=current.parent.resolve(strict=True)/current.name
        need(str(current) not in seen,'EXECUTABLE_LINK_CYCLE');seen.add(str(current))
        st=current.lstat()
        if stat.S_ISLNK(st.st_mode):
            target=os.readlink(current)
            links.append({'requested_path':requested,'symlink_path':str(current),'target':target})
            current=Path(target) if os.path.isabs(target) else current.parent/target
            current=Path(os.path.normpath(str(current)))
        else:
            need(stat.S_ISREG(st.st_mode),'EXECUTABLE_FINAL_REGULAR')
            final=current.resolve(strict=True)
            return {'invocation_path':raw,'resolved_path':str(final),'symlink_chain':links,'identity':identity(final)}
    raise ValueError('EXECUTABLE_LINK_DEPTH')

def interpreter_identity(startup_sys_path):
    import sys,platform,importlib.machinery
    need(sys.implementation.name=='cpython' and sys.version_info[:3]==(3,12,3),'EXACT_CPYTHON_3_12_3')
    need(sys.platform=='linux' and sys.byteorder=='little' and platform.machine()=='x86_64','LINUX_X86_64_LE')
    for key in ('LD_PRELOAD','LD_LIBRARY_PATH','PYTHONPATH','PYTHONHOME'):
        need(not os.environ.get(key),'UNBOUND_LOADER_ENVIRONMENT:'+key)
    flags={k:getattr(sys.flags,k) for k in ('isolated','ignore_environment','no_user_site','no_site','safe_path','dont_write_bytecode','optimize')}
    need(flags=={'isolated':1,'ignore_environment':1,'no_user_site':1,'no_site':0,'safe_path':True,'dont_write_bytecode':1,'optimize':0},'EXACT_I_B_STARTUP_FLAGS')
    invocation=executable_route(sys.executable)
    prefixes={k:getattr(sys,k) for k in ('prefix','exec_prefix','base_prefix','base_exec_prefix')}
    need(prefixes['prefix']!=prefixes['base_prefix'] and prefixes['exec_prefix']==prefixes['prefix'],'ACTUAL_VENV_REQUIRED')
    nominal_root=Path(invocation['invocation_path']).parent.parent
    need(nominal_root.resolve()==Path(sys.prefix).resolve(),'NOMINAL_EXECUTABLE_IN_BOUND_VENV')
    cfg=(nominal_root/'pyvenv.cfg').resolve(strict=True)
    need(cfg.parent==Path(sys.prefix).resolve(),'PYVENV_CFG_AT_BOUND_PREFIX')
    cfg_id=identity(cfg,1024*1024);cfg_pairs={}
    for line in cfg.read_text(encoding='utf-8').splitlines():
        if '=' in line:
            key,value=line.split('=',1);key=key.strip().lower()
            need(key not in cfg_pairs,'DUPLICATE_PYVENV_KEY');cfg_pairs[key]=value.strip()
    need(cfg_pairs.get('include-system-site-packages','').lower()=='false','NO_SYSTEM_SITE_PACKAGES')
    base=executable_route(getattr(sys,'_base_executable',None))
    paths=list(startup_sys_path)
    need(paths and len(paths)<=64 and all(type(x) is str and x and Path(x).is_absolute() for x in paths),'BOUNDED_ABSOLUTE_STARTUP_IMPORT_PATH')
    path_entries=[];activation=set()
    for raw in paths:
        p=Path(raw)
        path_entries.append({'path':raw,'resolved_path':str(p.resolve()),'kind':'file' if p.is_file() else 'directory' if p.is_dir() else 'missing'})
        if p.is_dir() and p.name in ('site-packages','dist-packages'):
            for q in p.glob('*.pth'):
                need(q.is_file(),'PTH_REGULAR');activation.add(q.resolve())
    # PathFinder locates a package without executing its initializer.
    spec=importlib.machinery.PathFinder.find_spec('numpy',paths)
    need(spec is not None and spec.origin and spec.submodule_search_locations,'NUMPY_IMPORT_LOCATION')
    origin=Path(spec.origin).resolve(strict=True)
    numpy_spec={'origin':str(origin),'origin_identity':identity(origin),
                'search_locations':[str(Path(x).resolve()) for x in spec.submodule_search_locations],
                'loader_type':type(spec.loader).__module__+'.'+type(spec.loader).__qualname__}
    for name in ('sitecustomize','usercustomize'):
        custom=importlib.machinery.PathFinder.find_spec(name,paths)
        if custom is not None and custom.origin and Path(custom.origin).is_file():
            activation.add(Path(custom.origin).resolve())
    return {'python_version':sys.version,'implementation':sys.implementation.name,
            'invocation_executable':invocation['invocation_path'],'resolved_executable':invocation['resolved_path'],
            'executable_identity':invocation['identity'],'executable_symlink_chain':invocation['symlink_chain'],
            'base_executable':base,'prefixes':prefixes,'resolved_prefixes':{k:str(Path(v).resolve()) for k,v in prefixes.items()},
            'pyvenv_cfg':{'path':str(cfg),**cfg_id},'pyvenv_cfg_values':cfg_pairs,'startup_flags':flags,
            'startup_sys_path':paths,'startup_import_path_entries':path_entries,
            'startup_activation_files':[{'path':str(p),**identity(p,8*MIB)} for p in sorted(activation)],
            'numpy_import_spec_without_import':numpy_spec,'byteorder':sys.byteorder,'machine':platform.machine()}

def require_interpreter(snapshot,startup_sys_path):
    observed=interpreter_identity(startup_sys_path)
    need(observed==snapshot['interpreter'],'PINNED_INVOCATION_PREFIX_IMPORT_AND_BINARY_IDENTITY')
    return observed
