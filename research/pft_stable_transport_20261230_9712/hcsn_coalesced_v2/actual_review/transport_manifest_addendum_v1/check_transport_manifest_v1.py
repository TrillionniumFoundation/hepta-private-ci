"""Seventeen content identities and path bindings only; no HCSN/math replay."""
import argparse,hashlib,json,os,resource,sys,time
from pathlib import Path

EXPECTED = (
    'ARTIFACT_MANIFEST_V2_1.json','PROTOCOL_INDENT_ADDENDUM_V2_ZH.md','PROTOCOL_V2_1_ZH.md',
    'TRANSPORT_HANDOFF_V2_1_ZH.md','attempt_indent_v2/OUTER_INDENT_ONLY_V2.diff',
    'attempt_indent_v2/TRANSPORT_INDENT_RESULT_V2.json',
    'attempt_indent_v2/hcsn_coalesced_colab_compact_v2_1.py',
    'attempt_strip_v1/COMMENTS_BLANKS_ONLY.py','attempt_strip_v1/OUTER_SOURCE_STRIP_V1.diff',
    'attempt_strip_v1/RECONSTRUCTED_ORIGINAL_4c97a4aa.py','attempt_strip_v1/TRANSPORT_STRIP_RESULT_V1.json',
    'immutable_inputs/BUNDLE_PREPARATION.failed.json','immutable_inputs/HCSN_FROZEN_SOURCE.zip',
    'immutable_inputs/SOURCE_FREEZE_V2.json','immutable_inputs/bounded_coalesced_bundle.py.in',
    'prepare_outer_indent_v2_1.py','prepare_outer_strip_v2_1.py')

