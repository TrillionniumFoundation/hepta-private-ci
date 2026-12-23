"""Synthetic functional qualification; no model, natural bank or real result."""
import argparse
from copy import deepcopy
from dataclasses import fields, replace
from fractions import Fraction as F
import json
import os
from pathlib import Path
import struct
import sys
import time
import traceback

import natural_tree_adapter as adapter
import typed_law as typed

ROOT=Path(__file__).resolve().parent
READER=ROOT.parent/'ndu_natural_phase_20261223'/'audit_v1'
sys.path.insert(0,str(READER))
import audit_batches
import qualify_batches


def rejected(function):
    try:
        function()
    except (ValueError,KeyError,TypeError):
        return
    raise AssertionError('Malformed synthetic model-law contract accepted')


def fixture():
    files,packets,_atoms,_interval=qualify_batches.build_fixture()
    batch=audit_batches.verify_batch(files.__getitem__,'synthetic',packets)
    batch['original_endpoints']={key:typed.record(value) for key,value in batch['original_endpoints'].items()}
    checkpoints=[dict(whole_sha256=typed.sha(('SYNTHETIC_CHECKPOINT_'+str(i)).encode())) for i in range(5)]
    prefixes=('train_initial','round_01/actual','round_02/actual','round_03/actual','round_04/actual','eval_initial','eval_final')
    batches=[]
    for prefix in prefixes:
        row=deepcopy(batch);row['prefix']=prefix
        row['context_indices']=list(range(8)) if prefix.startswith('eval_') else list(range(8,16))
        batches.append(row)
    audit=dict(schema='natural-phase-independent-complete-artifact-audit-v1',passed=True,
        source_manifest_sha256=adapter.READER_SHA,actual_model_training_or_reexecution=False,
        original_bytes_modified=False,private_originals_and_audit=True,
        original_archive_sha256=typed.sha(b'SYNTHETIC_ARCHIVE_IDENTITY_NO_REAL_ARCHIVE'),
        source_binding=dict(entry_sha256=typed.sha(b'SYNTHETIC_GENERATOR_IDENTITY_NO_MODEL'),
                            scientific_core_files=21,scientific_core_bytes=182756),
        execution_record_binding=dict(passed=True,whole_bank_files=295,whole_bank_identity_sha256=adapter.BANK_IDENTITY),
        schedule=dict(mode='train',arm='phase_trainable',batches=batches,checkpoints=checkpoints,
                      final_checkpoint_sha256=checkpoints[4]['whole_sha256']),
        synthetic_functional_fixture=True,
        mocked_scope='Archive/checkpoint/runtime provenance wrapper; only the selected synthetic media batch was actually audited.')
    raw=typed.canonical(audit)
    laws=tuple(adapter.from_audited_tree(raw,typed.sha(raw),files['synthetic/tree_%02d.json'%i],
                    'eval_initial',i,checkpoints[0]['whole_sha256']) for i in range(8))
    return files,raw,audit,laws


