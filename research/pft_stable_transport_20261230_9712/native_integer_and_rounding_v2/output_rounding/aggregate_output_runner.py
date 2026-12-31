"""One new output-rounding bound from two completed public audit receipts."""
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import sys
import time
import traceback
import types

CORE_SHA = '8c06e50628ea4e89f9f04f099ef74f398b1742a4d322ad12c8780dd0faf3bbd3'
THEORY_SHA = '2aa63275a83e7b933f70de1a12a45fbff1699bf4ce2c45cb5dd53e823c6c2f2b'
OPERATOR_SHA = '64ca23e486dfe3ab7c3f23d34f7324a830064b22beb50149d6af1ea61bdc601c'
INPUT_SHA = {'aggregate':'024fa904be1fdf6555d9af06c705ea5f30e423fecd2bd02932f28f50df5616d7',
             'operator':'58366dcab4135e4612ff4a55f0ecde4ce55e2a981199bbd8eb0df24ad7e779b9'}
PROFILE = {'cpus':1,'threads':1,'address_space_bytes':536870912,'file_bytes':67108864,'cpu_seconds':30,'wall_seconds':40}
NORMS = {'a0','a1','v','w','parent_body','parent_head'}
ARTIFACTS = {'analytic','analytic_manifest','candidate_manifest','coefficients','global_public','global_witness','input','input_manifest','strict_public','strict_witness'}


class BindingError(ValueError):
    pass


def need(ok, message, work):
    work['checks_attempted'] += 1
    if not ok: raise BindingError(message)
    work['checks_completed'] += 1


def exact(record, work):
    work['exact_records_attempted'] += 1
    if type(record) is not dict: raise BindingError('exact record required')
    ns, ds = record['numerator_hex'], record['denominator_hex']
    if any(type(s) is not str or len(s)>4100 or not re.fullmatch(r'-?0x[0-9a-f]+',s) for s in [ns,ds]):
        raise BindingError('bounded canonical hex fraction required')
    n,d=int(ns,16),int(ds,16)
    if d<=0 or hex(n)!=ns or hex(d)!=ds or math.gcd(n,d)!=1 or max(abs(n).bit_length(),d.bit_length())>16384:
        raise BindingError('canonical fraction invalid')
    work['exact_records_completed'] += 1
    return F(n,d)


def strict_json(raw):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out: raise BindingError('duplicate JSON key')
            out[k]=v
        return out
    def invalid(_): raise BindingError('nonfinite JSON constant')
    value=json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)
    def finite(x):
        if type(x) is float and not math.isfinite(x): raise BindingError('nonfinite JSON number')
        if isinstance(x,dict):
            for v in x.values(): finite(v)
        elif isinstance(x,list):
            for v in x: finite(v)
    finite(value);return value


