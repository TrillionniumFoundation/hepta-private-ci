"""One declared bad-input attempt after paid reservation, with no model invocation."""
import time
from shared_future_portfolio_v1.future_collection_session import FutureCollectionSession
from shared_future_portfolio_v1.future_trace import FutureMeter
from future_run_common import require, write


def failure_control(pool, bank, record, directory, deadline, source):
    directory.mkdir(mode=0o700, exist_ok=False)
    began = time.perf_counter()
    session = FutureCollectionSession(pool, bank, record['request_id'], directory,
        fixed_plan_key='persistence_persistence_video4', source_generation=source,
        last_frame_tensor_digest=record['last_frame_tensor_digest'])
    adapter = session.joint.members['video'].adapter
    original_provider = adapter.raw_provider
    injected = []

    def wrong_bound_tensor():
        value = original_provider().clone()
        before = float(value.flatten()[0])
        value.flatten()[0] = 1.0 if before == 0.0 else 0.0
        injected.append(dict(first_value_before=before, first_value_after=float(value.flatten()[0]),
                             changed_words=1, full_bound_raw_returned=True))
        return value

    adapter.raw_provider = wrong_bound_tensor
    meter = FutureMeter(session, deadline)
    try:
        session.setup()
        session.plan()
        before = session.owner.inspect('future-collection')
        try:
            session.step()
        except ValueError as error:
            actual_error = dict(type=type(error).__name__, message=str(error))
        else:
            raise AssertionError('wrong same-shape bound input must fail')
        after = session.owner.inspect('future-collection')
        batch = session.owner.inspect_batch('future-collection', 'future.slot.0')
        require(session.joint.failed and adapter.poisoned and len(injected) == 1,
                'whole paid transaction and adapter become failed')
        require(adapter.raw_attempts == adapter.raw_returns == 1 and
            adapter.host_history[-1]['raw_read'] is True and
            adapter.host_history[-1]['raw_validated'] is False, 'invalid returned raw remains counted')
        require(session.registry.raw_attempts == session.registry.raw_returns ==
            dict(image=0, video=1), 'one real bound past read before single word alteration')
        require(meter.totals() == dict(dense_macs=0, neural_calls=0, events=0) and
            not meter.observations and adapter.physical_calls == 0,
            'bad input fails before any neural root')
        require(after['run']['used_operations'] == before['run']['used_operations']+2 and
            after['run']['remaining'] == before['run']['remaining'] and
            batch['outcome'] == 'failed', 'original owner retains charged failed batch')
        try:
            session.step()
        except (ValueError, RuntimeError) as error:
            replay_refusal = dict(type=type(error).__name__, message=str(error))
        else:
            raise AssertionError('failed owner must refuse replay')
        require(session.owner.inspect('future-collection') == after and adapter.raw_returns == 1,
                'refused replay does not consume or refund anything')
        session.verify_models_unchanged()
        result = dict(schema='hepta.future-owner-bad-raw-control.v1', passed=True,
            explicit_fault_injection=True, semantic_training_row=False, injected=injected,
            actual_error=actual_error, replay_refusal=replay_refusal,
            wrapper_raw_attempts=adapter.raw_attempts, wrapper_raw_returns=adapter.raw_returns,
            member_host_history=adapter.host_history, registry_raw_attempts=session.registry.raw_attempts,
            registry_raw_returns=session.registry.raw_returns, original_before=before, original_after=after,
            original_failed_batch=batch, transaction_history=session.joint.history,
            actual_completed_neural_work=meter.totals(), owner_operations=after['run']['used_operations'],
            unknown_partial_neural_work=False, native_calls=0, future_values_read=False,
            seconds=time.perf_counter()-began)
        write(directory/'RESULT.json', result)
        return result
    finally:
        meter.close()
