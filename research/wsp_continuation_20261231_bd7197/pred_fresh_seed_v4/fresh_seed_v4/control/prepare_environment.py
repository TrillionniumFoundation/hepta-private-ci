"""One metadata-only preparation; no NumPy/actor import or data generation."""
import sys
STARTUP_SYS_PATH=tuple(sys.path)
sys.dont_write_bytecode=True
import time
STARTED=time.monotonic()
import argparse,ast,importlib.metadata,os,platform,resource,signal,sysconfig,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import PACKAGE,MIB,need,wire,sha,loads,identity,create,package_check,fsync_dir,interpreter_identity

def main():
    resource.setrlimit(resource.RLIMIT_CPU,(30,31));resource.setrlimit(resource.RLIMIT_AS,(MIB*1024,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*MIB,)*2)
    deadline=STARTED+45
    def alarm(*_):raise TimeoutError('METADATA_ABSOLUTE_45_SECONDS')
    signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,max(.001,deadline-time.monotonic()))
    parser=argparse.ArgumentParser();parser.add_argument('--freeze-sha256',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();out=Path(args.output)
    need(out.is_absolute() and out.resolve()==out and not out.exists() and not out.is_relative_to(PACKAGE),'CREATE_ONLY_METADATA_OUTSIDE_PACKAGE')
    out.mkdir(mode=0o700,parents=False)
    try:
        freeze=package_check(args.freeze_sha256)
        protocol=loads((PACKAGE/'PROTOCOL.v3.json').read_bytes())
        need(sys.implementation.name=='cpython' and sys.version_info[:3]==(3,12,3),'FIXED_RESEARCH_PYTHON_3_12_3')
        need(sys.platform=='linux' and platform.machine()=='x86_64' and sys.byteorder=='little','LINUX_X64_LE')
        for key in ('LD_PRELOAD','LD_LIBRARY_PATH','PYTHONPATH','PYTHONHOME'):
            need(not os.environ.get(key),'UNBOUND_LOADER_ENVIRONMENT:'+key)
        for k,v in protocol['thread_environment'].items():need(os.environ.get(k)==v,'EXACT_THREAD_ENVIRONMENT:'+k)
        parsed=[]
        for d in freeze['files']:
            if d['path'].endswith('.py'):
                ast.parse((PACKAGE/d['path']).read_bytes(),filename=d['path']);parsed.append(d['path'])
        interpreter=interpreter_identity(STARTUP_SYS_PATH)
        requirements=loads((PACKAGE/'ENVIRONMENT_REQUIREMENTS.json').read_bytes())
        need(interpreter['invocation_executable']==requirements['nominal_invocation_executable'],'FIXED_NOMINAL_VENV_INVOCATION')
        dist=importlib.metadata.distribution('numpy');need(dist.version=='2.3.5','FIXED_NUMPY_2_3_5_METADATA')
        need(interpreter['numpy_import_spec_without_import']['origin']==str(Path(dist.locate_file('numpy/__init__.py')).resolve()),'NUMPY_DISTRIBUTION_EQUALS_STARTUP_IMPORT_TARGET')
        need('numpy' not in sys.modules and 'torch' not in sys.modules,'NO_NUMERIC_TARGET_IMPORT')
        paths=set();roles={}
        def add(p,role):
            p=Path(p).resolve()
            need(p.is_file(),'RUNTIME_MEMBER_EXISTS:'+str(p))
            paths.add(p);roles.setdefault(str(p),set()).add(role)
            need(len(paths)<=8192,'RUNTIME_FILE_COUNT_BOUND')
        add(sys.executable,'interpreter-resolved-target')
        add(interpreter['pyvenv_cfg']['path'],'bound-venv-configuration')
        add(interpreter['base_executable']['resolved_path'],'base-interpreter-target')
        for activation in interpreter['startup_activation_files']:add(activation['path'],'startup-site-activation-file')
        stdlib=Path(sysconfig.get_paths()['stdlib']).resolve()
        omitted={'site-packages','dist-packages','test','tests','tkinter','idlelib','turtledemo','ensurepip','venv'}
        for root,dirs,files in os.walk(stdlib,followlinks=False):
            dirs[:]=sorted(d for d in dirs if d not in omitted and not (Path(root)/d).is_symlink())
            for name in sorted(files):
                p=Path(root)/name
                if p.suffix in ('.py','.pyc','.so'):add(p,'bounded-stdlib-code')
        prefix=Path(sys.prefix).resolve()
        need(dist.files is not None,'NUMPY_RECORD_EXISTS')
        for entry in dist.files:
            p=Path(dist.locate_file(entry)).resolve()
            need(p.is_relative_to(prefix),'NUMPY_RECORD_WITHIN_FIXED_ENVIRONMENT')
            add(p,'installed-numpy-record-member')
        numpy_root=Path(dist.locate_file('numpy')).resolve()
        for p in sorted(numpy_root.rglob('*.pyc')):add(p,'numpy-existing-bytecode')
        for name,m in list(sys.modules.items()):
            p=getattr(m,'__file__',None)
            if p and Path(p).is_file() and not Path(p).resolve().is_relative_to(PACKAGE):add(p,'metadata-loaded-module')
        for p in sys.path:
            if p and Path(p).is_file():add(p,'import-path-file')
        for line in Path('/proc/self/maps').read_text().splitlines():
            parts=line.split(maxsplit=5)
            if len(parts)==6 and parts[5].startswith('/') and not parts[5].endswith(' (deleted)'):
                p=Path(parts[5]);
                if p.is_file():add(p,'metadata-mapped-runtime')
        entries=[];total=0
        for p in sorted(paths):
            need(time.monotonic()<deadline,'METADATA_DEADLINE')
            d={'path':str(p),**identity(p,128*MIB)};total+=d['bytes'];need(total<=512*MIB,'RUNTIME_BYTE_BOUND');entries.append(d)
        need(interpreter_identity(STARTUP_SYS_PATH)==interpreter,'METADATA_INTERPRETER_ROUTE_POSTCHECK')
        snapshot={'interpreter':interpreter,
          'implementation':sys.implementation.name,'numpy_version_metadata_only':dist.version,'numpy_imported':False,
          'byteorder':sys.byteorder,'machine':platform.machine(),'platform':platform.platform(),'sys_path':sys.path,
          'runtime_files':entries,'runtime_roles':{p:sorted(v) for p,v in roles.items()},
          'scope':'Exact nominal venv invocation and resolved/base interpreter, prefix/base-prefix, pyvenv.cfg, isolated startup path, startup .pth/customize identities, NumPy import location without import, bounded stdlib including existing pyc, NumPy RECORD and existing package pyc, loaded metadata modules and libraries. No whole-OS, future dynamic-library or universal syscall closure claim.'}
        package_check(args.freeze_sha256)
        need(time.monotonic()<deadline,'METADATA_FINAL_DEADLINE')
        result={'schema':'hepta.pred-fresh-environment.v4','status':'METADATA_PREPARED','source_freeze_sha256':args.freeze_sha256,
          'package_root':str(PACKAGE),'source_protocol':identity(PACKAGE/'PROTOCOL.v3.json'),'snapshot':snapshot,
          'runtime_files':len(entries),'runtime_bytes':total,'python_sources_AST_parsed':parsed,'target_imports':0,
          'samples_generated':0,'scientific_Random_constructors':0,'model_calls':0,'score_calls':0,'native_calls':0,
          'scientific_execution_admitted':False,'unused_setup_RNG_absence_not_claimed':True,'source_postcheck':True,
          'wall_before_result_fsync_seconds':time.monotonic()-STARTED,'cpu_seconds':time.process_time()}
        d=create(out/'ENVIRONMENT.json',wire(result));fsync_dir(out)
        need(time.monotonic()<deadline,'METADATA_AFTER_FSYNC_DEADLINE')
        signal.setitimer(signal.ITIMER_REAL,0);print(wire({'completed':True,'environment':d,'scientific_execution_admitted':False}).decode(),end='',flush=True)
        return 0
    except BaseException as exc:
        signal.setitimer(signal.ITIMER_REAL,0)
        if not (out/'FAILURE.json').exists():create(out/'FAILURE.json',wire({'error':repr(exc),'traceback':traceback.format_exc(),'metadata_success':False,'target_imports':0,'samples_generated':0,'wall_seconds':time.monotonic()-STARTED}))
        raise

if __name__=='__main__':raise SystemExit(main())