def validate_metadata(aggregate, operator, expected, input_specs, work):
    need(aggregate['schema']=='hepta.all-kappa-storage.aggregate-public-result.v1' and aggregate['status']=='bounded_all_feasible_kappa_storage_family', 'prior aggregate not successful',work)
    need(aggregate['mode']=='actual_aggregate_only' and aggregate['phase']=='completed', 'prior aggregate not actual terminal',work)
    for key in ['actual_instantiation_completed','full_positive_u_and_all_feasible_kappa','source_request_bindings_unchanged','result_valid_for_claim']:
        need(aggregate[key] is True,'prior required flag absent: '+key,work)
    for key in ['automatic_science_retry','all_F32_parameter_optimality_claimed','whole_model_optimality_claimed']:
        need(aggregate[key] is False,'prior scope/retry flag invalid: '+key,work)
    for key in ['real_NPZ_reads','array_deserializations','model_forwards','candidate_constructions','optimizer_calls']:
        need(type(aggregate[key]) is int and aggregate[key]==0,'prior activity scope invalid: '+key,work)
    need(operator['schema']=='hepta.all-kappa-storage.aggregate-operator.v2' and operator['status']=='completed' and operator['exit_code']==0, 'prior operator not successful',work)
    need(operator['automatic_science_retry'] is False and all(operator[k]==0 for k in ['real_NPZ_reads','model_forwards','candidate_constructions']), 'prior operator activity scope invalid',work)
    need(operator['child_terminal_confirmed'] is True and operator['cleanup_completed'] is True and operator['terminal_unknown'] is False, 'prior child terminal unknown',work)
    need(operator['subprocess_attempted']==operator['subprocess_started']==operator['subprocess_completed']==1 and operator['cleanup_exit_code']==0, 'prior process completion count invalid',work)
    need(operator['cleanup_kill_attempted']==operator['cleanup_kill_sent']==0 and operator['hard_termination_confirmed'] is False and operator['cleanup_errors']==[], 'prior operator terminated/error state',work)
    need(operator['whole_child_cost']['complete_child_cost_available'] is True and operator['profile']==PROFILE, 'prior whole-child cost/profile incomplete',work)
    need(operator['child_status']==aggregate['status'] and operator['child_counts']==aggregate['work'], 'prior receipt/result work mismatch',work)
    need(operator['artifacts']['AGGREGATE_RESULTS.public.json']=={k:input_specs['aggregate'][k] for k in ['bytes','sha256']}, 'prior operator does not bind aggregate bytes',work)
    need(operator['request_sha256']==expected['prior_request_sha256'] and aggregate['protocol_sha256']==expected['prior_protocol_sha256'], 'prior frozen request/protocol mismatch',work)
    aw=aggregate['work']
    need(aw['core_calls_attempted']==aw['core_calls_completed']==1 and aw['gain_arithmetic_attempted']==aw['gain_arithmetic_completed']==5, 'prior scientific call count incomplete',work)
    for attempted,completed in [('file_reads_attempted','file_reads_completed'),('semantic_checks_attempted','semantic_checks_completed'),('exact_records_attempted','exact_records_completed'),('source_post_checks_attempted','source_post_checks_completed'),('input_post_checks_attempted','input_post_checks_completed')]:
        need(aw[attempted]==aw[completed], 'prior incomplete work: '+attempted,work)
    need(aw['file_reads_completed']==24 and aw['source_post_checks_completed']==8 and aw['input_post_checks_completed']==3, 'prior pre/post coverage incomplete',work)
    ledger={}
    for item in aggregate['file_read_ledger']:
        alias=item['alias']
        need(alias not in ledger and all(item[k] is True for k in ['attempted','completed','identity_qualified']), 'prior ledger duplicated/incomplete',work)
        ledger[alias]={'bytes':item['python_read_bytes'],'sha256':item['sha256']}
    expected_pre=expected['prior_pre_identity_ledger']
    need(set(ledger)==set(expected_pre)|{'post:'+k for k in expected_pre}, 'prior ledger roster mismatch',work)
    for alias, identity in expected_pre.items():
        need(ledger[alias]==identity and ledger['post:'+alias]==identity, 'prior source/input identity mismatch: '+alias,work)
    need(operator['runner_source_sha256']==ledger['source:runner']['sha256'], 'prior runner identity mismatch',work)
    out,report=aggregate['output'],aggregate['binding_report']
    need(out['schema']=='hepta.all-kappa-storage.sublevel-bound.v1' and out['ideal_lower_scope']=='all_feasible_kappa', 'prior core scope mismatch',work)
    need(aggregate['core_trace']['status']=='completed' and aggregate['core_trace']['completed'] is True and aggregate['core_trace']['api']=='bound_all_kappa', 'prior core trace incomplete',work)
    need(out['work']==aggregate['core_trace']['work'], 'prior output/core trace mismatch',work)
    need(report['same_parent_id']==expected['parent_id'] and re.fullmatch('[0-9a-f]{64}',report['same_parent_id']) is not None, 'parent identity mismatch',work)
    need(set(report['ten_artifact_sha256'])==ARTIFACTS and report['ten_artifact_sha256']==expected['artifact_sha256'], 'ten-artifact identity mismatch',work)
    need(report['shared_source_ledger_identities_verified']==164 and report['total_columns']==764 and report['violating_columns']==201, 'prior geometry/source coverage mismatch',work)
    need(report['original_domination_passed'] is False and report['original_unmodified_lower_transfer_valid'] is False, 'invalid old lower transfer promotion',work)
    need(report['scope_derived_from_exact_domain_and_gain_theorem_not_label_only'] is True and report['candidate_in_same_finite_pipeline_evidence_inherited'] is True, 'prior exact domain/candidate binding absent',work)
    need(out['dimensions']==expected['dimensions'], 'selected geometry dimensions mismatch',work)
    need(set(out['squared_norms'])==set(report['six_exact_norms_verified'])==set(expected['squared_norms'])==NORMS, 'six-norm roster mismatch',work)
    norms={name:exact(out['squared_norms'][name],work) for name in sorted(NORMS)}
    need(norms=={name:exact(report['six_exact_norms_verified'][name],work) for name in sorted(NORMS)}=={name:exact(expected['squared_norms'][name],work) for name in sorted(NORMS)}, 'six exact norms disagree',work)
    U,u,L=(exact(out[k],work) for k in ['candidate_stored_energy','candidate_u','ideal_global_lower'])
    need(U==exact(report['candidate_energy_verified'],work)==exact(expected['candidate_energy'],work)==exact(out['stored_family_energy_upper'],work), 'candidate energy inconsistent',work)
    need(u==exact(report['candidate_u_verified'],work)==exact(expected['candidate_u'],work), 'candidate u inconsistent',work)
    need(L==exact(report['L_all_recomputed'],work)==exact(expected['ideal_all_lower'],work), 'full-family ideal lower inconsistent',work)
    need(exact(report['g'],work)==norms['v'] and U>=0 and L>=0 and 0<u<=1, 'gain geometry/domain inconsistent',work)
    old_lower=exact(out['stored_family_energy_lower'],work)
    need(0<=old_lower<=U and exact(out['candidate_suboptimality_upper'],work)==U-old_lower, 'prior stored interval internally inconsistent',work)
    for key in ['finite_RNE_pipeline_required','requires_admitted_stored_candidate_and_bound_geometry','requires_independently_valid_all_feasible_ideal_lower','includes_all_subnormal_additive_terms']:
        need(out[key] is True,'prior premise missing: '+key,work)
    need(out['assumes_orthogonality'] is False and out['uses_ideal_norm_le_sqrt_stored_energy'] is False, 'prior unsafe norm assumption',work)
    return {'d':out['dimensions']['feature'],'m':out['dimensions']['selected'],'norms':norms,'U':U,'u':u,'L':L,'prior_stored_lower':old_lower}


