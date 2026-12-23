"""Synthetic reader orchestration checks; numerical/media kernels are explicit mocks."""
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import time
import traceback
import types
from unittest.mock import patch

from audit_bundle import canonical
from audit_codec import pair


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_schedule():
    # The separately owned state reader is deliberately not substituted with a
    # claim of numerical correctness. This fixture tests scheduling interfaces.
    mock = types.ModuleType('audit_state')
    def checkpoint(raw, layout, arm):
        assert layout['sha256'] == sha(raw) and layout['arm'] == arm
        return dict(passed=True,mocked_numerical_kernel=True,sha256=sha(raw))
    def gradient(raw, metadata, arm):
        assert len(raw) == 8 and len(metadata['blocks']) == 2
        return dict(passed=True,mocked_numerical_kernel=True,arm=arm)
    mock.verify_checkpoint, mock.verify_gradient = checkpoint, gradient
    spec = importlib.util.spec_from_file_location('schedule_under_synthetic_test',
        Path(__file__).with_name('audit_schedule.py'))
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,{'audit_state':mock}):
        spec.loader.exec_module(module)
    return module


class SyntheticBundle:
    def __init__(self):
        self.raw, self.files, self.read_names = {}, {}, set()

    def put(self, name, raw):
        self.raw[name] = raw
        self.files[name] = dict(name=name,bytes=len(raw),sha256=sha(raw))
        return dict(self.files[name])

    def save(self, name, value):
        return self.put(name,canonical(value))

    def read(self, name, _cap=None):
        self.read_names.add(name)
        return self.raw[name]

    def json(self, name, cap=None):
        return json.loads(self.read(name,cap))


class SyntheticBank:
    def __init__(self, events):
        self.events = events

    def load(self, split):
        self.events.append(('bank',split))
        return [dict(index=i) for i in range(8)]

    def verify_accesses(self, records, mode):
        assert records == dict(synthetic_mode=mode)
        return dict(passed=True,mocked_bank=True,mode=mode)


def gate(old, new):
    difference = new-old
    return dict(new_minus_old_quantized_ce_lower=pair(difference),
        required_unquantized_margin=pair(F(1,1 << 32)),strictly_accepted=difference>F(1,1 << 32),
        unquantized_ce_gain_lower=pair(difference-F(1,1 << 32)))


