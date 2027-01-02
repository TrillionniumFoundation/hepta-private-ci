"""Collect one actual fixed plan; this module has no terminal target reader."""
from pathlib import Path
import resource
import time
from state_codec import tree_digest
from shared_capture_conditional_data_v1.bank_io import digest, write_json
from shared_capture_conditional_data_v1.trace_files import Journal
from .future_catalog import AXES
from .future_collection_session import FutureCollectionSession
from .future_trace import FutureEmissions, FutureMeter


def cpu_seconds():
    value = resource.getrusage(resource.RUSAGE_SELF)
    return value.ru_utime+value.ru_stime


def collect_one(pool, bank, request_id, directory, deadline, source_generation,
                last_frame_tensor_digest, fixed_plan_key, live):
    directory = Path(directory)
    directory.mkdir(mode=0o700, exist_ok=False)
    journal = emissions = meter = session = None
    started, cpu_start = time.perf_counter(), cpu_seconds()
    primary, stage = None, 'register'
    live.update(stage=stage, request_id=request_id, fixed_plan_key=fixed_plan_key)
    try:
        session = FutureCollectionSession(pool, bank, request_id, directory,
            fixed_plan_key=fixed_plan_key, source_generation=source_generation,
            last_frame_tensor_digest=last_frame_tensor_digest)
        live['session'] = session
        meter = FutureMeter(session, deadline)
        live['meter'] = meter
        journal = Journal(directory/'TRACE.jsonl')
        emissions = FutureEmissions(directory/'EMISSIONS.f32')
        journal.emit('registered', dict(request=session.registry.request,
            bindings=session.bindings, objective=session.objective,
            observation=session.observation(), meter=meter.totals()))
        stage = 'setup'
        live['stage'] = stage
        session.setup()
        journal.emit('setup_committed', dict(observation=session.observation(),
            actual_transaction=session.joint.history[-1]))
        stage = 'paid_fixed_plan'
        live['stage'] = stage
        session.plan()
        value = session.value()
        plan = value['selected_plan']
        journal.emit('plan_committed', dict(value=value, observation=session.observation(),
            actual_transaction=session.joint.history[-1]))
        for slot in range(8):
            if time.monotonic() > deadline:
                raise TimeoutError('fixed future collection deadline')
            stage = 'slot_'+str(slot)
            live['stage'] = stage
            before = session.observation()
            observed = len(meter.observations)
            result = session.step()
            saved = []
            for record in result.records:
                kind = record['process_id']
                emission = result.emissions[kind]
                if emission is not None:
                    committed = session.joint.committed_emission(kind, record['operation_id'])
                    if tree_digest(committed) != tree_digest(emission):
                        raise ValueError('actual outbox read differs from committed returned emission')
                    frame = 4 if kind == 'image' else 3+len(
                        session.joint.members['video'].payload['history'])
                    entry = emissions.append(kind, frame, committed)
                    saved.append(dict(entry=entry, operation_id=record['operation_id'],
                                      outbox_tensor_digest=tree_digest(committed)))
            after = session.observation()
            expected = plan['steps'][slot]
            if (meter.totals() != dict(zip(AXES[:3], expected['cumulative_physical'][:3])) or
                    emissions.bytes != expected['cumulative_physical'][3] or
                    after['owner']['run']['used_operations'] !=
                    value['query']['used_operations_post_admit']+expected['cumulative_owner_operations'] or
                    after['owner']['run']['remaining'] != dict(zip(AXES, (
                        a-b for a, b in zip(value['query']['remaining'], expected['cumulative_physical']))))):
                raise ValueError('independent hooks, emitted bytes and original owner differ at prefix')
            journal.emit('slot_committed', dict(slot=slot, batch_id=result.batch_id,
                before=before, after=after, records=result.records, committed_outputs=saved,
                neural_entry_observations=meter.observations[observed:], meter=meter.totals(),
                actual_transaction=session.joint.history[-1]))
        stage = 'finish'
        live['stage'] = stage
        before_finish = len(session.joint.history)
        session.finish()
        final = session.observation()
        journal.emit('closed', dict(observation=final, meter=meter.totals(),
            actual_transactions=session.joint.history[before_finish:]))
        output_pin, trace_pin = emissions.close(), journal.close()
        order = ([] if plan['image_mode'] == 'absent' else [('image', 4)]) + [
            ('video', 4+i) for i in range(plan['video'])]
        operations = (value['query']['used_operations_post_admit']+
            plan['generation_owner_operations']+plan['cleanup_owner_operations']+plan['close_owner_operations'])
        expected_raw = dict(image=int(plan['image_mode'] != 'absent'), video=int(plan['video'] > 0))
        if ([(r['kind'], r['frame']) for r in output_pin['entries']] != order or
                meter.totals() != dict(zip(AXES[:3], plan['physical_cost'][:3])) or
                output_pin['bytes'] != plan['physical_cost'][3] or
                len(meter.observations) != plan['physical_cost'][1] or
                session.registry.raw_attempts != expected_raw or session.registry.raw_returns != expected_raw or
                final['owner']['run']['used_operations'] != operations or
                final['controller']['phase'] != 'TERMINAL' or final['pending'] or final['failed']):
            raise ValueError('complete actual fixed future plan did not match its physical contract')
        session.verify_models_unchanged()
        report = dict(schema='hepta.future-collection-capture.v1', passed=True, complete=True,
            request=session.registry.request, model_family_generation=session.registry.generation,
            collector_source_generation=source_generation, execution_bindings=session.bindings,
            execution_bindings_sha256=digest(session.bindings), fixed_plan=plan, value=value,
            output=output_pin, trace=trace_pin, final=final, physical=meter.totals(),
            logical_output_bytes=output_pin['bytes'], owner_operations=operations,
            future_target_values_read=False, training_updates=0, native_calls=0,
            optimality_claim=False, semantic_quality_claim=False,
            wall_seconds=time.perf_counter()-started, cpu_seconds=cpu_seconds()-cpu_start)
        write_json(directory/'CAPTURE_RESULT.json', report)
        return report
    except BaseException as error:
        primary = error
        failure = dict(schema='hepta.future-collection-failure.v1', stage=stage,
            error_type=type(error).__name__, error=str(error)[:1024], automatic_retry=False,
            request_id=request_id, fixed_plan_key=fixed_plan_key,
            output_bytes_written=getattr(emissions, 'bytes', 0),
            future_target_values_read=False, incomplete_physical_work_unknown=True,
            completed_hook_counts=None if meter is None else meter.totals(),
            wall_seconds=time.perf_counter()-started, cpu_seconds=cpu_seconds()-cpu_start)
        if session is not None:
            failure['transaction_history'] = session.joint.history
            try:
                failure['original_owner'] = session.owner.inspect(session.joint.frontier.run_id)
            except BaseException as inspection_error:
                failure['owner_inspection_failure'] = dict(type=type(inspection_error).__name__,
                    error=str(inspection_error)[:1024], original_failure_preserved=True)
        try:
            write_json(directory/'FAILED.json', failure)
        except BaseException as save_error:
            live['failure_evidence_error'] = type(save_error).__name__+':'+str(save_error)[:512]
        raise
    finally:
        cleanup_error = None
        for item in (meter, emissions, journal):
            if item is not None:
                try:
                    item.close()
                except BaseException as error:
                    live.setdefault('cleanup_errors', []).append(type(error).__name__+':'+str(error)[:512])
                    if cleanup_error is None:
                        cleanup_error = error
        if primary is None and cleanup_error is not None:
            raise cleanup_error
