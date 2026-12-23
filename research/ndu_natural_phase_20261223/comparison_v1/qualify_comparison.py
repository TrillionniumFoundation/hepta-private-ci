"""Prospective stdlib synthetic comparison qualification; no real bank/outcomes."""
import argparse
from copy import deepcopy
from fractions import Fraction as F
import json
import math
import os
from pathlib import Path
import struct
import sys
import tempfile
import time
import traceback

import comparison_inputs as inp
import comparison_artifacts as artifacts
import compare

ROOT=Path(__file__).resolve().parent
READER=ROOT.parent/'audit_v1'
sys.path.insert(0,str(READER))
import audit_batches
import audit_state
import qualify_batches


def rejected(function):
    try:
        function()
    except (ValueError,KeyError,OSError):
        return
    raise AssertionError('Malformed synthetic comparison evidence accepted')


def record_file(root, name, value):
    raw=value if type(value) is bytes else inp.canonical(value)
    path=root/name
    compare.write_new(path,raw)
    return dict(path=str(path),bytes=len(raw),sha256=inp.sha(raw))


def synthetic_freeze(protocol_sha):
    digest=lambda name:inp.sha(name.encode('ascii'))
    pilot={key:digest(key) for key in ('audit_sha256','artifact_sha256','initial_base_sha256','initial_phase_sha256')}
    plans={}
    for arm in inp.ARMS:
        plans[arm]=dict(request_id='SYNTHETIC_ONLY:'+arm,
            **{key:digest(key if key in ('core_manifest_sha256','bank_transport_sha256','qualified_environment_sha256')
                          else arm+key) for key in ('config_sha256','build_receipt_sha256','entry_sha256',
                          'core_manifest_sha256','private_input_manifest_sha256','bank_transport_sha256',
                          'qualified_environment_sha256')},
            expected_initial_sha256=pilot['initial_base_sha256'] if arm=='plain' else pilot['initial_phase_sha256'],
            expected_base_sha256=pilot['initial_base_sha256'],
            runtime_pointer_maps=dict(request=dict(request_id='/result/request_id',job_id='/result/adapter_job_id'),
                dispatch=dict(inp.DISPATCH_MAPPING),
                terminal={key:('/'+key if key in ('job_id','payload_sha256','endpoint','kernel_id','session_id')
                                  else '/cloud_receipt/'+{'execution_stopped':'cloud_execution_stopped',
                                      'process_group_alive':'cloud_process_group_alive'}.get(key,key))
                          for key in inp.TERMINAL_FIELDS}))
    return dict(schema='natural-phase-three-arm-request-freeze-v2',status='frozen-before-three-training-dispatches',
        protocol_sha256=protocol_sha,reader_manifest_sha256=inp.READER_SHA,core_snapshot_sha256=inp.CORE_SHA,
        bank_manifest_sha256=inp.BANK_SHA,whole_bank_identity_sha256=inp.BANK_IDENTITY,
        declaration=dict(recorded_utc='2026-12-23T00:00:00Z',all_three_requests_unexecuted=True,
            natural_evaluation_results_unseen=True,no_result_based_request_adaptation=True),pilot=pilot,arms=plans)


def checkpoint(arm):
    raw,rows,offset=[],[],0
    for index,(name,shape) in enumerate(audit_state.shapes(arm)):
        part=struct.pack('<f',(index+1)/128)*math.prod(shape)
        rows.append(dict(name=name,shape=list(shape),offset=offset,bytes=len(part),
                         requires_grad=not name.startswith('phase.') or arm=='phase_trainable'))
        raw.append(part); offset+=len(part)
    raw=b''.join(raw)
    layout=dict(schema='natural-phase-complete-f32-checkpoint-v1',arm=arm,layout=rows,
        parameters=len(raw)//4,active_parameters=audit_state.count(audit_state.shapes(arm,active=True)),
        original_initial_fusion=audit_state.FUSION,sha256=inp.sha(raw))
    if arm!='plain':
        layout['phase']=dict(steps=4,held_U_0=[[0.0]]*4,center=-0.2,scale=0.1,
            signature_repr='SYNTHETIC_ONLY_NO_ENGINE',internal_dtype='binary64',
            parameter_dtype='F32LE',train_body=arm=='phase_trainable')
    return raw,layout


