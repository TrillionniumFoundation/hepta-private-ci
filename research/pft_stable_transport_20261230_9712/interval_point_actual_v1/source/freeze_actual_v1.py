"""Freeze interval actual metadata only; never decode NPZ or call a solver."""
from pathlib import Path
from fractions import Fraction
import hashlib
import importlib.metadata
import json
import os
import resource
import stat
import sys
import time
import types

BASE=Path(__file__).resolve().parent
REQUEST_ID='pft971240-interval-point-actual-20261231-v1'
INPUT_MANIFEST_SHA='a616009bfb436978ec398d45ef20d6f92aa16ec4d58722d1191844537b43c286'
SOURCE_MANIFEST_SHA='2cfad9fc476b2625c5a7e716aab94d4e2daf34b2e1c49777497b48f1e8834c20'
EXECUTABLES=('arithmetic','point','solver','parent_binding','adapter_binding','runner','operator','operator_helpers')
REQUIRED_BASE_SOURCES={'parent_binding','adapter_binding','arithmetic','point','solver','runner','operator','operator_helpers',
 'theory','api','core_controls_v1','core_receipt_v1','core_controls_v2','core_receipt_v2','core_union','parent_controls',
 'parent_receipt','adapter_controls','adapter_receipt','adapter_protocol','adapter_test','adapter_qualification_operator',
 'adapter_fixture','adapter_cli_stub','adapter_operator_derivation'}
QUALIFIED_ALIASES={'arithmetic':'interval_arithmetic.py','point':'interval_point_oracle.py','solver':'interval_solver.py',
 'parent_binding':'parent_point_binding.py','adapter_binding':'interval_actual_binding.py','runner':'interval_actual_runner.py',
 'operator':'interval_actual_operator.py','operator_helpers':'frozen_cleanup_helper.py','adapter_test':'test_interval_actual_binding.py',
 'adapter_qualification_operator':'boundary_qualification_operator.py','adapter_fixture':'synthetic_metadata.py',
 'adapter_cli_stub':'cli_stub.py','adapter_operator_derivation':'OPERATOR_DERIVATION_V1.json'}


def strict(raw):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError('duplicate metadata key')
            result[key]=value
        return result
    def invalid(_):raise ValueError('nonfinite metadata constant')
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)


