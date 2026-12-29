"""Exact source, original public input and root authorization before execution."""
from pathlib import Path
import json,sys
import h2_io as io
import h2_qualification_contract as Q

def configure(root):
    root=Path(root)
    names=('source','dependencies/paired/source','dependencies/paired/dependencies/lower/source',
        'dependencies/paired/dependencies/shared','dependencies/paired/dependencies/direct',
        'dependencies/paired/dependencies/base/runner','dependencies/paired/dependencies/base/research',
        'dependencies/paired/dependencies/base/core','dependencies/paired/dependencies/base/vendor')
    for name in reversed(names):sys.path.insert(0,str(root/name))
    sys.dont_write_bytecode=True

def pin_read(value,maximum=Q.META_CAP):
    if type(value) is not dict or set(value)!={'path','bytes','sha256'} or not Path(value['path']).is_absolute():
        raise ValueError('Complete original absolute descriptor')
    io.digest(value['sha256'])
    if type(value['bytes']) is not int or not 0<=value['bytes']<=maximum:raise ValueError('Bounded file descriptor')
    return io.read_file(value['path'],maximum,value)

def admit(root,source_sha,binding_path,binding_sha):
    root=Path(root).resolve(strict=True)
    own=io.source_inventory(root,source_sha,Q.SOURCE_CAP)
    inherited=io.source_inventory(root/'dependencies/paired',Q.PAIRED_MANIFEST,Q.SOURCE_CAP)
    raw=io.read_file(binding_path,Q.META_CAP)
    if io.sha(raw)!=io.digest(binding_sha):raise ValueError('Actual root-owned binding')
    b=io.read_json(binding_path,Q.META_CAP)
    if (set(b)!={'schema','profile','source_manifest_sha256','normal_key','output_root','publication',
                 'resource_limits','stage','no_retry','automatic_adoption'} or
        b['schema']!='ndu.H2.root-run-binding.v3' or b['profile']!=Q.PROFILE or
        b['source_manifest_sha256']!=source_sha or b['normal_key']!=Q.KEY or
        b['resource_limits']!=json.loads(io.json_bytes(Q.resource_contract())) or
        b['stage']!='target-free-qualification-on-previously-exposed-development' or
        b['no_retry'] is not True or b['automatic_adoption'] is not False or
        not Path(b['output_root']).is_absolute()):
        raise ValueError('Separately fixed new H2 qualification source/resources')
    pub=b['publication']
    if (type(pub) is not dict or set(pub)!={'commit','source_manifest_sha256','root_review'} or
        type(pub['commit']) is not str or len(pub['commit'])!=40 or
        any(c not in '0123456789abcdef' for c in pub['commit']) or pub['source_manifest_sha256']!=source_sha):
        raise ValueError('Actual root publication, never a null template')
    review_raw=pin_read(pub['root_review']);review=json.loads(review_raw)
    if (review.get('schema')!='ndu.H2.root-source-review.v3' or
        review.get('publication_commit')!=pub['commit'] or review.get('source_manifest_sha256')!=source_sha or
        review.get('source_review_passed') is not True or review.get('scientific_start_authorized_by_root') is not True or
        review.get('single_fixed_qualification') is not True):
        raise ValueError('Actual root review/one-run authorization required')
    configure(root)
    import hl_admission
    historical=hl_admission.prerequisites(root/'dependencies/paired')
    return {'root_binding':b,'binding_pin':io.pin(raw),'run_identity':io.sha(raw),
        'source':own,'paired_source':inherited,'root_review':{'pin':io.pin(review_raw),'value':review},
        'historical_prerequisites':historical,'old_scientific_jobs_replayed':0}

def environment(root):
    import hl_admission
    result=hl_admission.environment(Path(root)/'dependencies/paired')
    return {'original':result,'lock':result['lock'],'new_backend_substitution':False,
        'foundation_encoder_or_new_target_admitted':False}

def loaded_files():
    import hl_admission
    return hl_admission.loaded_files()