def adjusted_checkpoint(original, position):
    raw,layout=original
    changed=raw[:position]+struct.pack('<f',0.5)+raw[position+4:]
    layout=deepcopy(layout); layout['sha256']=inp.sha(changed)
    return changed,layout


def batch_fixture():
    files,packets,_atoms,_interval=qualify_batches.build_fixture()
    files={name.replace('synthetic/','eval_initial/',1):raw for name,raw in files.items()}
    saved=audit_batches.verify_batch(files.__getitem__,'eval_initial',packets)
    saved['original_endpoints']={key:artifacts.pair(value) for key,value in saved['original_endpoints'].items()}
    class MemoryBundle:
        def read(self,name,cap):
            raw=files[name]
            assert len(raw)<=cap
            return raw
    return files,saved,MemoryBundle()


def arm_fixture(batch):
    arms={}
    for index,arm in enumerate(inp.ARMS):
        batches={}
        for prefix in artifacts.PREFIXES:
            value=deepcopy(batch); value['prefix']=prefix
            if not prefix.startswith('eval_'):
                value['context_indices']=list(range(8,16))
                value['cohort']=[dict(index=i+8,target_sha256=row['target_sha256']) for i,row in enumerate(value['cohort'])]
            batches[prefix]=value
        arms[arm]=dict(batches=batches,qualified_environment={'synthetic':'same'},
            request_binding=dict(native_identity=dict(job_id='SYNTHETIC_JOB_'+str(index))))
    return arms