def checks(records):
    def passed(name):
        records.append(dict(case=name,passed=True))
    files,audit_raw,audit,laws=fixture()
    for index,law in enumerate(laws):
        checked=adapter.validate_law(law)
        assert checked['conditional_action_laws']==45 and checked['conditional_atoms']==81
        terminal=adapter.flatten(law)
        original=json.loads(files['synthetic/tree_%02d.json'%index])['leaves']
        assert [(row['model_mass'].units,row['net_reward_q32_raw'],list(row['original_path']),list(row['output_payload_ids']))
                for row in terminal]==[(row['count'],row['reward_q32_raw'],row['path'],row['payload_ids']) for row in original]
        assert sum(row['model_mass'].fraction() for row in terminal)==1
    passed('eight_actual_synthetic_trees_45laws_81branches_73leaves_exact_mass_reward_paths_output_slots')
    law=laws[0]
    restored=bytes.fromhex(law.to_record()['source_and_typed_law']['original_tree_bytes']['exact_bytes_hex'])
    assert restored==files['synthetic/tree_00.json']
    assert law.to_record()['empirical_observation_count'] is None
    assert not law.to_record()['statistical_independence_claimed']
    assert len(adapter.flatten(law))==73
    passed('lossless_source_bytes_and_no_1024_pseudo_observation_expansion')
    groups=adapter.verify_public_groups(laws)
    assert len(groups)==5 and sum(len(g['occurrence_ids']) for g in groups)==72
    assert laws[0].source.target_sha256!=laws[4].source.target_sha256
    assert laws[0].states[0].actor_observation==laws[4].states[0].actor_observation
    assert {f.name for f in fields(typed.ActorObservation)}=={
        'original_public_history_sha256','state_f32','mask_f32','remaining_refines','visible_emissions'}
    passed('context_target_and_hidden_sign_are_absent_from_shared_actor_observations')
    newer=adapter.from_audited_tree(audit_raw,typed.sha(audit_raw),files['synthetic/tree_00.json'],
                                  'eval_final',0,audit['schedule']['final_checkpoint_sha256'])
    assert newer.model_scope!=law.model_scope and len(adapter.verify_public_groups((law,newer)))==10
    passed('same_history_under_different_checkpoint_scopes_is_not_merged')
    values=tuple((state.occurrence_id,0.0) for state in law.states)
    target=typed.FrozenContinuation(law.law_digest,typed.REWARD_CONTRACT_SHA,1.0,values)
    table=adapter.bellman_inputs(law,law.root_state_id,target)
    assert tuple(row['action'] for row in table['actions'])==tuple(a.value for a in typed.ACTIONS)
    assert [len(row['atoms']) for row in table['actions']]==[2,2,2,2,1]
    assert not table['numerical_backup_executed'] and table['free_per_occurrence_argmax_is_only_a_relaxation']
    rejected(lambda:adapter.bellman_inputs(law,law.root_state_id,target,typed.ACTIONS[:-1]))
    rejected(lambda:law.predict(law.root_state_id,'unknown_action'))
    rejected(lambda:law.predict('unknown_state',typed.Action.STOP))
    rejected(lambda:law.predict(law.states[9].occurrence_id,typed.Action.STOP))
    passed('complete_Bellman_input_table_unknown_missing_actions_and_terminal_query_rejection')
    required=law.predict(law.root_state_id,typed.Action.REFINE_TEXT).atoms[0].successor_id
    missing=replace(target,entries=tuple(row for row in values if row[0]!=required))
    rejected(lambda:adapter.bellman_inputs(law,law.root_state_id,missing))
    extra=replace(target,entries=values[:-1]+(('unknown_state',0.0),))
    rejected(lambda:adapter.bellman_inputs(law,law.root_state_id,extra))
    wrong=replace(target,law_digest=typed.sha(b'OTHER_FROZEN_LAW'))
    rejected(lambda:adapter.bellman_inputs(law,law.root_state_id,wrong))
    rejected(lambda:adapter.bellman_inputs(law,law.root_state_id,replace(target,eta=2.0)))
    passed('missing_successor_unknown_continuation_wrong_law_and_wrong_eta_rejected')
    stop=law.predict(law.root_state_id,typed.Action.STOP).atoms[0]
    repeated=replace(target,entries=tuple((key,0.25 if key==stop.successor_id else value) for key,value in values))
    rejected(lambda:adapter.bellman_inputs(law,law.root_state_id,repeated))
    rejected(lambda:replace(stop,net_reward_exact=stop.net_reward_exact-stop.terminal_full_fee))
    assert law.state(stop.successor_id).remaining_refines==2
    child=law.predict(law.root_state_id,typed.Action.REFINE_TEXT).atoms[0].successor_id
    assert law.state(law.predict(child,typed.Action.STOP).atoms[0].successor_id).remaining_refines==1
    assert law.state(law.predict(child,typed.Action.REFINE_TEXT).atoms[0].successor_id).remaining_refines==0
    passed('terminal_reward_once_no_double_fee_and_STOP_preserves_actual_unspent_budget')
    first=law.action_laws[0]
    switched=replace(first,atoms=(replace(first.atoms[0],successor_id=first.atoms[1].successor_id),
                                 replace(first.atoms[1],successor_id=first.atoms[0].successor_id)))
    broken=replace(law,action_laws=(switched,)+law.action_laws[1:])
    rejected(lambda:adapter.flatten(broken))
    rejected(lambda:adapter.validate_law(broken))
    rejected(lambda:replace(law,action_laws=law.action_laws[:-1]))
    passed('paired_successor_innovation_path_and_complete_action_coverage_preserved')
    observation=law.states[0].actor_observation
    rejected(lambda:replace(law,states=list(law.states)))
    rejected(lambda:replace(first,atoms=list(first.atoms)))
    rejected(lambda:replace(observation,state_f32=bytearray(observation.state_f32)))
    rejected(lambda:replace(observation,visible_emissions=[]))
    rejected(lambda:replace(observation,mask_f32=struct.pack('<4f',float('nan'),1,1,1)))
    visible=law.states[1].visible_emissions[0]
    rejected(lambda:replace(visible,feedback_f64=struct.pack('<16d',*([float('inf')]*16))))
    rejected(lambda:replace(target,entries=list(values)))
    rejected(lambda:replace(target,eta=float('inf')))
    passed('frozen_outer_types_reject_inner_lists_bytearrays_and_nonfinite_words')
    changed_observation=replace(observation,state_f32=struct.pack('<16f',*([0.5]*16)))
    changed_state=replace(law.states[0],actor_observation=changed_observation)
    changed_law=replace(law,states=(changed_state,)+law.states[1:])
    rejected(lambda:adapter.verify_public_groups((law,changed_law)))
    rejected(lambda:adapter.validate_law(changed_law))
    passed('same_original_public_key_cannot_hide_a_different_actor_observation')
    assert typed.EnumeratedMass(1,3).fraction()==F(1,3)
    for mass in ((0,3),(4,3),(1,1025),(True,2)):
        rejected(lambda:typed.EnumeratedMass(*mass))
    passed('general_exact_integer_ratios_include_one_third_with_explicit_single_tree_cap')
    checkpoint=audit['schedule']['checkpoints'][0]['whole_sha256']
    rejected(lambda:adapter.from_audited_tree(audit_raw,'0'*64,files['synthetic/tree_00.json'],'eval_initial',0,checkpoint))
    rejected(lambda:adapter.from_audited_tree(audit_raw,typed.sha(audit_raw),files['synthetic/tree_00.json']+b'\n','eval_initial',0,checkpoint))
    rejected(lambda:adapter.from_audited_tree(audit_raw,typed.sha(audit_raw),files['synthetic/tree_00.json'],'eval_initial',0,'0'*64))
    passed('external_audit_original_tree_and_selected_model_checkpoint_pins_required')


