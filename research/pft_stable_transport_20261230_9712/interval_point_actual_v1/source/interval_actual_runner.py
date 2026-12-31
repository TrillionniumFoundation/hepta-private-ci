"""One interval solve from frozen h, inherited Gram and exactly one w decode."""
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import types

PROFILE=dict(cpus=1,threads=1,address_space_bytes=536870912,file_bytes=67108864,cpu_seconds=120,wall_seconds=180)
HELPER_SHA='64ca23e486dfe3ab7c3f23d34f7324a830064b22beb50149d6af1ea61bdc601c'
CORE_SHA={'arithmetic':'a7a773cdc8b0fd52af189f4d9c539eff9a7b3c64967684810d666dd358f71483',
 'point':'d244566179d80e67c8779a083d78dabeff091b484aa6f2634a59996bebd27f71',
 'solver':'371f816fc208ad0def7e7479f0fb0772db462577f85f25c8e1aff305bbed535a'}
CORE_MODULES={'arithmetic':'interval_arithmetic','point':'interval_point_oracle','solver':'interval_solver'}
REQUIRED_SOURCES={'parent_binding','adapter_binding','arithmetic','point','solver','runner','operator','operator_helpers',
 'theory','api','core_controls_v1','core_receipt_v1','core_controls_v2','core_receipt_v2','core_union',
 'parent_controls','parent_receipt','adapter_controls','adapter_receipt','adapter_protocol','root_review'}


def strict_json(raw):
    def pairs(items):
        result={}
        for k,v in items:
            if k in result:raise ValueError('duplicate JSON key')
            result[k]=v
        return result
    def invalid(_):raise ValueError('nonfinite JSON number')
    def number(s):
        f=float(s)
        if not math.isfinite(f):return invalid(s)
        return f
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid,parse_float=number)


def inc(state,key,n=1):state['work'][key]=state['work'].get(key,0)+n