def checks(records, directory):
    def passed(name):
        records.append(dict(case=name,passed=True))
    protocol_raw=(ROOT/'PROTOCOL.json').read_bytes()
    protocol=inp.parse(protocol_raw); protocol_sha=inp.sha(protocol_raw)
    source_inputs=inp.Inputs()
    admitted,_closure,original_sources=compare.admit_sources(source_inputs,ROOT,inp.sha((ROOT/'SOURCE_MANIFEST.json').read_bytes()))
    source_inputs.postcheck()
    assert admitted==protocol and len(original_sources)==11
    passed('exact_candidate_and_frozen_eleven_reader_source_admission')
    for raw in (b'{"a":1,"a":2}',b'{"a":1e999}',b'{"a":NaN}'):
        rejected(lambda:inp.parse(raw))
    passed('duplicate_and_nonfinite_JSON_rejected')
    plan=synthetic_freeze(protocol_sha)
    assert inp.validate_freeze(plan,protocol_sha)==plan
    passed('complete_pre_dispatch_three_request_freeze')
    changed=deepcopy(plan); changed['schema']='natural-phase-three-arm-request-freeze-v1'
    rejected(lambda:inp.validate_freeze(changed,protocol_sha))
    changed=deepcopy(plan); changed['arms']['plain']['runtime_pointer_maps']['request']['dispatch_utc']='/result/created_at'
    rejected(lambda:inp.validate_freeze(changed,protocol_sha))
    passed('old_freeze_and_request_plan_time_as_dispatch_rejected')
    for key,value in (('record','request_record'),('pointer','/created_at'),('encoding','utc-string')):
        changed=deepcopy(plan); changed['arms']['plain']['runtime_pointer_maps']['dispatch'][key]=value
        rejected(lambda:inp.validate_freeze(changed,protocol_sha))
    changed=deepcopy(plan); changed['arms']['plain']['runtime_pointer_maps']['dispatch']['fallback']='/created_at'
    rejected(lambda:inp.validate_freeze(changed,protocol_sha))
    passed('dispatch_mapping_exact_native_record_pointer_and_encoding')
    assert inp.utc_seconds('1970-01-01T00:00:00.000001Z')==F(1,1000000)
    assert inp.utc_seconds('1969-12-31T23:59:59.999999Z')==F(-1,1000000)
    assert inp.utc_seconds('2026-12-23T00:00:00Z')==F(1797984000)
    passed('freeze_UTC_microseconds_are_exact_without_float_timestamp')
    assert inp.dispatch_seconds(1)==F(1) and inp.dispatch_seconds(0.1)==F(*0.1.as_integer_ratio())
    assert inp.dispatch_seconds(0.1)!=F(1,10)
    assert inp.dispatch_seconds(math.nextafter(1.0,math.inf))>F(1)
    assert inp.dispatch_seconds(math.nextafter(1.0,-math.inf))<F(1)
    passed('parsed_JSON_integer_and_binary64_dispatch_ratio_no_extra_rounding')
    for bad in (True,False,None,'1797984001','2026-12-23T00:00:01Z',math.inf,-math.inf,math.nan,[],{}):
        rejected(lambda:inp.dispatch_seconds(bad))
    passed('non_numeric_bool_string_or_nonfinite_dispatch_rejected')
    for field in ('all_three_requests_unexecuted','natural_evaluation_results_unseen','no_result_based_request_adaptation'):
        changed=deepcopy(plan); changed['declaration'][field]=False
        rejected(lambda:inp.validate_freeze(changed,protocol_sha))
    passed('no_post_evaluation_or_adaptive_freeze')
    changed=deepcopy(plan); del changed['arms']['plain']
    rejected(lambda:inp.validate_freeze(changed,protocol_sha))
    changed=deepcopy(plan); changed['arms']['plain']['request_id']=changed['arms']['phase_fixed']['request_id']
    rejected(lambda:inp.validate_freeze(changed,protocol_sha))
    changed=deepcopy(plan); changed['arms']['plain']['expected_initial_sha256']='0'*64
    rejected(lambda:inp.validate_freeze(changed,protocol_sha))
    passed('missing_duplicated_request_or_unsealed_initialization_rejected')
    identity=dict(job_id='SYNTHETIC_JOB',payload_sha256=inp.sha(b'payload'),endpoint='SYNTHETIC',kernel_id='k',session_id='s')
    request=dict(result=dict(request_id=plan['arms']['plain']['request_id'],adapter_job_id=identity['job_id'],
        created_at='2026-12-22T00:00:00+00:00'))
    terminal=dict(**identity,dispatched_at=1797984001.0,
        cloud_receipt=dict(state='succeeded',exit_code=0,cloud_execution_stopped=True,cloud_process_group_alive=False))
    original=dict(request_record=record_file(directory,'request.json',request),terminal_record=record_file(directory,'terminal.json',terminal))
    checked=inp.Inputs()
    binding=inp.runtime_binding(checked,original,plan['arms']['plain'],plan['declaration']['recorded_utc'],identity)
    checked.postcheck()
    assert binding['absence_of_unrecorded_earlier_evaluation_independently_proven'] is False
    assert binding['recorded_dispatch_seconds_exact_ratio']==['1797984001','1']
    assert binding['recorded_freeze_seconds_exact_ratio']==['1797984000','1']
    assert binding['recorded_dispatch_unix_seconds']==terminal['dispatched_at']
    passed('original_runtime_pointer_maps_bind_job_and_explicit_chronology_scope')
    equal=inp.runtime_binding(inp.Inputs(),original,plan['arms']['plain'],'2026-12-23T00:00:01Z',identity)
    assert equal['recorded_dispatch_seconds_exact_ratio']==equal['recorded_freeze_seconds_exact_ratio']
    rejected(lambda:inp.runtime_binding(inp.Inputs(),original,plan['arms']['plain'],'2026-12-23T00:00:01.000001Z',identity))
    passed('equal_dispatch_boundary_passes_and_one_microsecond_late_freeze_rejects')
    for index,value in enumerate((True,'1797984001',None)):
        changed_terminal=dict(terminal,dispatched_at=value)
        changed_original=dict(original,terminal_record=record_file(directory,'dispatch-type-'+str(index)+'.json',changed_terminal))
        rejected(lambda:inp.runtime_binding(inp.Inputs(),changed_original,plan['arms']['plain'],plan['declaration']['recorded_utc'],identity))
    passed('actual_binding_rejects_typed_dispatch_substitution')
    rejected(lambda:inp.runtime_binding(inp.Inputs(),original,plan['arms']['plain'],'2026-12-23T00:00:02Z',identity))
    changed=dict(identity,job_id='OTHER')
    rejected(lambda:inp.runtime_binding(inp.Inputs(),original,plan['arms']['plain'],plan['declaration']['recorded_utc'],changed))
    changed=deepcopy(plan['arms']['plain']); changed['runtime_pointer_maps']['terminal']['job_id']='/kernel_id'
    rejected(lambda:inp.runtime_binding(inp.Inputs(),original,changed,plan['declaration']['recorded_utc'],identity))
    passed('early_dispatch_wrong_native_job_or_wrong_receipt_field_rejected')
    changed=deepcopy(original); changed['request_record']['sha256']='0'*64
    rejected(lambda:inp.runtime_binding(inp.Inputs(),changed,plan['arms']['plain'],plan['declaration']['recorded_utc'],identity))
    symlink=directory/'symlink.json'; symlink.symlink_to(Path(original['request_record']['path']))
    rejected(lambda:inp.Inputs().descriptor(symlink,original['request_record']['sha256'],65536))
    passed('original_input_digest_and_symlink_rejection')
    rawfiles,saved,bundle=batch_fixture()
    batch=artifacts.collect_batch(bundle,saved,'eval_initial','phase_fixed')
    assert batch['exact_expectations']['G']==['11','16'] and batch['exact_expectations']['fee']==['1069','4096']
    assert batch['terminal_depth_probabilities']==[['3','16'],['39','256'],['169','256']]
    assert batch['root_STOP_probability']==['3','16'] and batch['any_STOP_probability']==['87','256']
    passed('actual_independent_eight_tree_interface_exact_quality_fee_depth_STOP')
    changed=deepcopy(saved); changed['tree_json_identities'][0]['sha256']='0'*64
    rejected(lambda:artifacts.collect_batch(bundle,changed,'eval_initial','phase_fixed'))
    changed=deepcopy(saved); changed['exact_expectations']['G']=['1','1']
    rejected(lambda:artifacts.collect_batch(bundle,changed,'eval_initial','phase_fixed'))
    passed('rebound_tree_and_summary_identity_required')
    arms=arm_fixture(batch); initial={arm:checkpoint(arm) for arm in inp.ARMS}
    controls=compare.cross_arm_controls(arms,initial)
    assert controls['initial_checkpoint_words']['base_words_equal'] and controls['controlled_initial_phase_law_qualification']
    passed('full_827123_base_plus_24_phase_initial_words_and_sixteen_phase_laws')
    changed=deepcopy(arms); changed['phase_trainable']['batches']['eval_initial']['tree_identities'][0]['sha256']='0'*64
    status=compare.cross_arm_controls(changed,initial)
    assert not status['controlled_initial_phase_law_qualification'] and len(changed)==3
    passed('initial_phase_law_mismatch_flags_without_dropping_or_reselection')
    changed=deepcopy(arms); changed['plain']['batches']['eval_final']['cohort'][0]['target_sha256'][0]='0'*64
    rejected(lambda:compare.cross_arm_controls(changed,initial))
    changed=deepcopy(arms); changed['phase_fixed']['request_binding']=deepcopy(changed['plain']['request_binding'])
    rejected(lambda:compare.cross_arm_controls(changed,initial))
    passed('cohort_target_mismatch_or_duplicated_native_job_rejected')
    changed=dict(initial); changed['plain']=adjusted_checkpoint(changed['plain'],0)
    rejected(lambda:compare.cross_arm_controls(arms,changed))
    changed=dict(initial); changed['phase_trainable']=adjusted_checkpoint(changed['phase_trainable'],4*827123)
    rejected(lambda:compare.cross_arm_controls(arms,changed))
    passed('base_or_phase_initial_word_difference_rejected')
    error=F(1,1 << 32)
    for index,arm in enumerate(inp.ARMS):
        for prefix in ('eval_initial','eval_final'):
            center=F(index,16)+(F(1,32) if prefix=='eval_final' else 0)
            arms[arm]['batches'][prefix]['original_CE']={side:artifacts.pair(center) for side in ('lower','upper')}
    results=[compare.difference(spec,arms,error) for spec in protocol['fixed_comparisons']]
    expected=[F(1,8),F(1,16),F(1,16),F(1,32),F(1,32),F(1,32)]
    assert [value['role'] for value in results]==['secondary','primary','secondary','within_arm','within_arm','within_arm']
    for value,center in zip(results,expected):
        assert value['unquantized_CE_difference_interval']==dict(lower=artifacts.pair(center-error),upper=artifacts.pair(center+error))
        assert value['classification']=='strictly_positive'
    assert len(compare.csv_bytes(dict(comparisons=results)).decode().splitlines())==7
    passed('all_six_fixed_orientations_exact_two_policy_enclosures_and_CSV')
    spec=protocol['fixed_comparisons'][0]
    left=arms['phase_trainable']['batches']['eval_final']; right=arms['plain']['batches']['eval_final']
    right['original_CE']={side:['0','1'] for side in ('lower','upper')}
    for center,wanted in ((error,'zero_in_enclosure'),(-error,'zero_in_enclosure'),(2*error,'strictly_positive'),(-2*error,'strictly_negative')):
        left['original_CE']={side:artifacts.pair(center) for side in ('lower','upper')}
        assert compare.difference(spec,arms,error)['classification']==wanted
    passed('strict_zero_boundary_both_signs_no_result_dependent_margin')
    left['exact_expectations']['fee']=artifacts.pair(artifacts.rational(right['exact_expectations']['fee'])-F(1,64))
    left['exact_expectations']['reward']=artifacts.pair(artifacts.rational(right['exact_expectations']['reward'])+F(1,64))
    left['original_CE']={side:['1','64'] for side in ('lower','upper')}
    value=compare.difference(spec,arms,error)
    assert value['classification']=='strictly_positive'
    assert value['exact_expectation_differences']['G']==['0','1']
    assert value['exact_expectation_differences']['fee']==['-1','64']
    assert value['exact_modal_quality_differences']==[['0','1']]*4
    assert value['positive_CE_is_by_itself_content_quality_improvement'] is False
    passed('unchanged_content_and_lower_fee_are_reported_as_distinct_quantities')
    signed_zero=struct.pack('<f',0.0),struct.pack('<f',-0.0)
    assert artifacts.word_changes(*signed_zero)==1 and artifacts.word_changes(b'',b'')==0
    passed('word_changes_count_signed_zero_and_plain_empty_phase')
    path=compare.prepare_output(directory/'private_output')
    assert path.stat().st_mode & 0o777==0o700
    rejected(lambda:compare.prepare_output(path))
    parent_link=directory/'linked_parent'; parent_link.symlink_to(path,target_is_directory=True)
    rejected(lambda:compare.prepare_output(parent_link/'new'))
    compare.write_new(path/'one.txt',b'original')
    rejected(lambda:compare.write_new(path/'one.txt',b'replacement'))
    assert (path/'one.txt').read_bytes()==b'original' and (path/'one.txt').stat().st_mode & 0o777==0o600
    passed('private_create_only_outputs_and_parent_symlink_rejection')


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(); output=compare.prepare_output(args.output)
    names=list(inp.SOURCES|{'qualify_comparison.py'})
    files={name:dict(bytes=len((ROOT/name).read_bytes()),sha256=inp.sha((ROOT/name).read_bytes())) for name in sorted(names)}
    helpers=('audit_batches.py','audit_state.py','audit_bundle.py','audit_codec.py','audit_tree.py','audit_interval.py',
             'qualify_batches.py','qualify_codec_tree.py')
    observed={name:dict(bytes=len((READER/name).read_bytes()),sha256=inp.sha((READER/name).read_bytes())) for name in helpers}
    started,records=time.monotonic(),[]
    report=dict(schema='natural-three-arm-comparison-synthetic-qualification-v2',passed=False,
        candidate_sources=files,independent_stdlib_fixture_sources=observed,
        real_bank_or_natural_outcomes_read=False,ML_or_producer_imported=False,
        complete_original_archive_integration_executed=False,
        scope='Actual comparison arithmetic, input identities, full F32 initial-state checks and synthetic audited media-tree interfaces; no native runtime or neural execution.')
    try:
        with tempfile.TemporaryDirectory(prefix='natural-comparison-synthetic-') as name:
            checks(records,Path(name))
        assert all(inp.sha((ROOT/name).read_bytes())==item['sha256'] for name,item in files.items())
        assert all(inp.sha((READER/name).read_bytes())==item['sha256'] for name,item in observed.items())
        report['passed']=True
    except BaseException as error:
        full=''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format())
        compare.write_new(output/'FAILURE_TRACEBACK.txt',full.encode('utf-8'))
        report.update(failure_type=type(error).__name__,failure=str(error))
    report.update(checks=records,checks_completed=len(records),wall_seconds=time.monotonic()-started)
    compare.write_new(output/'QUALIFICATION.json',inp.canonical(report))
    print(json.dumps(dict(passed=report['passed'],checks_completed=len(records),wall_seconds=report['wall_seconds']),sort_keys=True))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
