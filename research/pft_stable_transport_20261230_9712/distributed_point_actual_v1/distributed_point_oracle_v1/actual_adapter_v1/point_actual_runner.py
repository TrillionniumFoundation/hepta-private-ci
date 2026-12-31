"""One readonly point solve from sealed h, inherited exact G, and one w member."""
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import types

CORE_SHA='628d80375cd7e9c25de9efd1cf1642cca9a76faefe43654dabc4490025592b9e'
HELPER_SHA='64ca23e486dfe3ab7c3f23d34f7324a830064b22beb50149d6af1ea61bdc601c'
PROFILE={'cpus':1,'threads':1,'address_space_bytes':536870912,'file_bytes':67108864,'cpu_seconds':120,'wall_seconds':180}
INPUTS={'coefficients','forward','global_freeze','global_manifest','input_manifest','joint_freeze',
        'joint_public','joint_request','joint_witness','ledger_context','ledger_freeze','ledger_profile',
        'ledger_public','ledger_seal','original_manifest','original_protocol'}


def strict_json(raw):
    def pairs(items):
        result={}
        for k,v in items:
            if k in result:raise ValueError('duplicate JSON key')
            result[k]=v
        return result
    def invalid(_):raise ValueError('nonfinite JSON constant')
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)


def read_ref(alias,ref,state):
    entry={'alias':alias,'attempted':True,'completed':False,'identity_qualified':False,'python_read_bytes':0}
    state['file_read_ledger'].append(entry);state['work']['file_reads_attempted']+=1
    path=Path(ref['path']);size=ref['bytes']
    if type(size) is not int or not 0<=size<=8388608 or not path.is_absolute() or path.is_symlink():
        raise ValueError('bounded absolute non-symlink file required')
    with path.open('rb') as f:raw=f.read(size+1)
    entry['python_read_bytes']=len(raw);entry['sha256']=hashlib.sha256(raw).hexdigest()
    state['work']['python_bytes_read']+=len(raw)
    if alias.endswith('coefficients'):state['work']['coefficient_raw_byte_reads']+=1
    if len(raw)!=size or entry['sha256']!=ref['sha256']:raise ValueError('frozen byte identity mismatch')
    entry.update(completed=True,identity_qualified=True);state['work']['file_reads_completed']+=1
    return raw


def module(name,raw,path):
    result=types.ModuleType(name);result.__file__=path
    exec(compile(raw,path,'exec'),result.__dict__)
    return result


