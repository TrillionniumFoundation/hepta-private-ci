"""Actual active persistence checkpoint; separate from paired training trajectories."""
import time
from future_run_common import identity, read, require, write
from shared_future_portfolio_v1.future_collection_session import FutureCollectionSession
from shared_future_portfolio_v1.future_trace import FutureMeter


def prepare_control(pool, bank, record, directory, deadline, source):
    directory.mkdir(mode=0o700, exist_ok=False)
    began = time.perf_counter()
    session = FutureCollectionSession(pool, bank, record['request_id'], directory,
        fixed_plan_key='persistence_persistence_video4', source_generation=source,
        last_frame_tensor_digest=record['last_frame_tensor_digest'])
    meter = FutureMeter(session, deadline)
    try:
        session.setup()
        session.plan()
        session.step()
        session.step()
        observed = session.observation()
        require(observed['controller']['phase'] == 'READY' and
            observed['controller']['conditional_slot'] == 2 and
            observed['owner']['run']['used_operations'] == 8 and
            observed['raw_returns'] == dict(image=1, video=1) and
            observed['owner']['run']['remaining']['output_bytes'] == 52288-15424 and
            meter.totals() == dict(dense_macs=0, neural_calls=0, events=0),
            'actual active state with two committed modality outputs')
        require(len(session.joint.members['image'].payload['history']) == 1 and
            len(session.joint.members['video'].payload['history']) == 1,
            'nonempty real persisted tensor histories')
        session.verify_models_unchanged()
        result = dict(schema='hepta.future-active-checkpoint-control.v1', passed=True,
            source_generation=source, request=record,
            fixed_plan='persistence_persistence_video4', observation=observed,
            bindings=session.bindings, value=session.value(), actual_completed_neural_work=meter.totals(),
            transaction_history=session.joint.history, owner_checkpoint=identity(read(directory/'owner.sqlite3')),
            logical_output_bytes=15424, owner_operations=8, future_values_read=False,
            training_atom=False, requires_separate_cold_process=True,
            seconds=time.perf_counter()-began)
        write(directory/'CHECKPOINT.json', result)
        return result
    finally:
        meter.close()
