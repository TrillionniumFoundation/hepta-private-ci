"""Private one-arm training, or a train-only non-updating cost pilot."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

START = time.monotonic()
import source_bootstrap as boot


def save_checkpoint(model, store, prefix):
    raw, layout = model.checkpoint()
    item = store.write(prefix+'.f32le', raw, 4*1024**2)
    store.json(prefix+'.layout.json', layout, 16384)
    return item, layout


def restored(model, store, item, layout, api):
    raw = (store.root/item['name']).read_bytes()
    if len(raw) != item['bytes'] or hashlib.sha256(raw).hexdigest() != item['sha256']:
        raise ValueError('Retained checkpoint bytes changed')
    return api.restore(model, raw, layout)


def run(binding, modules, engine, store, report, progress):
    api, records = modules['model_bridge'], modules['tree_records']
    core, trees = modules['empirical_entropic_interval'], modules['neural_media_tree']
    bank = modules['bank_input'].Bank(Path(binding['bank_root']))
    progress['bank'] = bank
    t = time.monotonic()
    model, initialization = api.initialized(binding['arm'], engine)
    initial, initial_layout = save_checkpoint(model, store, 'checkpoints/initial')
    raw = (store.root/initial['name']).read_bytes()
    base_sha = hashlib.sha256(raw[:4*827123]).hexdigest()
    if binding['mode'] == 'train':
        if (initial['sha256'] != binding['expected_initial_sha256']
                or base_sha != binding['expected_base_sha256']):
            raise ValueError('Pilot-sealed initialization differs')
    store.json('initialization.json', initialization, 65536)
    report.update(initial_checkpoint=initial, initial_base_sha256=base_sha,
                  initialization_seconds=time.monotonic()-t, updates_committed=0,
                  frozen_body_gradient_not_requested=binding['arm'] == 'phase_fixed')
    training = bank.load('train')
    progress['stage'] = 'train-initial-actual'
    if binding['mode'] == 'pilot':
        before = model.checkpoint()[0]
        progress['stage'] = 'pilot-soft-forward-vjp'
        t, counts = time.monotonic(), dict(model.counts)
        values, raw, meta, _ = api.gradient(model, training)
        gradient_seconds = time.monotonic()-t
        meta['calls'] = {k: model.counts[k]-counts[k] for k in counts}
        t = time.monotonic()
        item = store.write('gradients/pilot.f32le', raw, 4*1024**2)
        store.json('gradients/pilot.layout.json', meta, 32768)
        write_seconds = time.monotonic()-t
        del values, raw
        t = time.monotonic()
        clone = restored(model, store, initial, initial_layout, api)
        clone_seconds = time.monotonic()-t
        del clone
        _, _, actual = records.batch(model, training, store, 'pilot/train_actual', core, progress)
        if model.checkpoint()[0] != before or any(a['split'] != 'train' for a in bank.access_log):
            raise AssertionError('Pilot updated parameters or read evaluation payload')
        report.update(pilot=dict(full_soft_forward_vjp_seconds=gradient_seconds,
            complete_gradient_write_seconds=write_seconds, clone_roundtrip_seconds=clone_seconds,
            actual_eight_context_batch_seconds=actual['wall_seconds'], gradient=item,
            parameter_words_before_after_equal=True, optimizer_updates=0,
            evaluation_payload_reads=0, measured_repetitions=1),
            checkpoint_count=1, gradient_count=1, actual_tree_count=progress['actual_trees'])
        bank.postcheck()
        return

    initial_trees, old, initial_metrics = records.batch(
        model, training, store, 'train_initial', core, progress)
    del initial_trees
    retained, retained_layout = initial, initial_layout
    report['rounds'] = []
    for number in range(1, 5):
        store.check()
        progress['stage'] = 'round-%d-gradient' % number
        t, counts = time.monotonic(), dict(model.counts)
        values, raw, proposal, scale = api.gradient(model, training)
        proposal['gradient_seconds'] = time.monotonic()-t
        proposal['calls'] = {k: model.counts[k]-counts[k] for k in counts}
        proposal['full_gradient'] = store.write('gradients/round_%02d.f32le' % number, raw, 4*1024**2)
        # Persist gradient before clone/projection so a later failure retains it.
        store.json('gradients/round_%02d.layout.json' % number, proposal, 32768)
        progress['stage'] = 'round-%d-projection' % number
        t = time.monotonic()
        candidate, projections = api.update(model, values, scale)
        del values, raw
        candidate_file, candidate_layout = save_checkpoint(
            candidate, store, 'checkpoints/proposal_%02d' % number)
        proposal.update(projection_and_checkpoint_seconds=time.monotonic()-t,
            projection=projections, old_checkpoint_sha256=retained['sha256'],
            candidate_checkpoint_sha256=candidate_file['sha256'])
        store.json('round_%02d/proposal.json' % number, proposal, 32768)
        progress['stage'] = 'round-%d-actual' % number
        candidate_trees, enclosed, actual = records.batch(
            candidate, training, store, 'round_%02d/actual' % number, core, progress)
        del candidate_trees
        gate = trees.improvement(old, enclosed)
        committed = gate['strictly_accepted']
        decision = dict(round=number, gate=gate, committed=committed,
            old_checkpoint_sha256=retained['sha256'], candidate_checkpoint=candidate_file,
            retained_checkpoint_sha256=candidate_file['sha256'] if committed else retained['sha256'],
            selection_uses_evaluation=False, actual_batch_seconds=actual['wall_seconds'])
        store.json('round_%02d/decision.json' % number, decision, 16384)
        report['rounds'].append(decision)
        if committed:
            model, old, retained, retained_layout = candidate, enclosed, candidate_file, candidate_layout
            report['updates_committed'] += 1
        del candidate

    if len(report['rounds']) != 4:
        raise AssertionError('All fixed training rounds must precede evaluation')
    progress['stage'] = 'final-checkpoint-restore'
    model = restored(model, store, retained, retained_layout, api)
    baseline = restored(model, store, initial, initial_layout, api)
    progress['stage'] = 'evaluation-after-training'
    evaluation = bank.load('eval')  # First evaluation target open is here.
    initial_eval, baseline_interval, baseline_metrics = records.batch(
        baseline, evaluation, store, 'eval_initial', core, progress)
    del initial_eval, baseline
    final_eval, final_interval, final_metrics = records.batch(
        model, evaluation, store, 'eval_final', core, progress)
    store.json('fixed_generator_oracle.json', trees.oracle(core, final_eval), 262144)
    del final_eval
    if progress['actual_trees'] != 56 or progress['actual_batches'] != 7:
        raise AssertionError('Complete fixed work schedule differs')
    report.update(final_checkpoint=retained, checkpoint_count=5, gradient_count=4,
        actual_tree_count=56, actual_head_emissions_and_decodes=4256,
        actual_policy_calls=504, exact_leaf_scores=4088,
        train_initial_metrics=initial_metrics, eval_initial_metrics=baseline_metrics,
        eval_final_metrics=final_metrics,
        within_arm_eval_improvement=trees.improvement(baseline_interval, final_interval),
        all_active_gradient_arrays_saved=True, all_actual_payloads_saved=True,
        initial_law_cross_arm_actual_comparison_pending=True,
        original_fee_excludes_additional_phase_compute=True)
    bank.postcheck()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--binding-sha256', required=True)
    args = ap.parse_args()
    report = dict(schema='natural-phase-private-worker-v1', completed=False,
                  foundation_encoder_loaded=False, encoder_forward_calls=0,
                  population_improvement_claimed=False, deployment_accepted=False)
    progress = dict(stage='binding', pending=None, actual_trees=0, actual_batches=0)
    store, modules, binding, failed = None, None, None, None
    try:
        raw = sys.stdin.buffer.read(8193)
        if len(raw) > 8192 or hashlib.sha256(raw).hexdigest() != args.binding_sha256:
            raise ValueError('Exact bounded stdin binding required')
        binding = json.loads(raw)
        required = {'schema', 'mode', 'arm', 'source_root', 'source_manifest_sha256',
                    'bank_root', 'bank_manifest_sha256', 'output', 'seconds', 'memory_bytes',
                    'expected_initial_sha256', 'expected_base_sha256'}
        if (set(binding) != required or binding['schema'] != 'natural-phase-run-binding-v1'
                or binding['mode'] not in ('pilot', 'train')
                or binding['arm'] not in ('plain', 'phase_fixed', 'phase_trainable')
                or (binding['mode'] == 'pilot' and binding['arm'] != 'phase_trainable')
                or not 0 < binding['seconds'] <= 576):
            raise ValueError('Frozen mode/arm/budget binding required')
        if binding['bank_manifest_sha256'] != 'c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc':
            raise ValueError('Exact completed bank manifest required')
        root = Path(binding['source_root'])
        bank_root = Path(binding['bank_root'])
        if (root != Path(__file__).resolve().parent or bank_root.resolve() != bank_root
                or not bank_root.is_absolute()):
            raise ValueError('Canonical bound source/bank paths required')
        report['resources'] = boot.resource_guard(binding['memory_bytes'], Path(binding['output']).parent)
        def expired(_signum, _frame):
            raise TimeoutError('Cooperative total deadline')
        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, binding['seconds']-(time.monotonic()-START)))
        manifest = boot.verify(root, binding['source_manifest_sha256'])
        from output_store import Store
        store = Store(binding['output'], binding['seconds']-(time.monotonic()-START))
        report.update(mode=binding['mode'], arm=binding['arm'],
                      source_manifest_sha256=binding['source_manifest_sha256'])
        # Copies contain source code only; each byte is already identity checked.
        for name in manifest['files']:
            store.write('evidence/source/'+name, boot.read(root, name, 262144), 262144)
        store.write('evidence/source/SOURCE_MANIFEST.json', boot.read(root, 'SOURCE_MANIFEST.json', 65536), 65536)
        modules, engine, environment = boot.load(root, manifest)
        store.json('environment.json', environment, 65536)
        run(binding, modules, engine, store, report, progress)
        boot.verify(root, binding['source_manifest_sha256'])
        report['completed'] = True
    except BaseException as error:
        failed = error
        report['failure'] = dict(type=type(error).__name__, message=str(error)[:2048],
                                traceback=traceback.format_exc()[-16384:])
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report.update(last_stage=progress['stage'], actual_trees=progress['actual_trees'],
            actual_batches=progress['actual_batches'], whole_process_seconds=time.monotonic()-START,
            CPU_seconds=usage.ru_utime+usage.ru_stime, RSS_high_water_bytes=usage.ru_maxrss*1024)
        if store is not None:
            try:
                if modules is not None and progress['pending']:
                    store.json('failure_partial_tree.json',
                        modules['tree_records'].partial_record(progress['pending']), 131072, final=True)
                bank = progress.get('bank')
                if bank is not None:
                    store.json('input_accesses.json', dict(records=bank.access_log,
                        identities=bank.identities), 65536, final=True)
                store.finish(report)
            except BaseException as error:
                failed = failed or error
                print(json.dumps(dict(finalization_failure=type(error).__name__)), file=sys.stderr)
        elif failed is not None:
            print(json.dumps(report, sort_keys=True), file=sys.stderr)
    print(json.dumps(dict(completed=report['completed'] and failed is None,
                          mode=binding['mode'] if binding else None,
                          parameter_updates=report.get('updates_committed', 0))))
    raise SystemExit(1 if failed is not None else 0)


if __name__ == '__main__':
    main()