def serial(value):
    if type(value) is F:
        scale=10**30;lo=value.numerator*scale//value.denominator;hi=-((-value.numerator*scale)//value.denominator)
        def decimal(n):
            sign='-' if n<0 else '';n=abs(n);return sign+str(n//scale)+'.'+str(n%scale).zfill(30)
        return {'numerator_hex':hex(value.numerator),'denominator_hex':hex(value.denominator),'decimal_lower':decimal(lo),'decimal_upper':decimal(hi)}
    if isinstance(value,dict):return {k:serial(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [serial(v) for v in value]
    return value


def main():
    started,cpu=time.monotonic(),time.process_time()
    state={'schema':'hepta.point-actual.public-result.v1','status':'starting','phase':'request','completed':False,
        'result_valid_for_claim':False,'source_input_bindings_unchanged':False,'file_read_ledger':[],
        'work':dict.fromkeys(['file_reads_attempted','file_reads_completed','python_bytes_read',
            'coefficient_raw_byte_reads','new_solver_calls_attempted','new_solver_calls_completed','post_reads_attempted','post_reads_completed'],0),
        'binding_work':{},'core_work':{},'candidate_constructions':0,'model_forwards':0,'old_solver_calls':0,
        'Gram_recomputations':0,'new_basis_computations':0,'hull_recomputations':0,'automatic_science_retry':False,
        'physical_network_measured':False,'physical_network_bytes':None,'initial_distribution_measured':False,
        'initial_distribution_bytes':None,'all_F32_parameter_optimality_claimed':False,'stored_family_bound_claimed':False}
    output,request,private_failure=None,None,None
    post_refs={};private={};pending=False;core_trace={}
    try:
        raw=sys.stdin.buffer.read(65537)
        if len(raw)>65536:raise ValueError('request byte cap')
        request=strict_json(raw);output=Path(request['output_directory'])
        if not output.is_absolute() or not output.is_dir():raise ValueError('operator-created output required')
        protocol_ref={'path':request['protocol_path'],'bytes':request['protocol_bytes'],'sha256':request['protocol_sha256']}
        protocol=strict_json(read_ref('protocol',protocol_ref,state));post_refs['protocol']=protocol_ref
        if (protocol['schema']!='hepta.point-actual.protocol.v1' or protocol['request_id']!=request['request_id']
            or protocol['profile']!=PROFILE or set(protocol['inputs'])!=INPUTS
            or protocol['max_rounds']!=96 or protocol['target_gap']!={'numerator_hex':'0x1','denominator_hex':hex(2**100)}):
            raise ValueError('actual protocol/profile/input roster')
        required={'binding','core','runner','operator','operator_helpers','theory','core_controls','core_operator_receipt','core_review'}
        if not required<=set(protocol['sources']) or len(protocol['sources'])>24:raise ValueError('frozen source roster')
        if protocol['sources']['core']['sha256']!=CORE_SHA or protocol['sources']['operator_helpers']['sha256']!=HELPER_SHA:
            raise ValueError('reviewed core/helper identity')
        if (sys.byteorder!='little' or sys.float_info.radix!=2 or sys.float_info.mant_dig!=53 or
            len(os.sched_getaffinity(0))!=1 or resource.getrlimit(resource.RLIMIT_AS)!=(536870912,536870912)
            or resource.getrlimit(resource.RLIMIT_CPU)!=(120,120) or resource.getrlimit(resource.RLIMIT_FSIZE)!=(67108864,67108864)
            or any(os.environ.get(k)!='1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'))):
            raise ValueError('runtime profile or binary64 host mismatch')
        state.update(phase='source_snapshots',protocol_sha256=request['protocol_sha256'])
        sources={}
        for role,ref in sorted(protocol['sources'].items()):
            sources[role]=read_ref('source:'+role,ref,state);post_refs['source:'+role]=ref
        controls=strict_json(sources['core_controls']);cost=strict_json(sources['core_operator_receipt'])
        if (controls['status']!='passed' or controls['counts']['cases_passed']!=31
            or controls['source_before']!=controls['source_after']
            or controls['source_before']['point_oracle.py']!={k:protocol['sources']['core'][k] for k in ('bytes','sha256')}
            or cost['status']!='passed' or cost['child_terminal_confirmed'] is not True or cost['terminal_unknown'] is not False
            or cost['artifacts']['CONTROLS.json']!={k:protocol['sources']['core_controls'][k] for k in ('bytes','sha256')}):
            raise ValueError('qualified core receipt linkage')
        binding=module('frozen_point_actual_binding',sources['binding'],protocol['sources']['binding']['path'])
        state['phase']='input_snapshots';data={}
        for role,ref in sorted(protocol['inputs'].items()):
            data[role]=read_ref('input:'+role,ref,state);post_refs['input:'+role]=ref
        docs={role:binding.strict_json(raw) for role,raw in data.items() if role!='coefficients'}
        state['phase']='metadata_closure'
        bound=binding.bind(docs,protocol['inputs'],state['binding_work'])
        if bound['context']!=protocol['expected_point_context']:raise ValueError('frozen ownership/geometry context differs')
        state['inherited_binding']={'parent_id':bound['parent_id'],'ten_artifact_sha256':bound['artifact_sha256'],
            'point_context_sha256':bound['context'],'complete_ownership':bound['ownership'],
            'ledger_source_bindings_verified':bound['old_source_bindings_verified'],'joint_file_identities_verified':bound['joint_file_identities_verified'],
            'Gram_inherited_not_recomputed':True,'full_ledger_family_inherited':True,'only_actual_array_decoded':'w'}
        state['phase']='parse_sealed_envelope'
        lines=binding.envelope_columns(bound['visible'],state['binding_work'])
        state['phase']='decode_one_w'
        w=binding.load_w(data['coefficients'],bound['w_record'],bound['coefficient_members'],state['binding_work'])
        import numpy as np
        state['runtime']={'python':sys.version.split()[0],'numpy':np.__version__}
        columns=tuple((j,w[j],lines[j]) for j in range(764))
        core=module('frozen_actual_point_core',sources['core'],protocol['sources']['core']['path'])
        state['phase']='one_new_point_solve';state['work']['new_solver_calls_attempted']+=1
        answer=core.solve(bound['gram'],columns,bound['ownership'],bound['context'],
                          target_gap=F(1,2**100),max_rounds=96,trace=core_trace)
        state['work']['new_solver_calls_completed']+=1
        old=docs['joint_witness']['solver_answer']
        old_lower=binding.exact(old['global_lower'],state['binding_work'])
        old_upper=binding.exact(old['global_upper'],state['binding_work'])
        if (answer['c']!=bound['c'] or answer['lower']>old_upper or old_lower>answer['upper']
            or answer['full_positive_domain_covered'] is not True or answer['all_feasible_kappa'] is not True):
            raise ValueError('same-family exact c/reference enclosure disagrees')
        state['output']=serial(answer)
        state['reference_enclosure_overlap_checked_without_old_solver_call']=True
        state['core_work']=dict(core_trace['work'])
        private.update(point_context_payload=bound['context_payload'],exact_gram=serial(bound['gram']),
                       inherited_c=serial(bound['c']),solver_trace=core_trace,solver_answer=serial(answer))
        pending=True
    except BaseException as error:
        state.update(status='failed',error_type=type(error).__name__)
        private_failure={'error':str(error),'traceback':traceback.format_exc()}
    finally:
        state['core_work']=dict(core_trace.get('work',{}))
        state['core_trace_status']=core_trace.get('status','not_called')
        state['core_trace_completed']=core_trace.get('completed',False)
        post_errors=[]
        for alias,ref in sorted(post_refs.items()):
            state['work']['post_reads_attempted']+=1
            try:read_ref('post:'+alias,ref,state);state['work']['post_reads_completed']+=1
            except BaseException as error:post_errors.append({'alias':alias,'error_type':type(error).__name__})
        if post_errors:state.update(status='failed',post_binding_errors=post_errors)
        if pending and not post_errors:
            state.update(status='bounded_all_feasible_kappa_ideal_family',phase='completed',completed=True,
                         result_valid_for_claim=True,source_input_bindings_unchanged=True)
        state['internal_cost']={'wall_seconds':time.monotonic()-started,'cpu_seconds':time.process_time()-cpu,
            'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'nested child main; complete child in operator'}
        if output is not None and output.is_dir():
            private.update(request=request,private_failure=private_failure,core_trace=core_trace)
            witness=(json.dumps(private,sort_keys=True,indent=2)+'\n').encode()
            (output/'POINT_WITNESS.private.json').write_bytes(witness)
            state['private_witness']={'bytes':len(witness),'sha256':hashlib.sha256(witness).hexdigest()}
            (output/'POINT_RESULTS.public.json').write_text(json.dumps(state,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'status':state['status'],'work':state['work']}))
    return 0 if state['status']=='bounded_all_feasible_kappa_ideal_family' else 1


if __name__=='__main__':raise SystemExit(main())