def identity(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def encode(obj):return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def read(alias,ref,trace):
    trace['reads_attempted']+=1
    path=Path(ref['path']);size=ref['bytes']
    if not path.is_absolute() or path.is_symlink() or type(size) is not int or not 0<=size<=8388608:
        raise ValueError('bounded absolute non-symlink source required')
    with path.open('rb') as handle:raw=handle.read(size+1)
    trace['bytes_read']+=len(raw)
    observed=identity(raw);trace['read_ledger'].append(dict(alias=alias,**observed))
    if observed!={k:ref[k] for k in ('bytes','sha256')}:raise ValueError('frozen metadata identity mismatch: '+alias)
    trace['reads_completed']+=1
    return raw


def read_manifest(name,expected_sha,expected_bytes,trace):
    ref=dict(path=str(BASE/name),bytes=expected_bytes,sha256=expected_sha)
    return strict(read('manifest:'+name,ref,trace)),ref


def load_module(name,raw,path):
    module=types.ModuleType(name);module.__file__=path
    exec(compile(raw,path,'exec'),module.__dict__)
    return module


def write_once(path,raw):
    if path.exists():raise FileExistsError('freeze destination already exists: '+path.name)
    with path.open('xb') as handle:handle.write(raw)


def coefficient_stat(ref):
    path=Path(ref['path'])
    if path.is_symlink():raise ValueError('coefficient symlink')
    record=path.stat()
    if not stat.S_ISREG(record.st_mode) or record.st_size!=ref['bytes']:raise ValueError('coefficient availability/size differs')
    return dict(bytes=record.st_size,mtime_ns=record.st_mtime_ns,inode=record.st_ino,
                raw_sha256=ref['sha256'],hash_evidence='pinned-original byte-materialization record; no new NPZ read here')


def main():
    if len(sys.argv)!=2 or sys.argv[1] not in ('draft','finalize'):raise ValueError('expected draft or finalize')
    mode=sys.argv[1];start,cpu=time.monotonic(),time.process_time()
    trace=dict(reads_attempted=0,reads_completed=0,bytes_read=0,read_ledger=[],module_definitions_loaded=0,
               NPZ_byte_reads=0,NPZ_decodes=0,new_solver_calls=0,old_solver_calls=0,Gram_recomputations=0,model_forwards=0)
    report=dict(schema='hepta.interval-point.actual-freeze-checks.v1',mode=mode,status='starting',work=trace,
        read_count_scope='explicit frozen source/input-metadata/review snapshots; interpreter and package metadata I/O not enumerated')
    output=BASE.parent/'actual_v1'
    if output.exists():raise FileExistsError('actual output already exists; no replay')
    post=[];failure=None
    try:
        inputs_doc,input_ref=read_manifest('ACTUAL_INPUTS_V1.private.json',INPUT_MANIFEST_SHA,5386,trace)
        sources_doc,source_ref=read_manifest('ACTUAL_SOURCES_BASE_V1.private.json',SOURCE_MANIFEST_SHA,6859,trace)
        inputs,sources=inputs_doc['refs'],dict(sources_doc['refs'])
        if set(sources)!=REQUIRED_BASE_SOURCES or sources_doc['root_review_pending'] is not True:raise ValueError('base source roster')
        post.extend([('input_manifest',input_ref),('source_manifest',source_ref)])
        raw_sources={}
        for role,ref in sorted(sources.items()):
            raw_sources[role]=read('source:'+role,ref,trace);post.append(('source:'+role,ref))
        parent=load_module('frozen_parent_metadata',raw_sources['parent_binding'],sources['parent_binding']['path'])
        binding=load_module('frozen_interval_metadata',raw_sources['adapter_binding'],sources['adapter_binding']['path'])
        trace['module_definitions_loaded']=2
        if set(inputs)!=binding.INPUTS:raise ValueError('full twenty input roster')
        bw={};binding.source_gate(sources,bw);binding.profile_check(binding.NUMERIC,bw)
        proof_roles=('core_controls_v1','core_receipt_v1','core_controls_v2','core_receipt_v2','core_union',
                     'parent_controls','parent_receipt','adapter_controls','adapter_receipt')
        proofs={k:strict(raw_sources[k]) for k in proof_roles}
        binding.core_qualification(proofs,sources,bw);binding.adapter_qualification(proofs,sources,bw)
        protocol_qualification=strict(raw_sources['adapter_protocol'])
        for role,name in QUALIFIED_ALIASES.items():
            expected={k:sources[role][k] for k in ('bytes','sha256')}
            if protocol_qualification['sources'][name]!=expected:raise ValueError('all qualified source identities must agree')
            if proofs['adapter_controls']['source_before'][name]!=expected or proofs['adapter_receipt']['source_before'][name]!=expected:
                raise ValueError('qualified source snapshot linkage differs')
        if proofs['adapter_receipt']['nested_terminal_unknown'] is not False or proofs['adapter_controls']['nested_terminal_unknown'] is not False:
            raise ValueError('nested qualification terminal state unresolved')
        if not proofs['adapter_receipt']['whole_child_cost']['complete_child_cost_available']:
            raise ValueError('qualification tree cost incomplete')
        docs={}
        for role,ref in sorted(inputs.items()):
            if role=='coefficients':continue
            docs[role]=strict(read('input:'+role,ref,trace));post.append(('input:'+role,ref))
        coeff_before=coefficient_stat(inputs['coefficients']);report['coefficient_stat_before']=coeff_before
        pw={};bound=parent.bind({k:docs[k] for k in binding.OLD_INPUTS if k!='coefficients'},
                                {k:inputs[k] for k in binding.OLD_INPUTS},pw)
        reference=binding.exact_reference(bound,docs,inputs,bw)
        runtime=dict(python=sys.version.split()[0],numpy_distribution=importlib.metadata.version('numpy'),
                     implementation=sys.implementation.name,byteorder=sys.byteorder,radix=sys.float_info.radix,
                     mantissa_bits=sys.float_info.mant_dig)
        if runtime['python']!='3.12.16' or runtime['numpy_distribution']!='2.3.5':raise ValueError('qualified runtime version differs')
        for key in ('core_controls_v1','core_controls_v2'):
            if proofs[key]['numpy_version']!=runtime['numpy_distribution'] or not proofs[key]['python'].startswith(runtime['python']+' '):
                raise ValueError('existing core qualification runtime differs')
        review_path=BASE/'ROOT_ACTUAL_REVIEW_V1.json'
        if mode=='draft':
            review=dict(schema='hepta.interval-point.actual-root-review.v1',accepted_for_one_actual=False,
                request_id=REQUEST_ID,source_sha256={k:sources[k]['sha256'] for k in EXECUTABLES},
                input_identities={k:{j:v[j] for j in ('bytes','sha256')} for k,v in sorted(inputs.items())},
                numeric_profile=binding.NUMERIC,runtime_required=runtime,
                review_status='pending root completion; false is deliberate and cannot authorize execution')
            write_once(review_path,encode(review))
        trace['reads_attempted']+=1
        with review_path.open('rb') as handle:review_raw=handle.read(262145)
        trace['bytes_read']+=len(review_raw)
        trace['read_ledger'].append(dict(alias='source:root_review',**identity(review_raw)))
        if len(review_raw)>262144:raise ValueError('root review byte cap')
        trace['reads_completed']+=1
        review=strict(review_raw);review_ref=dict(path=str(review_path),**identity(review_raw))
        if mode=='finalize':binding.root_review(review,sources,inputs,binding.NUMERIC,REQUEST_ID,bw)
        elif review['accepted_for_one_actual'] is not False:raise ValueError('draft requires pending root review')
        sources['root_review']=review_ref;post.append(('source:root_review',review_ref))
        payload,context=binding.make_context(bound,inputs,sources,binding.NUMERIC,reference,bw)
        report.update(runtime=runtime,input_count=len(inputs),source_count=len(sources),parent_id=bound['parent_id'],
            ten_artifact_sha256=bound['artifact_sha256'],parent_context=bound['context'],interval_context=context,
            parent_binding_work=pw,interval_binding_work=bw,
            new_qualification_count=proofs['adapter_controls']['counts'],review_accepted=review['accepted_for_one_actual'],
            exact_reference_use='overlap only; no old solver call and no bound tightening')
        for alias,ref in post:read('post:'+alias,ref,trace)
        coeff_after=coefficient_stat(inputs['coefficients']);report['coefficient_stat_after']=coeff_after
        if coeff_after!=coeff_before:raise ValueError('coefficient stat changed during preparation')
        suffix='DRAFT' if mode=='draft' else 'V1'
        protocol_path=BASE/('ACTUAL_PROTOCOL_'+suffix+'.private.json')
        protocol=dict(schema='hepta.interval-point.actual-protocol.v1',request_id=REQUEST_ID,profile=binding.PROFILE,
            numeric_profile=binding.NUMERIC,sources=sources,inputs=inputs,expected_interval_context=context,
            automatic_science_retry=False,maximum_new_interval_solver_calls=1,NPZ_array_decode_roster=['w'],
            expected_model_forwards=0,expected_old_solver_calls=0,expected_Gram_recomputations=0,
            initial_distribution_scope='logical serialization measured in core preparation; physical network unmeasured',
            root_review_accepted=review['accepted_for_one_actual'])
        protocol_raw=encode(protocol);write_once(protocol_path,protocol_raw)
        request=dict(request_id=REQUEST_ID,protocol_path=str(protocol_path),protocol_bytes=len(protocol_raw),
                     protocol_sha256=hashlib.sha256(protocol_raw).hexdigest(),output_directory=str(output))
        request_path=BASE/('ACTUAL_REQUEST_'+suffix+'.private.json');request_raw=encode(request);write_once(request_path,request_raw)
        write_once(BASE/('ACTUAL_CONTEXT_'+suffix+'.private.json'),encode(payload))
        write_once(BASE/('ACTUAL_SOURCES_'+suffix+'.private.json'),encode(dict(schema='hepta.interval-point.actual-sources.v1',refs=sources)))
        report.update(status='prepared_pending_root_review' if mode=='draft' else 'frozen_ready_for_one_root_actual',
            sources_and_metadata_unchanged=True,protocol_identity=identity(protocol_raw),request_identity=identity(request_raw),
            protocol_path=str(protocol_path),request_path=str(request_path),output_directory=str(output))
    except BaseException as error:
        failure=error;report.update(status='failed',error_type=type(error).__name__,error=str(error))
    finally:
        report['preparation_cost']=dict(wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            scope='metadata-only freeze main, not the later actual solve')
        raw=encode(report)
        try:write_once(BASE/('FREEZE_CHECKS_'+('DRAFT' if mode=='draft' else 'V1')+'.private.json'),raw)
        except BaseException as error:
            report['report_write_error']=type(error).__name__;print(json.dumps(report,sort_keys=True),flush=True)
            if failure is None:failure=error
    print(json.dumps(dict(status=report['status'],mode=mode,work={k:v for k,v in trace.items() if k!='read_ledger'},
                         context=report.get('interval_context'),protocol=report.get('protocol_identity'),
                         request=report.get('request_identity'),preparation_cost=report['preparation_cost']),sort_keys=True))
    if failure is not None:raise failure


if __name__=='__main__':main()
