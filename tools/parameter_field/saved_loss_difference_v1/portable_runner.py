"""Portable and guarded entry for new requests; frozen old execution is kept."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib
import json
import os
from pathlib import Path
from . import runner

PREFIX='tools.parameter_field.hierarchical_probability_v1'

def file_record(path):
    payload=Path(path).read_bytes()
    return {'bytes':len(payload),'sha256':hashlib.sha256(payload).hexdigest()}

def imported_core():
    package=importlib.import_module(PREFIX)
    paths={}
    for filename in runner.CORE_FILES:
        module=package if filename=='__init__.py' else importlib.import_module(PREFIX+'.'+filename[:-3])
        origin=getattr(module,'__file__',None)
        if not origin: raise RuntimeError('imported source missing: '+filename)
        paths[filename]=Path(origin).resolve()
    core=paths['arithmetic.py'].parent
    for filename,path in paths.items():
        if path!=(core/filename).resolve() or path.suffix!='.py':
            raise RuntimeError('core import origin mismatch: '+filename)
    return core,paths

def configure(scale_dir=None):
    core,paths=imported_core()
    runner.CORE=core
    runner.SCALE=Path(scale_dir).resolve() if scale_dir is not None else core/'scale'
    if 'portable_runner.py' not in runner.PACKAGE_FILES:
        runner.PACKAGE_FILES=runner.PACKAGE_FILES+('portable_runner.py',)
    return {'core':str(core),'scale':str(runner.SCALE),
            'actual_imports':{name:{'path':str(path),**file_record(path)} for name,path in paths.items()},
            'frozen_package_files':list(runner.PACKAGE_FILES)}

def verify_historical_bundle(scale):
    scale=Path(scale).resolve()
    manifest_path=scale/'frozen_manifest.json'
    result_path=scale/'run_0001/result.json'
    manifest=json.loads(manifest_path.read_text())
    result=json.loads(result_path.read_text())
    saved=result.get('frozen_manifest',{})
    if file_record(manifest_path)!={key:saved.get(key) for key in ('bytes','sha256')}:
        raise RuntimeError('historical manifest/result binding mismatch')
    checked={}
    for item in manifest.get('files',[]):
        relative=item['path']; path=(scale/relative).resolve()
        if not path.is_relative_to(scale) or relative in checked:
            raise RuntimeError('historical path or duplicate entry')
        expected={key:item[key] for key in ('bytes','sha256')}
        if file_record(path)!=expected: raise RuntimeError('historical file hash mismatch: '+relative)
        checked[relative]=expected
    if not {'tree_input.json','model_input.json','samples_input.json'}<=set(checked):
        raise RuntimeError('historical manifest missing required input')
    if result.get('frozen_files')!=manifest['files']:
        raise RuntimeError('historical frozen file list mismatch')
    entries=[item for item in result.get('artifacts',[]) if item.get('path')=='candidate.json']
    if len(entries)!=1: raise RuntimeError('historical candidate artifact entry')
    expected={key:entries[0][key] for key in ('bytes','sha256')}
    if file_record(scale/'run_0001/candidate.json')!=expected:
        raise RuntimeError('historical candidate/result hash mismatch')
    return {'status':'verified','files':checked,'candidate':expected,
            'manifest':file_record(manifest_path),'result':file_record(result_path)}

def verify_imported_core(request):
    request=Path(request)
    protocol=json.loads((request/'protocol.json').read_text())
    _,paths=imported_core()
    for name,path in paths.items():
        expected=protocol.get('sources',{}).get('core/'+name)
        if expected is None: raise RuntimeError('missing frozen core source: '+name)
        wanted={key:expected[key] for key in ('bytes','sha256')}
        if file_record(path)!=wanted: raise RuntimeError('imported core hash mismatch: '+name)
        snapshot=request/'execution_source'/'core'/name
        if not snapshot.is_file() or file_record(snapshot)!=wanted:
            raise RuntimeError('frozen core snapshot mismatch: '+name)
    wrapper=Path(__file__).resolve()
    expected=protocol.get('sources',{}).get('package/portable_runner.py')
    if expected is None: raise RuntimeError('request was not frozen with portable_runner.py')
    wanted={key:expected[key] for key in ('bytes','sha256')}
    if file_record(wrapper)!=wanted: raise RuntimeError('portable wrapper source changed')
    snapshot=request/'execution_source'/'package'/'portable_runner.py'
    if not snapshot.is_file() or file_record(snapshot)!=wanted:
        raise RuntimeError('portable wrapper snapshot mismatch')
    return protocol

def prepare_guarded(request,kind,production=None):
    before=verify_historical_bundle(runner.SCALE)
    runner.prepare(request,kind,'core_quantize',production)
    after=verify_historical_bundle(runner.SCALE)
    if before!=after: raise RuntimeError('historical inputs changed during preparation')
    protocol=verify_imported_core(request)
    for filename in ('tree_input.json','model_input.json','samples_input.json'):
        if filename in protocol['inputs'] and protocol['inputs'][filename]!=after['files'][filename]:
            raise RuntimeError('copied input differs from historical manifest: '+filename)
    if protocol['inputs']['original_candidate.json']!=after['candidate']:
        raise RuntimeError('copied candidate differs from historical artifact')
    audit_path=request/'portable_historical_check.json'
    runner.write(audit_path,after)
    runner.write(request/'portable_ready.json',{'protocol_sha256':runner.digest(request/'protocol.json'),
                 'historical_check':file_record(audit_path),'wrapper_sha256':file_record(Path(__file__))['sha256']})

def exclusive_start(request):
    path=Path(request)/'portable_started.json'
    descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,'w') as stream:
        json.dump({'pid':os.getpid(),'started_utc':datetime.now(timezone.utc).isoformat()},stream)
        stream.write('\n')
    return path

def completion_exit_code(result):
    success={'production_saved_not_yet_verified','certified_saved_loss_decrease'}
    return 0 if result.get('status') in success else 1

def execute_guarded(request):
    request=Path(request)
    protocol=verify_imported_core(request)
    runner.check_frozen(request,protocol)
    ready=json.loads((request/'portable_ready.json').read_text())
    if ready.get('protocol_sha256')!=runner.digest(request/'protocol.json'):
        raise RuntimeError('portable ready/protocol binding mismatch')
    if ready.get('historical_check')!=file_record(request/'portable_historical_check.json'):
        raise RuntimeError('portable historical check changed')
    if ready.get('wrapper_sha256')!=file_record(Path(__file__))['sha256']:
        raise RuntimeError('portable ready/source binding mismatch')
    residues=('result.json','checkpoint.json','parent.json','parent.f64',
              'candidate.json','candidate.f64','loss_certificate.json')
    if any((request/name).exists() for name in residues):
        raise RuntimeError('request has existing execution artifacts; use a new request identity')
    exclusive_start(request)
    runner.execute(request)
    result=json.loads((request/'result.json').read_text())
    return completion_exit_code(result)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('inspect','prepare-production','prepare-verification','execute'))
    parser.add_argument('--request',type=Path)
    parser.add_argument('--production',type=Path)
    parser.add_argument('--scale-dir',type=Path,help='Frozen scale directory; default is actual imported CORE/scale')
    args=parser.parse_args()
    if args.action!='inspect' and args.request is None:
        parser.error('--request is required for this action')
    try:
        configuration=configure(args.scale_dir)
        if args.action=='inspect': print(json.dumps(configuration,indent=2))
        elif args.action=='prepare-production': prepare_guarded(args.request,'production')
        elif args.action=='prepare-verification': prepare_guarded(args.request,'verification',args.production)
        else: return execute_guarded(args.request)
        return 0
    except Exception as error:
        import sys
        print(json.dumps({'status':'portable_request_refused','error_type':type(error).__name__,
                          'error':str(error)}),file=sys.stderr)
        return 1

if __name__=='__main__': raise SystemExit(main())