def identity(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def need(ok,name):
    if not ok:raise ValueError(name)

def unique(pairs):
    d={}
    for k,v in pairs:need(k not in d,'duplicate_key');d[k]=v
    return d

def parse(b):
    return json.loads(b,object_pairs_hook=unique,
        parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite_json')))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--bindings',type=Path,required=True)
    p.add_argument('--bindings-sha256',required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=False,exist_ok=False)
    start,cpu=time.perf_counter(),time.process_time()
    r={'schema':'pft.hcsn.transport-manifest.metadata-addendum.v1','status':'started','checks':[],
        'errors':[],'read_attempts':0,'read_completed':0,'read_bytes':0,'source_before':identity(Path(__file__).read_bytes()),
        'graph_calls':0,'Fraction_calculations':0,'old_audit_invocations':0,'old_suites':0,'new_runtime_calls':0,
        'original_audit_status_remains':'failed','original_audit_checks_passed':749,'original_audit_checks_attempted':766}
    observed={}
    def read(path,pin,label):
        r['read_attempts']+=1
        path=Path(path)
        need(path.is_absolute() and path.resolve(strict=True)==path and path.is_file() and not path.is_symlink(),'fixed_regular_input')
        need(type(pin['bytes'])is int and 0<=pin['bytes']<=8388608,'file_cap')
        with path.open('rb') as f:b=f.read(pin['bytes']+1)
        r['read_bytes']+=len(b);need(identity(b)==pin,'input_identity')
        r['read_completed']+=1;observed[label]=(path,pin)
        return b
    def check(label,ok):
        r['checks'].append({'check':label,'passed':bool(ok)})
    try:
        r['actual_profile']={'affinity':sorted(os.sched_getaffinity(0)),
            'address_space':list(resource.getrlimit(resource.RLIMIT_AS)),
            'cpu_seconds':list(resource.getrlimit(resource.RLIMIT_CPU))}
        need(len(r['actual_profile']['affinity'])==1 and r['actual_profile']['address_space']==[268435456]*2 and
            r['actual_profile']['cpu_seconds']==[10,11],'fixed_metadata_profile')
        b=a.bindings.read_bytes();need(identity(b)['sha256']==a.bindings_sha256,'binding_identity')
        bindings=parse(b);r['bindings']=identity(b)
        need(set(bindings['expected_paths'])==set(EXPECTED) and len(EXPECTED)==17,'fixed_expected_names')
        need(set(bindings['documents'])=={'result','operator','inputs','locators','transport_manifest','freeze'},'fixed_document_roles')
        docs={n:parse(read(v['path'],v['identity'],n)) for n,v in bindings['documents'].items()}
        original,operator,inputs,locators,manifest,freeze=(docs[n] for n in ['result','operator','inputs','locators','transport_manifest','freeze'])
        failures=[x['check'] for x in original['checks'] if not x['passed']]
        expected=['source.transport_manifest.'+n for n in EXPECTED]
        check('original_failed_run_exact_scope',original['status']=='failed' and not original['errors'] and
            original['checks_passed']==749 and original['checks_attempted']==766 and
            set(failures)==set(expected) and len(failures)==len(expected)==17 and
            original['input_identities_verified_before']==original['input_identities_verified_after']==84 and
            operator['source_unchanged'] and operator['status']=='failed' and operator['process']['exit_code']==1)
        need(set(failures)==set(expected) and len(failures)==17,'no_unrelated_failure_can_be_waived')
        check('original_identity_chain',
            original['input_manifest']==bindings['documents']['inputs']['identity']==
                freeze['files']['AUDIT_INPUTS_V2.json'] and
            original['input_locators_private_identity']==bindings['documents']['locators']['identity']==
                freeze['files']['AUDIT_LOCATORS_V2.private.json'] and
            operator['input_freeze']==bindings['documents']['freeze']['identity'] and
            original['source']==freeze['files']['audit_saved_coalesced_v2.py'] and
            inputs['files']['transport/TRANSPORT_COMPLETE_MANIFEST_V2_1.json']==bindings['documents']['transport_manifest']['identity'])
        need(set(manifest['files'])==set(EXPECTED) and manifest['source_file_count']==17,'exact_transport_roster')
        for name in EXPECTED:
            row=manifest['files'][name];key='transport/'+name
            need(set(row)=={'bytes','sha256','source_path'},'exact_three_field_schema')
            expected_path=bindings['expected_paths'][name]
            path_bound=type(row['source_path'])is str and row['source_path']==expected_path==locators['files'][key]
            check('source_path_binding.'+name,path_bound)
            need(path_bound,'path_binding_before_read')
            expected_identity={k:row[k] for k in ['bytes','sha256']}
            found=identity(read(expected_path,inputs['files'][key],key))
            check('content_identity.'+name,found==expected_identity==inputs['files'][key])
        r['corrected_content_checks_passed']=sum(x['passed'] for x in r['checks'] if x['check'].startswith('content_identity.'))
        r['source_path_checks_passed']=sum(x['passed'] for x in r['checks'] if x['check'].startswith('source_path_binding.'))
        r['interpretation']='All three fields are checked: source_path against the independently frozen locator and explicit mapping, then bytes/sha256 against actual fixed-file bytes. Original failed audit remains unchanged.'
    except BaseException as e:
        r['errors'].append({'stage':'metadata','error_type':type(e).__name__})
    finally:
        for label,(path,pin) in observed.items():
            try:check('unchanged_after.'+label,identity(path.read_bytes())==pin)
            except BaseException as e:check('unchanged_after.'+label,False);r['errors'].append({'stage':'after','error_type':type(e).__name__})
        try:check('source_unchanged',identity(Path(__file__).read_bytes())==r['source_before'])
        except BaseException:check('source_unchanged',False)
        try:check('bindings_unchanged',identity(a.bindings.read_bytes())==r.get('bindings'))
        except BaseException:check('bindings_unchanged',False)
        check('no_numerical_library_loaded',not any(k=='mpmath' or k.startswith('mpmath.') or k=='numpy' or k.startswith('numpy.') for k in sys.modules))
        r['checks_attempted']=len(r['checks']);r['checks_passed']=sum(x['passed'] for x in r['checks'])
        r['status']='passed' if not r['errors'] and r['checks_attempted']==r['checks_passed'] and \
            r.get('corrected_content_checks_passed')==r.get('source_path_checks_passed')==17 else 'failed'
        r['self_cost_before_result_write']={'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-start,
            'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'new metadata addendum child prefix only'}
        with (a.out/'METADATA_ADDENDUM_RESULTS_V1.json').open('x') as f:json.dump(r,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({'status':r['status'],'content_checks':r.get('corrected_content_checks_passed'),
        'path_checks':r.get('source_path_checks_passed'),'checks_attempted':r['checks_attempted'],
        'checks_passed':r['checks_passed'],'errors':r['errors']},sort_keys=True),flush=True)
    return 0 if r['status']=='passed' else 1

if __name__=='__main__':raise SystemExit(main())