def write_new(path, raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write(raw)


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(); output=args.output.absolute()
    typed.need(output.resolve()==output and not output.exists(),'New canonical qualification output directory')
    output.mkdir(mode=0o700)
    names=('typed_law.py','natural_tree_adapter.py','qualify_model_law.py','PROTOCOL.json')
    sources={name:dict(bytes=len((ROOT/name).read_bytes()),sha256=typed.sha((ROOT/name).read_bytes())) for name in names}
    helper_names=('audit_batches.py','audit_tree.py','audit_codec.py','audit_interval.py','qualify_batches.py','qualify_codec_tree.py')
    helpers={name:dict(bytes=len((READER/name).read_bytes()),sha256=typed.sha((READER/name).read_bytes())) for name in helper_names}
    started,checks_done=time.monotonic(),[]
    result=dict(schema='natural-enumerated-model-law-synthetic-qualification-v1',passed=False,
        sources=sources,fixture_reader_sources=helpers,real_natural_bank_or_results_read=False,
        producer_or_ML_imported=False,neural_or_Rust_consumer_executed=False,
        archive_and_checkpoint_provenance_wrapper_mocked=True,actual_synthetic_media_tree_audit_executed=True)
    try:
        checks(checks_done)
        assert all(typed.sha((ROOT/name).read_bytes())==row['sha256'] for name,row in sources.items())
        assert all(typed.sha((READER/name).read_bytes())==row['sha256'] for name,row in helpers.items())
        result['passed']=True
    except BaseException as error:
        full=''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format())
        write_new(output/'FAILURE_TRACEBACK.txt',full.encode('utf-8'))
        result.update(failure_type=type(error).__name__,failure=str(error))
    result.update(checks=checks_done,checks_completed=len(checks_done),wall_seconds=time.monotonic()-started)
    write_new(output/'QUALIFICATION.json',typed.canonical(result))
    print(json.dumps(dict(passed=result['passed'],checks_completed=len(checks_done),wall_seconds=result['wall_seconds']),sort_keys=True))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
