"""Bound known ROG runtime and SciPy RECORD; no numerical-module import."""
import sys
STARTUP_SYS_PATH=tuple(sys.path)
import time
START=time.monotonic()
import argparse,ast,importlib.metadata,importlib.machinery,os,resource,signal
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from once_common import need,wire,create,describe,read_json,check_inventory,MIB,KEY
import pred_runtime_helpers as P
ORIGINAL_ENV_SHA="7801ee48e1dab93e9e9315e837210a4cfd36dcc116d48c13328ad7b816852f0c"
PYTHON="/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv/bin/python"

def verify_runtime(admission,startup_paths):
    actual=P.interpreter_identity(startup_paths)
    need(actual==admission['runtime']['interpreter'],'exact nominal/base interpreter and import route')
    need(sys.executable==PYTHON,'original ROG venv spelling')
    checked=P.runtime_check(admission['runtime']['runtime_files'])
    for name in ('numpy','scipy'):
        dist=importlib.metadata.distribution(name)
        need(dist.version==admission['runtime']['distribution_versions'][name],'frozen distribution version')
        spec=importlib.machinery.PathFinder.find_spec(name,list(startup_paths))
        origin=Path(dist.locate_file(name+'/__init__.py')).resolve(strict=True)
        need(spec is not None and Path(spec.origin).resolve(strict=True)==origin
             and str(origin)==admission['runtime']['distribution_origins'][name],'frozen module origin')
    need(admission['runtime']['distribution_versions']['numpy']=='2.3.5','original NumPy gate')
    return dict(interpreter=actual,runtime_file_check=checked,
        scipy_version_metadata=admission['runtime']['distribution_versions']['scipy'],
        numerical_libraries_imported_by_this_check=False)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True)
    parser.add_argument('--source-freeze-sha256',required=True)
    parser.add_argument('--input-freeze-sha256',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    def stop(*unused):raise TimeoutError('metadata wall/CPU deadline')
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,START+45-time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CPU,(30,31))
    resource.setrlimit(resource.RLIMIT_AS,(512*MIB,512*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*MIB,4*MIB))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    root=Path(args.root).resolve(strict=True);out=Path(args.output)
    need(out.is_absolute() and out.resolve()==out and not out.exists() and not out.is_relative_to(root),
         'new metadata namespace outside source')
    out.mkdir(mode=0o700)
    need(sys.executable==PYTHON,'fixed original venv')
    try:
        sf,sd=read_json(root/'SOURCE_FREEZE.json');inf,ind=read_json(root/'INPUT_FREEZE.json')
        need(sf.get('schema')=='hepta.representation48.source-freeze.v1'
             and inf.get('schema')=='hepta.representation48.input-freeze.v1'
             and sf.get('execution_id')==inf.get('execution_id')==KEY,'exact source/input schemas')
        need(sd['sha256']==args.source_freeze_sha256 and ind['sha256']==args.input_freeze_sha256,
             'root-dispatched source and selected inputs')
        check_inventory(root,sf);check_inventory(root,inf)
        original,od=read_json(root/'runtime_reference/ORIGINAL_PRED_ENVIRONMENT.json')
        need(od['sha256']==ORIGINAL_ENV_SHA,'prior PRED environment identity')
        original_files=original['snapshot']['runtime_files'];P.runtime_check(original_files)
        interpreter=P.interpreter_identity(STARTUP_SYS_PATH)
        need(interpreter==original['snapshot']['interpreter'],'same actual PRED interpreter route')
        entries={d['path']:d for d in original_files};versions={};origins={}
        for name in ('numpy','scipy'):
            dist=importlib.metadata.distribution(name)
            need(dist.files is not None,'installed RECORD');versions[name]=dist.version
            origin=Path(dist.locate_file(name+'/__init__.py')).resolve(strict=True);origins[name]=str(origin)
            spec=importlib.machinery.PathFinder.find_spec(name,list(STARTUP_SYS_PATH))
            need(spec is not None and Path(spec.origin).resolve(strict=True)==origin,'RECORD/import route match')
            for item in dist.files:
                path=Path(dist.locate_file(item)).resolve(strict=True)
                need(path.is_relative_to(Path(sys.prefix).resolve()),'RECORD inside original venv')
                entries[str(path)]=dict(path=str(path),**describe(path,128*MIB))
            for path in origin.parent.rglob('*.pyc'):
                path=path.resolve(strict=True)
                entries[str(path)]=dict(path=str(path),**describe(path,128*MIB))
        need(versions['numpy']=='2.3.5','unchanged required NumPy')
        for name,module in list(sys.modules.items()):
            path=getattr(module,'__file__',None)
            if path and Path(path).is_file():
                path=Path(path).resolve(strict=True)
                if not path.is_relative_to(root):entries[str(path)]=dict(path=str(path),**describe(path,128*MIB))
        files=[entries[p] for p in sorted(entries)];checked=P.runtime_check(files);parsed=[]
        for d in sf['files']:
            if d['path'].endswith('.py'):
                ast.parse((root/d['path']).read_bytes(),filename=d['path']);parsed.append(d['path'])
        need(not any(x in sys.modules for x in ('numpy','scipy','torch')),'no numerical target import')
        need(P.interpreter_identity(STARTUP_SYS_PATH)==interpreter,'interpreter postcheck')
        check_inventory(root,sf);check_inventory(root,inf)
        observation=dict(schema='hepta.representation48.runtime-observation.v1',execution_id=KEY,
            qualified=False,source_freeze_sha256=sd['sha256'],input_freeze_sha256=ind['sha256'],
            runtime=dict(interpreter=interpreter,runtime_files=files,distribution_versions=versions,
                distribution_origins=origins,scope='prior exact runtime plus known NumPy/SciPy RECORD and existing pyc; no host-wide rescan or complete OS/late-library claim'),
            original_runtime_observation=od,original_runtime_recheck_files=len(original_files),
            runtime_file_check=checked,python_sources_parsed=parsed,task_model_calls=0,
            task_arrays_loaded=0,task_labels_decoded=0,task_scientific_calls=0,numerical_module_imports=0,
            scientific_execution_admitted=False,wall_before_publication=time.monotonic()-START)
        need(time.monotonic()<START+45,'metadata includes binding reads')
        result=create(out/'ENVIRONMENT.json',wire(observation))
        need(time.monotonic()<START+45,'metadata publication deadline')
        print(wire(dict(status='metadata_completed',environment=result,scientific_execution_admitted=False)).decode(),flush=True)
        return 0
    except BaseException as exc:
        create(out/'FAILURE.json',wire(dict(status='metadata_failed',error=repr(exc),
            task_scientific_calls=0,scientific_execution_admitted=False,automatic_retry=False)))
        raise

if __name__=='__main__':raise SystemExit(main())
