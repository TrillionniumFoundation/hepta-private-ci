"""Resume an isolated copy of an actual active persistence checkpoint."""
import json
import os
import time
from future_run_common import identity, read, require, write


def resume_control(pool, bank, source_dir, output, source, deadline):
    from shared_future_portfolio_v1.future_collection_session import FutureCollectionSession
    from shared_future_portfolio_v1.future_trace import FutureMeter
    from state_codec import tree_digest
    expected_raw = read(source_dir/'CHECKPOINT.json')
    expected = json.loads(expected_raw)
    require(expected['passed'] is True and expected['source_generation'] == source and
        expected['requires_separate_cold_process'] is True, 'original active checkpoint control')
    original_db = read(source_dir/'owner.sqlite3', expected['owner_checkpoint'])
    for suffix in ('-wal', '-journal'):
        require(not (source_dir/('owner.sqlite3'+suffix)).exists(), 'closed SQLite handles at checkpoint')
    output.mkdir(mode=0o700, exist_ok=False)
    with (output/'owner.sqlite3').open('xb') as f:
        f.write(original_db)
        f.flush()
        os.fsync(f.fileno())
    row = expected['request']
    session = FutureCollectionSession(pool, bank, row['request_id'], output,
        fixed_plan_key=expected['fixed_plan'], source_generation=source,
        last_frame_tensor_digest=row['last_frame_tensor_digest'], restore=True)
    meter = FutureMeter(session, deadline)
    try:
        restored = session.observation()
        require(restored['bindings'] == expected['bindings'] and session.value() == expected['value'] and
            restored['controller'] == expected['observation']['controller'] and
            restored['owner']['run'] == expected['observation']['owner']['run'],
            'actual cold state retains all binding, paid value and budgets')
        for kind, frontier in restored['frontiers'].items():
            before = expected['observation']['frontiers'][kind]
            require(frontier == dict(before, epoch=before['epoch']+1), 'all four original epochs advance')
        require(session.registry.raw_returns == dict(image=0, video=0) and not bank.read_log,
                'fresh process restore consumes no past view')
        for slot in range(2, 8):
            require(time.monotonic() < deadline and session.joint.control['conditional_slot'] == slot,
                    'cold continuation slot and active deadline')
            session.step()
        session.finish()
        final = session.observation()
        require(final['controller']['phase'] == 'TERMINAL' and
            final['owner']['run']['used_operations'] == 20 and
            final['owner']['run']['remaining']['output_bytes'] == 0 and
            meter.totals() == dict(dense_macs=0, neural_calls=0, events=0) and
            session.registry.raw_attempts == session.registry.raw_returns == dict(image=0, video=0)
            and not bank.read_log, 'complete recovered persistence trajectory without new raw or NN')
        video = session.joint.members['video'].payload['history']
        require(len(video) == 4 and all(tree_digest(t) == row['last_frame_tensor_digest'] for t in video),
                'all cold-restored video emissions equal the originally bound past frame')
        session.verify_models_unchanged()
        require(read(source_dir/'CHECKPOINT.json') == expected_raw and
            read(source_dir/'owner.sqlite3', expected['owner_checkpoint']) == original_db,
            'original checkpoint remains immutable; only isolated copy was resumed')
        result = dict(schema='hepta.future-active-cold-restore-result.v1', passed=True,
            original_checkpoint=identity(expected_raw), original_database=expected['owner_checkpoint'],
            actual_restored_observation=restored, final_observation=final,
            continuation_transactions=session.joint.history, completed_neural_work=meter.totals(),
            additional_owner_operations=12, original_control_owner_total=20,
            additional_logical_output_bytes=36864, raw_returns=0, neural_calls=0,
            future_values_read=False, model_training_updates=0, training_atom=False)
        write(output/'RESULT.json', result)
        return result
    finally:
        meter.close()
