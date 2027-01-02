"""Run the declared finite experiment inside the already private display."""
from pathlib import Path
import sys
SOURCE = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(SOURCE))

import argparse
from dataclasses import asdict
import json
import time
import traceback
from tools.hcsn.program_cell_20261231.object_tasks.hia_integer import NativeIntegerCell
from tools.hcsn.program_cell_20261231.object_tasks.policy import Model
from tools.hcsn.program_cell_20261231.object_tasks.objects import Goal
from tools.hcsn.program_cell_20261231.object_tasks.session import Outcome, Session
from tools.hcsn.program_cell_20261231.object_tasks.xcalc_live.adapter import Adapter, LCD, canonical, digest, legacy
from tools.hcsn.program_cell_20261231.object_tasks.xcalc_live.direct_reference import DirectReference
HERE = Path(__file__).resolve().parent


def snapshot(owner):
    p = owner.pending
    return dict(state=list(owner.state), output=list(owner.output), attempts=owner.attempts,
                pending=None if p is None else dict(session_id=p.session_id, model_id=p.model_id,
                    ordinal=p.ordinal, frame_revision=p.frame.revision, node=asdict(p.node), point=list(p.point)),
                last_revision=owner.last_revision, last_time=owner.last_time)


def outcome_for(goal, before, after, dispatch):
    if after.lcd['value'] == int(goal.label):
        return Outcome.POSTCONDITION_OBSERVED
    if (dispatch['explicit_suppression'] and not dispatch['dispatched']
            and before.lcd['pixels'] == after.lcd['pixels']
            and before.lcd['selection'] == after.lcd['selection']):
        return Outcome.NO_EFFECT_CONFIRMED
    return Outcome.EFFECT_UNCERTAIN