def read_ref(alias,ref,state):
    entry=dict(alias=alias,attempted=True,completed=False,identity_qualified=False,python_read_bytes=0)
    state['file_read_ledger'].append(entry);inc(state,'file_reads_attempted')
    path,size=Path(ref['path']),ref['bytes']
    if type(size) is not int or not 0<=size<=8388608 or not path.is_absolute() or path.is_symlink():
        raise ValueError('bounded absolute non-symlink input required')
    with path.open('rb') as f:raw=f.read(size+1)
    entry.update(python_read_bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    inc(state,'python_bytes_read',len(raw))
    if alias.endswith('coefficients'):inc(state,'coefficient_raw_byte_reads')
    if len(raw)!=size or entry['sha256']!=ref['sha256']:raise ValueError('frozen identity mismatch')
    entry.update(completed=True,identity_qualified=True);inc(state,'file_reads_completed')
    return raw


def module(name,raw,path):
    obj=types.ModuleType(name);obj.__file__=path
    exec(compile(raw,path,'exec'),obj.__dict__)
    return obj


def load_core(raws,refs,state):
    inc(state,'module_groups_attempted')
    if set(raws)!=set(CORE_SHA) or set(refs)!=set(CORE_SHA):raise ValueError('exact core module roster')
    for role in CORE_SHA:
        inc(state,'module_hash_checks_attempted')
        raw=raws[role]
        if len(raw)!=refs[role]['bytes'] or hashlib.sha256(raw).hexdigest()!=refs[role]['sha256'] or refs[role]['sha256']!=CORE_SHA[role]:
            raise ValueError('qualified core module bytes differ')
        if CORE_MODULES[role] in sys.modules:raise ValueError('preexisting core module is not reused')
        inc(state,'module_hash_checks_completed')
    created=[]
    try:
        for role in ('arithmetic','point','solver'):
            inc(state,'module_installs_attempted')
            name=CORE_MODULES[role];obj=types.ModuleType(name);obj.__file__=refs[role]['path']
            obj.__frozen_source_sha256__=refs[role]['sha256'];sys.modules[name]=obj;created.append((name,obj))
            exec(compile(raws[role],refs[role]['path'],'exec'),obj.__dict__)
            inc(state,'module_installs_completed')
        inc(state,'module_groups_completed')
        return created[-1][1]
    except BaseException:
        for name,obj in reversed(created):
            if sys.modules.get(name) is obj:del sys.modules[name]
        raise


def serial(value):
    if type(value) is F:
        scale=10**30;lo=value.numerator*scale//value.denominator;hi=-((-value.numerator*scale)//value.denominator)
        def decimal(n):
            sign='-' if n<0 else '';n=abs(n)
            return sign+str(n//scale)+'.'+str(n%scale).zfill(30)
        return dict(numerator_hex=hex(value.numerator),denominator_hex=hex(value.denominator),decimal_lower=decimal(lo),decimal_upper=decimal(hi))
    if isinstance(value,dict):return {k:serial(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [serial(v) for v in value]
    return value


def main():
    started,cpu=time.monotonic(),time.process_time()
    state=dict(schema='hepta.interval-point.actual-public.v1',status='starting',phase='request',completed=False,
        result_valid_for_claim=False,source_input_bindings_unchanged=False,file_read_ledger=[],work={},
        parent_binding_work={},interval_binding_work={},core_work={},candidate_constructions=0,
        model_forwards=0,old_solver_calls=0,Gram_recomputations=0,new_basis_computations=0,hull_recomputations=0,
        automatic_science_retry=False,physical_network_measured=False,physical_network_bytes=None,
        initial_distribution_measured=False,initial_distribution_bytes=None,initial_serialization_measured=False,
        all_F32_parameter_optimality_claimed=False,stored_family_bound_claimed=False)
    output,request,failure=None,None,None
    post_refs,private,core_trace={},{},{}
    pending=False
    try:
        raw=sys.stdin.buffer.read(65537)
        if len(raw)>65536:raise ValueError('request byte cap')
        request=strict_json(raw)
        if type(request) is not dict or set(request)!={'request_id','protocol_path','protocol_bytes','protocol_sha256','output_directory'}:
            raise ValueError('request roster')
        output=Path(request['output_directory'])
        if not output.is_absolute() or not output.is_dir():raise ValueError('operator-created output required')
        ref=dict(path=request['protocol_path'],bytes=request['protocol_bytes'],sha256=request['protocol_sha256'])
        protocol=strict_json(read_ref('protocol',ref,state));post_refs['protocol']=ref
        if (protocol['schema']!='hepta.interval-point.actual-protocol.v1' or protocol['request_id']!=request['request_id']
            or protocol['profile']!=PROFILE or not REQUIRED_SOURCES<=set(protocol['sources'])
            or len(protocol['sources'])>32 or protocol['sources']['operator_helpers']['sha256']!=HELPER_SHA):
            raise ValueError('actual protocol/profile/source roster')
        if (sys.byteorder!='little' or sys.float_info.radix!=2 or sys.float_info.mant_dig!=53
            or len(os.sched_getaffinity(0))!=1 or resource.getrlimit(resource.RLIMIT_AS)!=(536870912,536870912)
            or resource.getrlimit(resource.RLIMIT_CPU)!=(120,120) or resource.getrlimit(resource.RLIMIT_FSIZE)!=(67108864,67108864)
            or any(os.environ.get(k)!='1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'))):
            raise ValueError('runtime profile mismatch')
        state.update(phase='source_snapshots',protocol_sha256=request['protocol_sha256'])
        sources={}
        for role,ref in sorted(protocol['sources'].items()):
            sources[role]=read_ref('source:'+role,ref,state);post_refs['source:'+role]=ref
        parent=module('frozen_parent_point_binding',sources['parent_binding'],protocol['sources']['parent_binding']['path'])
        binding=module('frozen_interval_actual_binding',sources['adapter_binding'],protocol['sources']['adapter_binding']['path'])
        bw=state['interval_binding_work']
        binding.source_gate(protocol['sources'],bw);binding.profile_check(protocol['numeric_profile'],bw)
        if set(protocol['inputs'])!=binding.INPUTS:raise ValueError('actual input roster')
        proof_roles=('core_controls_v1','core_receipt_v1','core_controls_v2','core_receipt_v2',
                     'core_union','parent_controls','parent_receipt','adapter_controls','adapter_receipt')
        proofs={k:parent.strict_json(sources[k]) for k in proof_roles}
        binding.core_qualification(proofs,protocol['sources'],bw)
        binding.adapter_qualification(proofs,protocol['sources'],bw)
        binding.root_review(parent.strict_json(sources['root_review']),protocol['sources'],protocol['inputs'],
                            protocol['numeric_profile'],request['request_id'],bw)
        state['phase']='input_snapshots'
        data={}
        for role,ref in sorted(protocol['inputs'].items()):
            data[role]=read_ref('input:'+role,ref,state);post_refs['input:'+role]=ref
        docs={role:parent.strict_json(raw) for role,raw in data.items() if role!='coefficients'}
        state['phase']='metadata_closure'
        bound=parent.bind({k:docs[k] for k in binding.OLD_INPUTS if k!='coefficients'},
                          {k:protocol['inputs'][k] for k in binding.OLD_INPUTS},state['parent_binding_work'])
        reference=binding.exact_reference(bound,docs,protocol['inputs'],bw)
        payload,context=binding.make_context(bound,protocol['inputs'],protocol['sources'],
                                             protocol['numeric_profile'],reference,bw)
        if context!=protocol['expected_interval_context']:raise ValueError('frozen new context differs')
        state['inherited_binding']=dict(parent_id=bound['parent_id'],ten_artifact_sha256=bound['artifact_sha256'],
            parent_point_context_sha256=bound['context'],interval_context_sha256=context,complete_ownership=bound['ownership'],
            ledger_source_bindings_verified=bound['old_source_bindings_verified'],joint_file_identities_verified=bound['joint_file_identities_verified'],
            only_actual_array_decoded='w',full_ledger_family_inherited=True,Gram_inherited_not_recomputed=True)
        state['phase']='parse_envelope_decode_one_w'
        lines=parent.envelope_columns(bound['visible'],state['parent_binding_work'])
        w=parent.load_w(data['coefficients'],bound['w_record'],bound['coefficient_members'],state['parent_binding_work'])
        import numpy as np
        state['runtime']=dict(python=sys.version.split()[0],numpy=np.__version__)
        if any(proofs[k]['numpy_version']!=np.__version__ or not proofs[k]['python'].startswith(sys.version.split()[0]+' ') for k in ('core_controls_v1','core_controls_v2')):
            raise ValueError('qualified runtime version differs')
        core=load_core({k:sources[k] for k in CORE_SHA},{k:protocol['sources'][k] for k in CORE_SHA},state)
        columns=tuple((j,w[j],lines[j]) for j in range(764))
        state['phase']='one_new_interval_solve';inc(state,'new_solver_calls_attempted')
        answer=core.solve(bound['gram'],columns,bound['ownership'],context,target_gap=F(1,1000000),
                          max_rounds=96,limits=dict(binding.LIMITS),trace=core_trace)
        inc(state,'new_solver_calls_completed')
        binding.check_answer(answer,bound,reference,bw)
        state['output']=serial(answer)
        state['reference_enclosure_overlap_checked_without_old_solver_call']=True
        state['reference_used_to_tighten_bounds']=False
        private.update(interval_context_payload=payload,exact_gram=serial(bound['gram']),inherited_c=serial(bound['c']),
                       solver_answer=serial(answer),reference_bounds=serial(reference))
        pending=True
    except BaseException as error:
        state.update(status='failed',error_type=type(error).__name__)
        failure=dict(error=str(error),traceback=traceback.format_exc())
    finally:
        state['core_work']=dict(core_trace.get('work',{}))
        state['core_trace_status']=core_trace.get('status','not_called')
        state['core_trace_completed']=core_trace.get('completed',False)
        state['initial_serialization_measured']=core_trace.get('preparation_completed',False)
        state['initial_serialization_bytes']=core_trace.get('work',{}).get('initial_serialized_bytes',0)
        state['initial_packet_records']=core_trace.get('initial_distribution',[])
        state['preparation_cost']=dict(wall_seconds=core_trace.get('preparation_wall_s'),
            cpu_seconds=core_trace.get('preparation_cpu_s'),completed=core_trace.get('preparation_completed',False),
            scope='nested core preparation including exact PSD/c/ell, conversions and logical input serialization')
        post_errors=[]
        for alias,ref in sorted(post_refs.items()):
            inc(state,'post_reads_attempted')
            try:read_ref('post:'+alias,ref,state);inc(state,'post_reads_completed')
            except BaseException as error:post_errors.append(dict(alias=alias,error_type=type(error).__name__))
        if post_errors:state.update(status='failed',post_binding_errors=post_errors)
        if pending and not post_errors and core_trace.get('completed') is True and core_trace.get('status')=='completed':
            state.update(status='bounded_all_feasible_kappa_ideal_family',phase='completed',completed=True,
                         result_valid_for_claim=True,source_input_bindings_unchanged=True)
        state['internal_cost']=dict(wall_seconds=time.monotonic()-started,cpu_seconds=time.process_time()-cpu,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            scope='nested child main including all binding, initial conversion/distribution serialization and solve; full child in operator')
        if output is not None and output.is_dir():
            private.update(request=request,private_failure=failure,core_trace=core_trace)
            witness=(json.dumps(serial(private),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
            (output/'INTERVAL_WITNESS.private.json').write_bytes(witness)
            state['private_witness']=dict(bytes=len(witness),sha256=hashlib.sha256(witness).hexdigest())
            (output/'INTERVAL_RESULTS.public.json').write_text(json.dumps(state,sort_keys=True,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(status=state['status'],work=state['work'])))
    return 0 if state['status']=='bounded_all_feasible_kappa_ideal_family' else 1


if __name__=='__main__':raise SystemExit(main())
