"""Independent complete pilot/training record schedule and retention-chain audit."""
import math

from audit_bundle import need, sha
from audit_batches import verify_batch, verify_improvement
from audit_codec import pair
from audit_state import verify_checkpoint, verify_gradient

FUSION = 'typed-text-image-audio-video-4x768-to-4x4-v2'


def finite_nonnegative(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def checkpoint(bundle, prefix, arm):
    name = prefix+'.f32le'
    raw = bundle.read(name)
    layout = bundle.json(prefix+'.layout.json', 16384)
    checked = verify_checkpoint(raw, layout, arm)
    return dict(descriptor=dict(bundle.files[name]), layout=layout, checked=checked,
                raw=raw, base_sha256=sha(raw[:4*827123]))


def gradient(bundle, prefix, arm):
    name = prefix+'.f32le'
    raw = bundle.read(name)
    metadata = bundle.json(prefix+'.layout.json', 32768)
    checked = verify_gradient(raw, metadata, arm)
    return dict(descriptor=dict(bundle.files[name]), metadata=metadata, checked=checked)


def batch(bundle, prefix, packets, arm):
    checked = verify_batch(bundle.read, prefix, packets)
    need(checked['recorded_calls']['phase_rows'] == (0 if arm == 'plain' else 8),
         'Recorded phase calls bound to actual architecture arm')
    return checked


def serial_batch(value):
    return {key:({k:pair(v) for k,v in item.items()} if key == 'original_endpoints' else item)
            for key,item in value.items()}


def initialization(bundle, report, config, initial):
    value = bundle.json('initialization.json', 65536)
    need(value['seed'] == 3126701 and type(value['seed']) is int
         and value['parameters'] == 827123 and value['initial_fusion'] == FUSION
         and value['data_sampling'] is False and value['phase_body_seed'] == 2029249005
         and value['fixed_trainable_initial_words_checked'] is (config['arm'] != 'plain')
         and value['initializer_draw_plan'] == 'V1 shapes/order; adapter row blocks, omit mask columns',
         'Frozen recorded initialization definition')
    for name in ('generator_before_hex', 'generator_after_hex'):
        word = value[name]
        need(type(word) is str and 0 < len(word) <= 32768 and len(word) % 2 == 0
             and all(c in '0123456789abcdef' for c in word), 'Recorded generator state words')
    need(report['initial_checkpoint'] == initial['descriptor']
         and report['initial_base_sha256'] == initial['base_sha256']
         and finite_nonnegative(report['initialization_seconds']), 'Initial complete stored checkpoint binding')
    if config['mode'] == 'train':
        need(initial['descriptor']['sha256'] == config['expected_initial_sha256']
             and initial['base_sha256'] == config['expected_base_sha256'],
             'Actual formal initialization matches frozen pilot seals')
    return dict(initial_sha256=initial['descriptor']['sha256'],
        initial_base_sha256=initial['base_sha256'], initialization_record_sha256=
        bundle.files['initialization.json']['sha256'],
        seed_and_generator_draws_independently_replayed=False)


def verify_pilot(bundle, report, config, bank):
    arm = config['arm']
    need(config['mode'] == 'pilot' and arm == 'phase_trainable', 'Exact pilot architecture')
    initial = checkpoint(bundle, 'checkpoints/initial', arm)
    initialized = initialization(bundle, report, config, initial)
    packets = bank.load('train')
    grad = gradient(bundle, 'gradients/pilot', arm)
    actual = batch(bundle, 'pilot/train_actual', packets, arm)
    recorded = report['pilot']
    need(recorded['gradient'] == grad['descriptor'] and recorded['optimizer_updates'] == 0
         and type(recorded['optimizer_updates']) is int
         and recorded['evaluation_payload_reads'] == 0 and type(recorded['evaluation_payload_reads']) is int
         and recorded['measured_repetitions'] == 1 and type(recorded['measured_repetitions']) is int
         and recorded['parameter_words_before_after_equal'] is True,
         'Non-updating train-only pilot report and full gradient binding')
    for key in ('full_soft_forward_vjp_seconds', 'complete_gradient_write_seconds',
                'clone_roundtrip_seconds', 'actual_eight_context_batch_seconds'):
        need(finite_nonnegative(recorded[key]), 'Finite recorded pilot timing')
    need(recorded['actual_eight_context_batch_seconds'] == actual['recorded_wall_seconds'],
         'Pilot actual batch timing record consistency')
    for key,wanted in dict(checkpoint_count=1, gradient_count=1, actual_tree_count=8,
                           actual_trees=8, actual_batches=1, updates_committed=0).items():
        need(type(report[key]) is int and report[key] == wanted, 'Exact completed pilot work counts')
    need(not any(name.startswith(('eval_', 'round_', 'train_initial/', 'checkpoints/proposal_'))
                 or name == 'fixed_generator_oracle.json' for name in bundle.files),
         'Pilot archive has no training proposals or evaluation artifacts')
    access = bank.verify_accesses(bundle.json('input_accesses.json', 65536), 'pilot')
    return dict(mode='pilot', arm=arm, initialization=initialized,
        checkpoints=[initial['checked']], gradients=[grad['checked']],
        batches=[serial_batch(actual)], decisions=[], input_accesses=access,
        original_payload_names=actual['original_payload_names'],
        recorded_timing=dict(recorded),
        recorded_only=['Pilot parameter unchanged comparison and clone/restore execution',
                       'Actual soft forward/VJP timing and autograd computation'])


def projection_record(value, grad_meta):
    blocks = grad_meta['blocks']
    need(type(value) is list and len(value) == len(blocks), 'Complete projection metadata for active blocks')
    for row,block in zip(value,blocks):
        bound = 1 if block['name'] == 'phase.U_1' else 4
        need(type(row) is dict and set(row) == {'name','box','projected_coordinates','gradient_l2','update_l2'}
             and row['name'] == block['name'] and row['box'] == [-bound, bound]
             and type(row['projected_coordinates']) is int
             and 0 <= row['projected_coordinates'] <= block['bytes']//4
             and finite_nonnegative(row['gradient_l2']) and finite_nonnegative(row['update_l2']),
             'Finite shape-consistent projection observations')


def verify_training(bundle, report, config, bank):
    arm = config['arm']
    need(config['mode'] == 'train', 'Exact four-round training mode')
    initial = checkpoint(bundle, 'checkpoints/initial', arm)
    initialized = initialization(bundle, report, config, initial)
    training = bank.load('train')
    first = batch(bundle, 'train_initial', training, arm)
    old, retained = first, initial
    checkpoints, gradients, batches, decisions = [initial['checked']], [], [first], []
    accepted = 0
    need(type(report['rounds']) is list and len(report['rounds']) == 4, 'All four original round records retained')
    for number in range(1, 5):
        prefix = 'round_%02d' % number
        grad = gradient(bundle, 'gradients/round_%02d' % number, arm)
        proposal = bundle.json(prefix+'/proposal.json', 32768)
        need(all(proposal.get(key) == value for key,value in grad['metadata'].items())
             and proposal['full_gradient'] == grad['descriptor']
             and proposal['old_checkpoint_sha256'] == retained['descriptor']['sha256']
             and finite_nonnegative(proposal['projection_and_checkpoint_seconds']),
             'Proposal binds the full original gradient and currently retained checkpoint')
        projection_record(proposal['projection'], grad['metadata'])
        candidate = checkpoint(bundle, 'checkpoints/proposal_%02d' % number, arm)
        need(proposal['candidate_checkpoint_sha256'] == candidate['descriptor']['sha256'],
             'Complete proposed checkpoint identity')
        if arm == 'phase_fixed':
            need(candidate['raw'][4*827123:] == initial['raw'][4*827123:],
                 'All stored frozen phase body words remain unchanged in every proposal')
        actual = batch(bundle, prefix+'/actual', training, arm)
        decision = bundle.json(prefix+'/decision.json', 16384)
        need(set(decision) == {'round','gate','committed','old_checkpoint_sha256','candidate_checkpoint',
             'retained_checkpoint_sha256','selection_uses_evaluation','actual_batch_seconds'}
             and type(decision['round']) is int and decision['round'] == number
             and type(decision['committed']) is bool and decision['selection_uses_evaluation'] is False
             and decision['old_checkpoint_sha256'] == retained['descriptor']['sha256']
             and decision['candidate_checkpoint'] == candidate['descriptor']
             and decision['actual_batch_seconds'] == actual['recorded_wall_seconds']
             and report['rounds'][number-1] == decision, 'Full original ordered decision record')
        gate = verify_improvement(old['original_endpoints'], actual['original_endpoints'], decision['gate'])
        need(decision['committed'] is gate['strictly_accepted'], 'Checkpoint acceptance exactly follows actual-output CE gate')
        if decision['committed']:
            old, retained = actual, candidate
            accepted += 1
        need(decision['retained_checkpoint_sha256'] == retained['descriptor']['sha256'],
             'Rejected proposals are preserved and never replace the retained model')
        checkpoints.append(candidate['checked']); gradients.append(grad['checked'])
        batches.append(actual); decisions.append(dict(round=number, **gate,
            retained_checkpoint_sha256=retained['descriptor']['sha256']))
    evaluation = bank.load('eval')
    baseline = batch(bundle, 'eval_initial', evaluation, arm)
    final = batch(bundle, 'eval_final', evaluation, arm)
    batches += [baseline, final]
    eval_gate = verify_improvement(baseline['original_endpoints'], final['original_endpoints'],
                                  report['within_arm_eval_improvement'])
    need(report['final_checkpoint'] == retained['descriptor'], 'Final stored checkpoint is the accepted training chain endpoint')
    for key,wanted in dict(checkpoint_count=5, gradient_count=4, actual_tree_count=56,
            actual_trees=56, actual_batches=7, updates_committed=accepted,
            actual_head_emissions_and_decodes=4256, actual_policy_calls=504, exact_leaf_scores=4088).items():
        need(type(report[key]) is int and report[key] == wanted, 'Exact complete four-round/three-evaluation-stage schedule')
    for field,checked in (('train_initial_metrics', first), ('eval_initial_metrics', baseline),
                          ('eval_final_metrics', final)):
        need(report[field] == bundle.json(checked['prefix']+'/summary.json', 16384),
             'Top-level report retains exact original batch summary')
    need(report['all_active_gradient_arrays_saved'] is True and report['all_actual_payloads_saved'] is True
         and report['original_fee_excludes_additional_phase_compute'] is True,
         'Original full-retention and fee scope statements')
    access = bank.verify_accesses(bundle.json('input_accesses.json', 65536), 'train')
    return dict(mode='train', arm=arm, initialization=initialized, checkpoints=checkpoints,
        gradients=gradients, batches=[serial_batch(value) for value in batches], decisions=decisions,
        accepted_rounds=accepted, final_checkpoint_sha256=retained['descriptor']['sha256'],
        within_arm_eval_improvement=eval_gate, input_accesses=access,
        original_payload_names=sorted({name for value in batches for name in value['original_payload_names']}),
        recorded_only=['Optimizer tensor arithmetic and gradient/reduction correctness',
            'Actual evaluation read chronology beyond saved access records/source order',
            'Projection counts and norm/timing observations',
            'Neural forward generation from each retained checkpoint'])