def trial(adapter, case, arm, models, backends, protocol, emit):
    pilot = adapter.pilot
    start = time.monotonic_ns()
    before_clicks, before_reads = pilot.presses, adapter.lcd.reads
    # Resets are environment setup, not decisions or task clicks.
    pilot.press('AC')
    initial = adapter.observe()
    if initial.lcd['value'] != 0:
        raise AssertionError('initial real xcalc state is not zero')
    goal = Goal('button', case['digit'])
    native = backends.get(arm)
    calls_before = 0 if native is None else native.calls
    options = dict(max_attempts=protocol['max_attempts'], max_age_ns=protocol['max_age_ns'])
    owner = (DirectReference(goal, fractions=protocol['point_fractions'], **options) if native is None
             else Session(models[arm], goal, program_backend=native, **options))
    model_steps = int(native is not None)
    emit(dict(operation='owner_start', session_id=owner.session_id, after=snapshot(owner)))
    dispatches, withheld, expired = [], [], False
    for cycle in range(protocol['max_observe_cycles']):
        ambiguity = case['digit'] if cycle == 0 and case['id'] == 'ambiguous_then_unique' else None
        observed = adapter.observe(ambiguous_digit=ambiguity)
        if cycle == 0 and case['id'] == 'stale_then_fresh':
            time.sleep(protocol['expiration_delay_seconds'])
        now = time.monotonic_ns()
        proposal = owner.observe(observed.frame, now_ns=now)
        model_steps += int(native is not None)
        emit(dict(operation='owner_observe', cycle=cycle, now_ns=now,
                  frame_revision=observed.frame.revision, proposal=proposal is not None, after=snapshot(owner)))
        if proposal is None:
            if cycle == 0 and case['id'] in ('ambiguous_then_unique', 'stale_then_fresh'):
                withheld.append(case['id'])
            if owner.state[2] or owner.state[3]:
                break
            continue
        if cycle == 0 and case['id'] in ('ambiguous_then_unique', 'stale_then_fresh'):
            raise AssertionError('controller proposed an action under first withheld observation')
        if case['id'] == 'expired_proposal':
            time.sleep(protocol['expiration_delay_seconds'])
            now = time.monotonic_ns()
            if now - observed.frame.observed_ns <= protocol['max_age_ns']:
                raise AssertionError('real waiting did not reach the declared expiration')
            before_owner = snapshot(owner)
            try:
                owner.revalidate(proposal, observed.frame, now_ns=now)
            except ValueError as exc:
                if snapshot(owner) != before_owner:
                    raise AssertionError('expiry rejection mutated owner') from exc
                emit(dict(operation='expected_expiry_rejection', message=str(exc), now_ns=now,
                          frame_revision=observed.frame.revision, after=snapshot(owner)))
                expired = True
                break
            raise AssertionError('expired proposal accepted')
        suppress = case['id'] == 'drop_always' or case['id'] == 'drop_once' and proposal.ordinal == 1
        dispatch = adapter.dispatch(proposal,
            lambda checked: owner.revalidate(proposal, observed.frame, now_ns=checked),
            max_age_ns=protocol['max_age_ns'], suppress=suppress)
        dispatches.append(dispatch)
        after = adapter.observe()
        # Existing Session sees the later actual frame while the proposal is pending.
        if owner.observe(after.frame, now_ns=time.monotonic_ns()) is not None:
            raise AssertionError('pending owner issued a second action')
        model_steps += int(native is not None)
        outcome = outcome_for(goal, observed, after, dispatch)
        owner.feedback(proposal, outcome, observed_revision=after.frame.revision, now_ns=time.monotonic_ns())
        model_steps += int(native is not None)
        emit(dict(operation='owner_feedback', observed_revision=after.frame.revision,
                  outcome=outcome.value, dispatch=dispatch, after=snapshot(owner)))
        if owner.state[2] or owner.state[3]:
            break
    final_observation = adapter.observe()
    native_calls = 0 if native is None else native.calls-calls_before
    if native_calls != model_steps:
        raise AssertionError('not every declared Session step executed through the native backend')
    before_reset = snapshot(owner)
    pilot.press('AC')
    reset = adapter.observe()
    if reset.lcd['value'] != 0:
        raise AssertionError('real xcalc cleanup reset did not reach zero')
    delivered = sum(d['dispatched'] for d in dispatches)
    reads = adapter.lcd.reads-before_reads
    clicks = pilot.presses-before_clicks
    if clicks != 2 + reads + delivered:
        raise AssertionError('actual click ledger differs from setup/readback/task clicks')
    result = dict(case=case['id'], goal=asdict(goal), arm=arm, session_id=owner.session_id,
                  completed=bool(owner.state[2]), failed=bool(owner.state[3]),
                  pending=owner.pending is not None, final_owner=before_reset,
                  actual_final_lcd=final_observation.lcd, reset=reset.lcd,
                  initial_frame_revision=initial.frame.revision, final_frame_revision=final_observation.frame.revision,
                  proposals=owner.attempts, dispatch_attempts=len(dispatches), delivered_task_clicks=delivered,
                  suppressed_dispatches=sum(d['explicit_suppression'] for d in dispatches),
                  selection_clicks=reads, reset_clicks=2, total_left_clicks=clicks,
                  withheld_conditions=withheld, expired_revalidation_rejected=expired,
                  native_forward_calls=native_calls, expected_native_forward_calls=model_steps,
                  elapsed_seconds=(time.monotonic_ns()-start)/1e9)
    emit(dict(operation='trial_result', result=result))
    return result