def fixture(mode='train', arm='phase_trainable', change_fixed_body=False):
    bundle, events, batches = SyntheticBundle(), [], {}
    base = bytes(4*827123)
    body = bytes(96) if arm != 'plain' else b''
    def checkpoint(prefix, number):
        words = struct.pack('<f',number/16)+base[4:]
        tail = struct.pack('<f',1.0)+body[4:] if change_fixed_body and number == 1 else body
        raw = words+tail
        item = bundle.put(prefix+'.f32le',raw)
        bundle.save(prefix+'.layout.json',dict(arm=arm,sha256=sha(raw)))
        return item
    def gradient(prefix, training):
        raw = struct.pack('<2f',0.125,0.0625)
        item = bundle.put(prefix+'.f32le',raw)
        other = 'phase.U_1' if arm == 'phase_trainable' else 'base.policy_b'
        blocks = [dict(name='base.adapter_b',bytes=4),dict(name=other,bytes=4)]
        metadata = dict(schema='synthetic-gradient-mock',blocks=blocks,calls={})
        if training:
            metadata.update(full_gradient=item,gradient_seconds=0.0)
        bundle.save(prefix+'.layout.json',metadata)
        return item,metadata
    def batch(prefix, value):
        summary = dict(synthetic_exact_mean=pair(value))
        bundle.save(prefix+'/summary.json',summary)
        batches[prefix] = dict(passed=True,prefix=prefix,trees=8,atom_count=584,total_count=8192,
            original_endpoints=dict(lower=value,upper=value),recorded_wall_seconds=0.0,
            recorded_calls=dict(phase_rows=0 if arm == 'plain' else 8),original_payload_names=[],
            context_indices=list(range(8)),tree_json_identities=[dict(bytes=1,sha256='a'*64)]*8)
        return summary
    initial = checkpoint('checkpoints/initial',0)
    config = dict(mode=mode,arm=arm,expected_initial_sha256=initial['sha256'],expected_base_sha256=sha(base))
    if mode == 'pilot':
        config.update(expected_initial_sha256=None,expected_base_sha256=None)
    report = dict(initial_checkpoint=initial,initial_base_sha256=sha(base),initialization_seconds=0.0,
        updates_committed=0)
    bundle.save('initialization.json',dict(seed=3126701,parameters=827123,
        initial_fusion='typed-text-image-audio-video-4x768-to-4x4-v2',data_sampling=False,
        phase_body_seed=2029249005,fixed_trainable_initial_words_checked=arm!='plain',
        initializer_draw_plan='V1 shapes/order; adapter row blocks, omit mask columns',
        generator_before_hex='00',generator_after_hex='01'))
    bundle.save('input_accesses.json',dict(synthetic_mode=mode))
    if mode == 'pilot':
        grad,_ = gradient('gradients/pilot',False)
        batch('pilot/train_actual',F(0))
        report.update(pilot=dict(gradient=grad,optimizer_updates=0,evaluation_payload_reads=0,
            measured_repetitions=1,parameter_words_before_after_equal=True,
            full_soft_forward_vjp_seconds=0.0,complete_gradient_write_seconds=0.0,
            clone_roundtrip_seconds=0.0,actual_eight_context_batch_seconds=0.0),
            checkpoint_count=1,gradient_count=1,actual_tree_count=8,actual_trees=8,actual_batches=1)
    else:
        report['train_initial_metrics'] = batch('train_initial',F(0))
        retained, old, rounds = initial, F(0), []
        for number,value in enumerate((F(1,4),F(1,8),F(1,2),F(3,8)),1):
            grad,metadata = gradient('gradients/round_%02d' % number,True)
            candidate = checkpoint('checkpoints/proposal_%02d' % number,number)
            prefix = 'round_%02d' % number
            projection = [dict(name=v['name'],box=[-1,1] if v['name']=='phase.U_1' else [-4,4],
                projected_coordinates=0,gradient_l2=0.0,update_l2=0.0) for v in metadata['blocks']]
            bundle.save(prefix+'/proposal.json',dict(metadata,projection=projection,
                projection_and_checkpoint_seconds=0.0,old_checkpoint_sha256=retained['sha256'],
                candidate_checkpoint_sha256=candidate['sha256']))
            batch(prefix+'/actual',value)
            choice = gate(old,value)
            decision = dict(round=number,gate=choice,committed=choice['strictly_accepted'],
                old_checkpoint_sha256=retained['sha256'],candidate_checkpoint=candidate,
                retained_checkpoint_sha256=candidate['sha256'] if choice['strictly_accepted'] else retained['sha256'],
                selection_uses_evaluation=False,actual_batch_seconds=0.0)
            bundle.save(prefix+'/decision.json',decision);rounds.append(decision)
            if choice['strictly_accepted']:
                old,retained=value,candidate
                report['updates_committed']+=1
        report.update(rounds=rounds,final_checkpoint=retained,checkpoint_count=5,gradient_count=4,
            actual_tree_count=56,actual_trees=56,actual_batches=7,actual_head_emissions_and_decodes=4256,
            actual_policy_calls=504,exact_leaf_scores=4088,all_active_gradient_arrays_saved=True,
            all_actual_payloads_saved=True,original_fee_excludes_additional_phase_compute=True,
            eval_initial_metrics=batch('eval_initial',F(0)),eval_final_metrics=batch('eval_final',F(1,16)),
            within_arm_eval_improvement=gate(F(0),F(1,16)))
    def numerical_batch(_read,prefix,_packets):
        events.append(('batch',prefix))
        return deepcopy(batches[prefix])
    return bundle,report,config,SyntheticBank(events),batches,events,numerical_batch


def rejected(call):
    try:
        call()
    except (ValueError,KeyError,AssertionError):
        return
    raise AssertionError('Malformed synthetic schedule was accepted')


