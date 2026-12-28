"""Pinned existing private development files; no foundation encoder or target gate."""
from pathlib import Path
import json, sys
import am_contract as C
import am_io as io


def configure(root):
    root=Path(root)/'dependencies/joint'
    names=('source','dependencies/h2','dependencies/paired/source',
        'dependencies/paired/dependencies/lower/source','dependencies/paired/dependencies/shared',
        'dependencies/paired/dependencies/direct','dependencies/paired/dependencies/base/runner',
        'dependencies/paired/dependencies/base/research','dependencies/paired/dependencies/base/core',
        'dependencies/paired/dependencies/base/vendor')
    for name in reversed(names): sys.path.insert(0,str(root/name))
    sys.path.insert(0,str(root.parent.parent/'source'))
    sys.dont_write_bytecode=True


def admit(root, source_sha, binding_path, binding_sha):
    root=Path(root).resolve(strict=True)
    if str(root)!=C.SOURCE_ROOT:raise ValueError('Independent fixed active-mask source namespace')
    source=io.source_inventory(root,source_sha,C.SOURCE_CAP)
    joint=io.source_inventory(root/'dependencies/joint',C.JOINT_SOURCE,C.SOURCE_CAP)
    paired=io.source_inventory(root/'dependencies/joint/dependencies/paired',C.PAIRED_SOURCE,C.SOURCE_CAP)
    raw=io.read_file(binding_path,C.META_CAP)
    if io.sha(raw)!=io.digest(binding_sha): raise ValueError('Complete root binding SHA')
    b=io.read_json(binding_path,C.META_CAP)
    required={'schema','profile','source_manifest_sha256','normal_key','output_root','resource_limits',
              'publication','stage','no_retry','automatic_adoption'}
    if (set(b)!=required or b['schema']!='ndu.active-mask.root-binding.v1' or b['profile']!=C.PROFILE
        or b['source_manifest_sha256']!=source_sha or b['normal_key']!=C.KEY
        or b['resource_limits']!=json.loads(io.json_bytes(C.resource_contract()))
        or b['stage']!='fixed76-active-mask-qualification-on-exposed-development'
        or b['no_retry'] is not True or b['automatic_adoption'] is not False
        or b['output_root']!=C.OUTPUT_ROOT): raise ValueError('Actual separate root-approved profile')
    p=b['publication']
    if (type(p) is not dict or set(p)!={'commit','source_manifest_sha256','root_review'}
        or type(p['commit']) is not str or len(p['commit'])!=40
        or any(c not in '0123456789abcdef' for c in p['commit']) or p['source_manifest_sha256']!=source_sha):
        raise ValueError('Actual source publication, not a template')
    pin=p['root_review']
    if type(pin) is not dict or set(pin)!={'path','bytes','sha256'} or not Path(pin['path']).is_absolute():
        raise ValueError('Complete original root review')
    review_raw=io.read_file(pin['path'],C.META_CAP,pin); review=json.loads(review_raw)
    if (review.get('schema')!='ndu.active-mask.root-review.v1'
        or review.get('source_manifest_sha256')!=source_sha or review.get('publication_commit')!=p['commit']
        or review.get('source_review_passed') is not True
        or review.get('single_fixed_qualification_authorized') is not True
        or review.get('exact_ROG_environment_and_private_inputs_admitted') is not True):
        raise ValueError('Root-only one-run scientific admission')
    pf=review.get('preflight')
    if (type(pf) is not dict or set(pf)!={'path','bytes','sha256'} or not Path(pf['path']).is_absolute()):
        raise ValueError('Actual current-host readonly preflight original')
    pfr=io.read_json(pf['path'],C.META_CAP,pf)
    declared_inputs=io.read_json(root/'metadata/INPUT_FILES.json',C.META_CAP)['files']
    if (pfr.get('schema')!='ndu.active-mask.readonly-preflight.v1' or pfr.get('passed') is not True
        or pfr.get('source_manifest_sha256')!=source_sha or pfr.get('error') is not None
        or len(pfr.get('files',()))!=len(declared_inputs) or len(declared_inputs)!=23
        or pfr['selected_NPY_member_bytes']>C.SELECTED_NPY_CAP
        or pfr['new_target_payload_reads']!=0 or pfr['model_codec_native_calls']!=0):
        raise ValueError('Same complete actual preflight and selected-NPY resource bound')
    for index,(actual,declared) in enumerate(zip(pfr['files'],declared_inputs)):
        if (actual.get('index')!=index or actual.get('role')!=declared['role']
            or actual.get('file')!=declared['file'] or actual.get('passed') is not True
            or actual.get('actual')!={k:declared['file'][k] for k in ('bytes','sha256')}):
            raise ValueError('Every complete current-host preflight input matches the source-bound original')
    configure(root)
    import hl_admission
    historical=hl_admission.prerequisites(root/'dependencies/joint/dependencies/paired')
    return {'run_identity':io.sha(raw),'root_binding':b,'binding_pin':io.pin(raw),'source':source,
        'joint_source':joint,'paired_source':paired,'root_review':{'value':review,'pin':io.pin(review_raw)},
        'preflight_original':{'pin':pf,'value':pfr},
        'historical_prerequisites':historical,'new_target_or_foundation_encoder_access':False}


def environment(root):
    import hl_admission
    result=hl_admission.environment(Path(root)/'dependencies/joint/dependencies/paired')
    return {'original':result,'lock':result['lock'],'backend_substitution':False,
        'native_worker_not_loaded_or_spawned':True,'encoder_forward':False}


def imported_numpy(environment_report):
    import numpy as np
    lock=environment_report['lock']
    if (np.__version__!=lock['numpy_version'] or
        Path(np.__file__).resolve()!=Path(lock['numpy_origin']).resolve()):
        raise ValueError('The actually imported NumPy must match the original locked origin/version')
    return {'version':np.__version__,'origin':str(Path(np.__file__).resolve()),
            'numerical_functions_called':0}


def loaded_files():
    import hl_admission
    return hl_admission.loaded_files()