def run(output, parent_build, child_build):
    legacy.private()
    protocol = json.loads((HERE/'PROTOCOL.json').read_bytes())
    output = Path(output)
    models, backends, bindings = {}, {}, {}
    for name, directory in [('parent', parent_build), ('child', child_build)]:
        raw = (HERE/'fixtures'/f'{name}_model.json').read_bytes()
        if digest(raw) != protocol[f'{name}_model_sha256']:
            raise ValueError('frozen model changed')
        model = Model.loads(raw)
        if model.identity != protocol[f'{name}_model_id']:
            raise ValueError('wrong model identity')
        directory = Path(directory).resolve(strict=True)
        for file, expected in protocol['native_artifacts'][name].items():
            if digest((directory/file).read_bytes()) != expected:
                raise ValueError('wrong frozen native package')
        backend = NativeIntegerCell(directory)
        if backend.weights != model.program:
            raise ValueError('native weights do not match frozen model')
        models[name+'_native'], backends[name+'_native'] = model, backend
        bindings[name] = dict(model_id=model.identity, artifact_sha256=backend.receipt['artifact_sha256'],
                              program_id=backend.weights.identity, directory=str(directory))
    if models['parent_native'].point_bytes != models['child_native'].point_bytes:
        raise AssertionError('point-head inheritance changed')
    results, layout_costs = [], []
    context = {'phase':'calibration'}
    start = time.monotonic_ns()
    with (output/'TRACE.jsonl').open('wb') as log:
        def emit(record):
            log.write(canonical(dict(context=context.copy(), **record)))
            log.flush()
        lcd = None
        for layout_index, layout in enumerate(protocol['layouts']):
            context = dict(phase='layout', layout=layout['id'])
            with legacy.session(layout['x'], layout['y'], layout['geometry']) as pilot:
                first_clicks = pilot.presses
                if lcd is None:
                    lcd = LCD(pilot, emit)
                calibration_clicks = pilot.presses-first_clicks
                adapter = Adapter(pilot, lcd, emit)
                base_clicks = pilot.presses
                for case_index, case in enumerate(protocol['cases']):
                    arms = protocol['arms']
                    arms = arms[case_index%3:]+arms[:case_index%3]
                    if layout_index:
                        arms = arms[::-1]
                    for arm in arms:
                        context = dict(phase='trial', layout=layout['id'], case=case['id'], arm=arm)
                        emit(dict(operation='trial_start'))
                        result = trial(adapter, case, arm, models, backends, protocol, emit)
                        result['layout'] = layout['id']
                        results.append(result)
                        (output/'PARTIAL_RESULTS.json').write_bytes(canonical(results))
                measured = pilot.presses-base_clicks
                declared = sum(r['total_left_clicks'] for r in results if r['layout'] == layout['id'])
                if measured != declared:
                    raise AssertionError('layout click aggregate mismatch')
                layout_costs.append(dict(layout=layout['id'], window_size=list(pilot.window[2:4]),
                    lcd_size=list(pilot.lcd[2:4]), calibration_left_clicks=calibration_clicks,
                    task_trial_left_clicks=measured, all_left_clicks=pilot.presses))
    raw = dict(schema=protocol['schema'], protocol_sha256=digest((HERE/'PROTOCOL.json').read_bytes()),
        bindings=bindings, glyph_codebook_sha256=lcd.fingerprint, layout_costs=layout_costs,
        cases=results, trace_sha256=digest((output/'TRACE.jsonl').read_bytes()),
        elapsed_seconds=(time.monotonic_ns()-start)/1e9, automatic_reruns=0,
        claimed_scope='private xcalc fixed-object execution; not general vision, language, device control, or foundation completion')
    (output/'RESULTS.json').write_bytes(canonical(raw))
    return raw


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--parent-native', required=True)
    parser.add_argument('--child-native', required=True)
    args = parser.parse_args()
    try:
        result = run(args.output, args.parent_native, args.child_native)
        print(json.dumps(dict(trials=len(result['cases']), elapsed_seconds=result['elapsed_seconds'],
                              trace_sha256=result['trace_sha256']), sort_keys=True))
    except Exception as exc:
        Path(args.output, 'FAILURE.json').write_bytes(canonical(dict(type=type(exc).__name__, message=str(exc),
            traceback=traceback.format_exc(), automatic_rerun=False)))
        raise