def checks(rows):
    schedule = load_schedule()
    def execute(data):
        bundle,report,config,bank,_,_,batch = data
        with patch.object(schedule,'verify_batch',batch):
            method = schedule.verify_pilot if config['mode']=='pilot' else schedule.verify_training
            return method(bundle,report,config,bank)
    def passed(name):
        rows.append(dict(case=name,passed=True))
    for arm in ('plain','phase_fixed','phase_trainable'):
        data = fixture(arm=arm)
        result = execute(data)
        assert [row['strictly_accepted'] for row in result['decisions']] == [True,False,True,False]
        assert result['accepted_rounds'] == 2 and len(result['checkpoints']) == 5
        assert len(result['gradients']) == 4 and len(result['batches']) == 7
        assert data[5] == [('bank','train'),('batch','train_initial'),
            ('batch','round_01/actual'),('batch','round_02/actual'),('batch','round_03/actual'),
            ('batch','round_04/actual'),('bank','eval'),('batch','eval_initial'),('batch','eval_final')]
        assert result['batches'][-1]['original_endpoints'] == dict(lower=['1','16'],upper=['1','16'])
        assert result['batches'][-1]['tree_json_identities'] == data[4]['eval_final']['tree_json_identities']
    passed('all_three_arms_four_round_retained_chain_and_first_eval_after_round_four')
    data = fixture('pilot')
    result = execute(data)
    assert data[5] == [('bank','train'),('batch','pilot/train_actual')]
    assert len(result['checkpoints']) == len(result['gradients']) == len(result['batches']) == 1
    assert not result['decisions']
    passed('train_only_zero_update_pilot_exact_interface_and_no_eval_load')
    data = fixture('pilot');data[0].save('fixed_generator_oracle.json',{})
    rejected(lambda:execute(data))
    passed('pilot_cannot_retain_a_posttraining_eval_oracle')
    data = fixture();data[2]['expected_initial_sha256']='0'*64
    rejected(lambda:execute(data))
    passed('formal_initial_checkpoint_must_match_external_pilot_seal')
    data = fixture();data[1]['initial_base_sha256']='0'*64
    rejected(lambda:execute(data))
    passed('base_parameter_prefix_hash_independently_bound')
    data = fixture()
    candidate = data[0].files['checkpoints/proposal_02.f32le']['sha256']
    proposal = data[0].json('round_03/proposal.json');proposal['old_checkpoint_sha256']=candidate
    data[0].save('round_03/proposal.json',proposal)
    rejected(lambda:execute(data))
    passed('rejected_second_proposal_cannot_become_third_round_start')
    data = fixture()
    decision = data[0].json('round_03/decision.json')
    decision['gate'] = gate(F(1,8),F(1,2))
    data[0].save('round_03/decision.json',decision);data[1]['rounds'][2]=decision
    rejected(lambda:execute(data))
    passed('third_round_gate_compares_last_retained_interval_not_last_rejected_proposal')
    data = fixture()
    decision = data[0].json('round_04/decision.json');decision['selection_uses_evaluation']=True
    data[0].save('round_04/decision.json',decision);data[1]['rounds'][3]=decision
    rejected(lambda:execute(data))
    passed('evaluation_selection_claim_cannot_enter_training_decision')
    data = fixture();data[1]['final_checkpoint']=dict(data[0].files['checkpoints/proposal_04.f32le'])
    rejected(lambda:execute(data))
    passed('final_checkpoint_cannot_name_a_rejected_candidate')
    data = fixture(arm='phase_fixed',change_fixed_body=True)
    rejected(lambda:execute(data))
    passed('all_24_saved_fixed_body_words_remain_identical')
    data = fixture();data[4]['round_02/actual']['recorded_calls']['phase_rows']=0
    rejected(lambda:execute(data))
    passed('actual_phase_row_count_matches_architecture_arm')
    data = fixture()
    proposal = data[0].json('round_01/proposal.json');proposal['gradient_seconds']=1.0
    data[0].save('round_01/proposal.json',proposal)
    rejected(lambda:execute(data))
    passed('proposal_metadata_cannot_rewrite_saved_full_gradient_metadata')
    data = fixture()
    proposal = data[0].json('round_01/proposal.json');proposal['projection'][0]['projected_coordinates']=2
    data[0].save('round_01/proposal.json',proposal)
    rejected(lambda:execute(data))
    passed('projection_count_cannot_exceed_full_recorded_block')
    data = fixture();data[1]['rounds'][0],data[1]['rounds'][1]=data[1]['rounds'][1],data[1]['rounds'][0]
    rejected(lambda:execute(data))
    passed('top_level_round_order_must_match_all_four_original_decision_files')
    assert not any(n in sys.modules for n in ('torch','numpy','scipy','mpmath','model_bridge','run_worker'))
    passed('no_scientific_or_producer_import_and_no_natural_input_access')


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--output',required=True)
    destination = Path(parser.parse_args().output)
    if destination.exists():
        raise FileExistsError('Keep every prior control-flow qualification receipt')
    root = Path(__file__).resolve().parent
    names = ('qualify_schedule_interfaces.py','audit_schedule.py','audit_batches.py',
             'audit_bundle.py','audit_codec.py','audit_tree.py','audit_interval.py')
    original = {name:(root/name).read_bytes() for name in names}
    started, rows, error = time.monotonic(), [], None
    try:
        checks(rows)
        assert all((root/name).read_bytes()==raw for name,raw in original.items())
    except BaseException as caught:
        error = dict(type=type(caught).__name__,message=str(caught),
            frames=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name)
                    for f in traceback.extract_tb(caught.__traceback__)])
    report = dict(schema='natural-phase-independent-schedule-interface-qualification-v1',
        passed=error is None,checks=len(rows),results=rows,error=error,
        sources={name:dict(bytes=len(raw),sha256=sha(raw)) for name,raw in original.items()},
        elapsed_seconds=time.monotonic()-started,python=sys.version.split()[0],
        mocked_kernels=['checkpoint/gradient numerical validators','media/interval batch validator',
                        'bank loader/access validator'],
        actual_kernels=['schedule initialization/phase binding','retained proposal and decision chain',
                        'exact original CE improvement gate','serialized batch API'],
        natural_bank_or_outputs_read=False,producer_or_ML_imported=False,
        scope='Synthetic reader orchestration only; no neural model, numerical checkpoint qualification, media audit or training.')
    with destination.open('x') as handle:
        json.dump(report,handle,sort_keys=True,indent=2);handle.write('\n')
    print(json.dumps({key:report[key] for key in ('passed','checks','error','elapsed_seconds')},sort_keys=True))
    return 0 if error is None else 1


if __name__ == '__main__':
    raise SystemExit(main())