def read_frozen(alias,spec,state,limit=262144):
    entry={'alias':alias,'attempted':True,'completed':False,'identity_qualified':False,'python_read_bytes':0}
    state['file_read_ledger'].append(entry);state['work']['file_reads_attempted']+=1
    size=spec['bytes']
    if type(size) is not int or not 0<=size<=limit or not Path(spec['path']).is_absolute():raise BindingError('invalid bounded absolute file spec')
    with Path(spec['path']).open('rb') as handle:raw=handle.read(size+1)
    entry['python_read_bytes']=len(raw);state['work']['python_bytes_read']+=len(raw);entry['sha256']=hashlib.sha256(raw).hexdigest()
    if len(raw)!=size or entry['sha256']!=spec['sha256']:raise BindingError('frozen identity mismatch: '+alias)
    entry.update(completed=True,identity_qualified=True);state['work']['file_reads_completed']+=1
    return raw


def serial(value):
    if type(value) is F:
        scale=10**24;low=value.numerator*scale//value.denominator;high=-((-value.numerator*scale)//value.denominator)
        def dec(n):
            sign='-' if n<0 else '';n=abs(n);return sign+str(n//scale)+'.'+str(n%scale).zfill(24)
        return {'numerator_hex':hex(value.numerator),'denominator_hex':hex(value.denominator),'decimal_lower':dec(low),'decimal_upper':dec(high)}
    if isinstance(value,dict):return {k:serial(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [serial(v) for v in value]
    return value


def main():
    start,cpu=time.monotonic(),time.process_time()
    state={'schema':'hepta.storage-output-rounding.aggregate-public.v2','status':'starting','phase':'request','file_read_ledger':[],
        'work':dict.fromkeys(['checks_attempted','checks_completed','exact_records_attempted','exact_records_completed','file_reads_attempted','file_reads_completed','python_bytes_read','core_calls_attempted','core_calls_completed'],0),
        'core_trace':{},'real_NPZ_reads':0,'array_deserializations':0,'model_forwards':0,'candidate_constructions':0,'optimizer_calls':0,
        'automatic_science_retry':False,'result_valid_for_claim':False,'actual_instantiation_completed':False,'source_request_bindings_unchanged':False,
        'all_F32_parameter_optimality_claimed':False,'whole_model_optimality_claimed':False}
    output,request,private_error=None,None,None
    try:
        raw=sys.stdin.buffer.read(65537)
        if len(raw)>65536:raise BindingError('request byte cap exceeded')
        request=strict_json(raw);output=Path(request['output_directory'])
        if not output.is_absolute() or not output.is_dir():raise BindingError('operator-created output directory required')
        spec={'path':request['protocol_path'],'bytes':request['protocol_bytes'],'sha256':request['protocol_sha256']}
        protocol=strict_json(read_frozen('protocol',spec,state))
        need(protocol['schema']=='hepta.storage-output-rounding.aggregate-protocol.v2' and protocol['request_id']==request['request_id'],'new protocol identity mismatch',state['work'])
        need(protocol['mode']=='actual_aggregate_only' and protocol['profile']==PROFILE,'actual profile required',state['work'])
        need(set(protocol['sources'])=={'runner','operator','core','theory'} and set(protocol['inputs'])=={'aggregate','operator'},'new source/input roster mismatch',state['work'])
        need(protocol['sources']['core']['sha256']==CORE_SHA and protocol['sources']['theory']['sha256']==THEORY_SHA and protocol['sources']['operator']['sha256']==OPERATOR_SHA,'new reviewed source identity mismatch',state['work'])
        need(all(protocol['inputs'][k]['sha256']==v for k,v in INPUT_SHA.items()),'original completed input identity mismatch',state['work'])
        need(len(os.sched_getaffinity(0))==1 and resource.getrlimit(resource.RLIMIT_AS)==(536870912,536870912) and resource.getrlimit(resource.RLIMIT_CPU)==(30,30),'actual runtime constraints absent',state['work'])
        need(resource.getrlimit(resource.RLIMIT_FSIZE)==(67108864,67108864) and all(os.environ.get(k)=='1' for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']),'actual file/thread constraints absent',state['work'])
        state.update(phase='source_and_input_binding',protocol_sha256=request['protocol_sha256'])
        sources={role:read_frozen('source:'+role,protocol['sources'][role],state) for role in sorted(protocol['sources'])}
        inputs={role:strict_json(read_frozen('input:'+role,protocol['inputs'][role],state)) for role in sorted(protocol['inputs'])}
        params=validate_metadata(inputs['aggregate'],inputs['operator'],protocol['expected'],protocol['inputs'],state['work'])
        state['inherited_binding']={'parent_id':protocol['expected']['parent_id'],'ten_artifact_sha256':protocol['expected']['artifact_sha256'],
            'prior_protocol_sha256':inputs['aggregate']['protocol_sha256'],'prior_core_completed_once':True,'prior_terminal_confirmed':True,
            'same_exact_norms_U_u_Lall_verified':True,'old_domination_remains_false':True,'input_identities':{k:{z:v[z] for z in ['bytes','sha256']} for k,v in protocol['inputs'].items()}}
        core=types.ModuleType('frozen_output_rounding_core');core.__file__=protocol['sources']['core']['path']
        exec(compile(sources['core'],core.__file__,'exec'),core.__dict__)
        state['phase']='one_new_core_call';state['work']['core_calls_attempted']+=1
        result=core.bound_output_rounding(params['d'],params['m'],params['norms'],params['U'],params['u'],ideal_lower=params['L'],ideal_lower_scope='all_feasible_kappa',trace=state['core_trace'])
        state['work']['core_calls_completed']+=1;state['output']=serial(result)
        state['prior_stored_lower_for_comparison']=serial(params['prior_stored_lower'])
        state['phase']='post_identity'
        for role in sorted(protocol['sources']):read_frozen('post:source:'+role,protocol['sources'][role],state)
        for role in sorted(protocol['inputs']):read_frozen('post:input:'+role,protocol['inputs'][role],state)
        read_frozen('post:protocol',spec,state)
        state.update(status='bounded_all_feasible_kappa_storage_family',phase='completed',source_request_bindings_unchanged=True,result_valid_for_claim=True,actual_instantiation_completed=True)
    except BaseException as error:
        state.update(status='failed',error_type=type(error).__name__,result_valid_for_claim=False,actual_instantiation_completed=False)
        private_error={'error':str(error),'traceback':traceback.format_exc()}
        if isinstance(error,BindingError) and '/' not in str(error) and '\\' not in str(error):state['error']=str(error)
    finally:
        state['internal_cost']={'wall_seconds':time.monotonic()-start,'process_cpu_seconds':time.process_time()-cpu,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'nested child main; complete process cost in unchanged generic operator'}
        if output is not None and output.is_dir():
            public=(json.dumps(state,sort_keys=True,indent=2)+'\n').encode();(output/'AGGREGATE_RESULTS.public.json').write_bytes(public)
            (output/'AGGREGATE_TRACE.private.json').write_text(json.dumps({'request':request,'private_failure':private_error,'public_result_sha256':hashlib.sha256(public).hexdigest()},sort_keys=True,indent=2)+'\n')
    print(json.dumps({'status':state['status'],'work':state['work']}))
    return 0 if state['status']=='bounded_all_feasible_kappa_storage_family' else 1


if __name__=='__main__':raise SystemExit(main())
