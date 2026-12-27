"""Complete normal/source/two-archive admission. No candidate replay."""
from pathlib import Path
from actor72_io import read,record,identity
from n7_runtime_io import manifest
from mm4_archive import verify_archive
from pp_io import external,parse,normal,require_archive
from n7_contract import STAGES,stage_root,CONTROL_ARCHIVE,PYTHON


def argument(args,name):
    if args.count(name)!=1:raise ValueError('Unique original command flag '+name)
    i=args.index(name)
    if i+1>=len(args):raise ValueError('Missing command argument')
    return args[i+1]


def json_pin(row,cap=16<<20):return parse(external(row,cap))


def require_success_archive(value):
    require_archive(value)
    if (type(value.get('verification')) is not dict
            or value['verification'].get('full_member_sha_and_eof_crc_checked') is not True
            or value['verification'].get('archive_record')!=value['archive_record']):
        raise ValueError('Actual full inherited archive verification, not marker-only preservation')
    return value


def child_products(root,*,stage,source_sha,executor_sha,source_files,executor_files):
    root=Path(root);science=root/'science';control=root/'control';spec=STAGES[stage]
    receipt=parse(read(control/'science.RECEIPT.json',16<<20))
    archive=require_success_archive(receipt['archive'])
    if (receipt['schema']!='ndu.modal4.n7.science-receipt.v2' or receipt['stage']!=stage
            or receipt['passed'] is not True or receipt['error'] is not None
            or receipt['finalization_errors'] or receipt['source_manifest_sha256']!=source_sha
            or receipt['executor_manifest_sha256']!=executor_sha):
        raise ValueError('Successful child including finalization and whole archive')
    checked=verify_archive(science,root/'science.original.zip',archive['archive_record'],spec['science_archive_bytes'])
    child=parse(read(control/'CHILD_PROCESS.original.json',65536))
    if (child['exit_code']!=0 or child['timed_out'] or child['stream_limit_exceeded']
            or child['supervision_errors'] or child['full_streams'] is not True
            or child['seen']!=child['stored']):
        raise ValueError('Actual successful bounded child, complete both streams')
    for name in ('stdout','stderr'):
        if record(control/(name+'.original'),2<<20)['bytes']!=child['stored'][name]:
            raise ValueError('All returned child stream bytes retained')
    process=parse(read(science/'PROCESS.json',1<<20))
    source_after=parse(read(science/'SOURCE_AFTER.json',1<<20))
    if (process['passed'] is not True or process['error'] is not None or process['finalization_errors']
            or process['stage']!=stage
            or source_after!={'source_manifest_sha256':source_sha,'files':source_files,'unchanged':True}
            or manifest(control/'source','SOURCE_MANIFEST.json',source_sha)!=source_files):
        raise ValueError('Whole actual child source before/after and final process')
    result=parse(read(science/'RESULT.json',16<<20))
    if (result['schema']!='ndu.modal4.n7.actual-result.v2' or result['stage']!=stage
            or result['source_manifest_sha256']!=source_sha
            or result['executor_manifest_sha256']!=executor_sha or result['passed'] is not True):
        raise ValueError('Complete actual stage result')
    publication=parse(read(control/'PUBLICATION.original.json',1<<20))
    inputs=parse(read(control/'INPUT_BINDING.original.json',16<<20))
    if (publication['source_manifest_sha256']!=source_sha or publication['executor_manifest_sha256']!=executor_sha
            or inputs['source_manifest_sha256']!=source_sha or inputs['executor_manifest_sha256']!=executor_sha
            or publication['stage']!=stage or inputs['stage']!=stage
            or result['model_freeze_identity']!=inputs['model_freeze_identity']):
        raise ValueError('Actual source/authorization/input lineage')
    return result,{'science_archive':checked,'process':process,'source_after':source_after,
        'receipt':receipt,'child':child,'publication':publication,'inputs':inputs,
        'executor_files':executor_files}


def admit_actual(binding,*,stage,source_sha,executor_sha,source_files,executor_files):
    required={'root','job_id','normal_originals','result','science_receipt','outer_receipt',
              'science_archive','control_archive'}
    if type(binding) is not dict or set(binding)!=required:raise ValueError('Complete actual N7 normal binding')
    root=stage_root(stage)
    if binding['root']!=str(root):raise ValueError('Exact original stage output, no alternate run')
    normal_proof=normal(binding['normal_originals'],expected_job=binding['job_id'],expected_key=STAGES[stage]['normal_key'])
    request=normal_proof['request'];args=request['args']
    if (request['host']!='rog' or request['executable']!=PYTHON
            or argument(args,'--stage')!=stage or argument(args,'--output')!=str(root)
            or argument(args,'--source-manifest')!=source_sha or argument(args,'--executor-manifest')!=executor_sha):
        raise ValueError('Exact original normal source/profile/arguments')
    paths={'result':root/'science/RESULT.json','science_receipt':root/'control/science.RECEIPT.json',
        'outer_receipt':root/'OUTER_RECEIPT.json','science_archive':root/'science.original.zip',
        'control_archive':root/'control.original.zip'}
    for name,p in paths.items():
        if binding[name]['path']!=str(p):raise ValueError('Exact original product path '+name)
        cap=STAGES[stage]['science_archive_bytes'] if name=='science_archive' else CONTROL_ARCHIVE if name=='control_archive' else 16<<20
        if record(p,cap)!={k:binding[name][k] for k in ('bytes','sha256')}:
            raise ValueError('Complete original artifact identity '+name)
    result,proof=child_products(root,stage=stage,source_sha=source_sha,executor_sha=executor_sha,
        source_files=source_files,executor_files=executor_files)
    outer=json_pin(binding['outer_receipt']);archive=require_success_archive(outer['archive'])
    if (outer['schema']!='ndu.modal4.n7.outer-receipt.v2' or outer['passed'] is not True
            or outer['stage']!=stage or outer['error'] is not None or outer['finalization_errors']
            or archive['archive_record']!={k:binding['control_archive'][k] for k in ('bytes','sha256')}
            or proof['receipt']['archive']['archive_record']!={k:binding['science_archive'][k] for k in ('bytes','sha256')}):
        raise ValueError('Both original successful archive receipts')
    control_proof=verify_archive(root/'control',root/'control.original.zip',archive['archive_record'],CONTROL_ARCHIVE)
    for label,expected in (('SOURCE',source_files),('EXECUTOR',executor_files)):
        item=parse(read(root/'control'/(label+'_AFTER.json'),1<<20))
        expected_sha=source_sha if label=='SOURCE' else executor_sha
        if item!={'manifest_sha256':expected_sha,'files':expected,'unchanged':True}:
            raise ValueError('Outer complete source/executor after')
    if manifest(root/'control/execution','EXECUTOR_MANIFEST.json',executor_sha)!=executor_files:
        raise ValueError('Whole actual execution source')
    if (argument(args,'--publication-sha256')!=identity(read(root/'control/PUBLICATION.original.json',1<<20))['sha256']
            or argument(args,'--input-binding-sha256')!=identity(read(root/'control/INPUT_BINDING.original.json',16<<20))['sha256']
            or argument(args,'--published-commit')!=proof['publication']['commit']):
        raise ValueError('Original normal bound the actual immutable control bytes')
    return result,dict(proof,normal=normal_proof,control_archive=control_proof,
        binding=binding,whole_normal_and_both_archives_verified=True)
