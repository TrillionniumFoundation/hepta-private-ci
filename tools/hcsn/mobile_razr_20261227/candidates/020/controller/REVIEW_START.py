#!/usr/bin/env python3
"""Review a saved Start image; optionally recapture and dispatch its unchanged UI once.
Default review is HOST-only. --execute-reviewed-start requires the exact reviewed
inspection, whole PNG hash and review facts; it never retries capture or input.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import types

sys.dont_write_bytecode = True
ROOT = Path('/home/qq/hepta-razr-final-e20-20261229/controller568766020-r1/controller')


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(',', ':')).encode('utf-8')).hexdigest()


def read_state(d, session):
    state = json.loads(d.regular(session/'STATE.json'))
    d.activation_api().require_product(state)
    d.need(state.get('host_boot') == Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
           'saved inspection belongs to another HOST boot')
    d.need(not state.get('released') and not state.get('start_attempted')
           and not state.get('general_start_dispatch_attempted'),
           'session already released or Start attempted; only observe the original attempt')
    d.need(not state.get('physical_change_latched'), 'previous isolation check failed')
    d.need(type(state.get('instruction')) is str and
           hashlib.sha256(state['instruction'].encode()).hexdigest() == state.get('instruction_sha256'),
           'original owner instruction changed')
    return state


def read_inspection(d, state, record):
    d.need(type(record) is dict and record == state.get('latest_inspection')
           and record['sha256'] not in state['used_inspections'],
           'reviewed inspection is not the current unconsumed inspection')
    receipt = json.loads(d.read_reference(record))
    d.need(receipt.get('schema') == 'hepta.ordinary-ui-inspection.v1' and
           all(receipt[k] == state[k] for k in
               ('session_id', 'task', 'generation', 'display_id', 'apk_sha256', 'host_boot', 'phone_boot')),
           'saved inspection identity changed')
    d.need(0 <= time.monotonic() - receipt['observed_host_monotonic'],
           'saved inspection HOST clock is in the future')
    d.read_reference(receipt['frame'])
    observation = json.loads(d.read_reference(receipt['observation']))
    return receipt, observation


def review_facts(d, state, observation, business_seconds):
    d.require_start_ui(observation, state)
    nodes = d.focused(observation, state)
    rows = [n for n in nodes if n.get('text') == '开始任务'
            and n.get('enabled') is True and n.get('visible') is True
            and (n.get('clickable') is True or n.get('checkable') is True)]
    d.need(len(rows) == 1, 'one enabled Start must be visible in the reviewed frame')
    target = rows[0]
    match = re.fullmatch(r'(-?\d+) (-?\d+) (-?\d+) (-?\d+)', str(target.get('bounds')))
    d.need(match is not None, 'exact current Start bounds unavailable')
    left, top, right, bottom = map(int, match.groups())
    x, y = (left+right)//2, (top+bottom)//2
    selected = d.selected_button(observation, state, '开始任务', x, y, target.get('id'))
    requested_budget = None
    visible_budget = None
    if state.get('selection_mode') == 'general':
        requested_budget = d.general_budget_for_seconds(business_seconds)
        visible = [d.general_task_budget(d.GENERAL_BUDGET_LABELS[n['text']]) for n in nodes
                   if n.get('visible') is True and n.get('text') in d.GENERAL_BUDGET_LABELS]
        d.need(len(visible) <= 1, 'more than one initial task budget is visible')
        visible_budget = visible[0] if visible else None
        d.need(visible_budget is None or visible_budget == requested_budget,
               'reviewed App task budget differs from requested business seconds')
    return dict(
        scope={k: state.get(k) for k in ('session_id', 'task', 'generation', 'display_id',
            'host_boot', 'phone_boot', 'apk_sha256', 'version_code', 'version_name',
            'host_started_monotonic')},
        instruction=state['instruction'], instruction_sha256=state['instruction_sha256'],
        target_package=state['target_package'], target_user=state['target_user'],
        selection_mode=state['selection_mode'],
        runtime_assertions={k: state.get(k) for k in ('expected_profile', 'expected_compute')},
        runtime_readiness=[{k: n.get(k) for k in ('window_id', 'package', 'class', 'id',
            'text', 'description', 'bounds', 'visible')} for n in nodes if d.start_readiness_visible(n, state)],
        windows=[{k: w.get(k) for k in ('id', 'display_id', 'focused', 'active', 'title')}
                 for w in observation['windows']],
        target=selected, selected_point=dict(x=x, y=y), business_seconds=business_seconds,
        requested_task_budget=requested_budget, visible_task_budget=visible_budget)


def tap_argv(driver, session, record, receipt, facts):
    point = facts['selected_point']
    argv = ['/usr/bin/python3', '-I', '-B', str(driver), 'tap', '--session', str(session),
        '--inspection', record['path'], '--frame-sha256', receipt['frame']['sha256'],
        '--text', '开始任务', '--x', str(point['x']), '--y', str(point['y']), '--start-task',
        '--business-seconds', str(facts['business_seconds'])]
    if facts['target'].get('id'):
        argv += ['--node-id', facts['target']['id']]
    return argv


def execute_once(argv):
    process = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True)
    stdout = process.stdout.decode('utf-8', 'strict')
    try:
        value = json.loads(stdout)
    except ValueError:
        value = None
    return dict(returncode=process.returncode, record=value, stdout_original=stdout,
                stderr_original=process.stderr.decode('utf-8', 'strict'))


def refresh_and_start(d, args, state, record, receipt, old_facts, invoke=execute_once):
    # The old image is a review reference only. It never supplies a new input
    # deadline: capture creates an ordinary new inspection under the same lease.
    d.need(args.reviewed_inspection is not None and str(args.reviewed_inspection) == record['path'],
           'explicit original reviewed inspection required')
    d.need(args.reviewed_frame_sha256 == receipt['frame']['sha256'], 'reviewed whole PNG hash differs')
    d.need(args.reviewed_facts_sha256 == digest(old_facts), 'reviewed owner/runtime/button facts differ')
    d.require_business_admission(state, {'task_budget': old_facts['requested_task_budget']}, args.business_seconds)
    capture_argv = ['/usr/bin/python3', '-I', '-B', str(args.driver), 'capture', '--session', str(args.session)]
    result = dict(schema='hepta.reviewed-fresh-start.v1', session=str(args.session),
        reviewed_inspection=record, reviewed_frame=receipt['frame'], reviewed_facts_sha256=digest(old_facts),
        automatic_retry=False, capture_invocations=1, tap_invocations=0, start_dispatched=False,
        capture=invoke(capture_argv), tap=None, image_review_required=True)
    captured = result['capture']
    if captured['returncode'] != 0 or not isinstance(captured.get('record'), dict) or captured['record'].get('passed') is not True:
        result['outcome'] = 'CAPTURE_FAILED_NO_TAP'
        return result, 2
    fresh_state = read_state(d, args.session)
    fresh_record = captured['record'].get('inspection')
    d.need(fresh_record != record, 'fresh capture must create a different inspection')
    fresh, observation = read_inspection(d, fresh_state, fresh_record)
    result.update(fresh_inspection=fresh_record, fresh_frame=fresh['frame'], fresh_observation=fresh['observation'])
    if fresh['frame']['sha256'] != receipt['frame']['sha256']:
        result['outcome'] = 'REVIEW_REQUIRED_CHANGED_FRAME'
        return result, 3
    try:
        fresh_facts = review_facts(d, fresh_state, observation, args.business_seconds)
    except (ValueError, RuntimeError, KeyError, TypeError) as error:
        result.update(outcome='REVIEW_REQUIRED_CHANGED_FACTS', facts_error=type(error).__name__+': '+str(error))
        return result, 3
    result['fresh_facts_sha256'] = digest(fresh_facts)
    if fresh_facts != old_facts:
        result['outcome'] = 'REVIEW_REQUIRED_CHANGED_FACTS'
        return result, 3
    d.require_business_admission(fresh_state, {'task_budget': fresh_facts['requested_task_budget']}, args.business_seconds)
    d.require_tap_review_lifetime(fresh_state, fresh)
    argv = tap_argv(args.driver, args.session, fresh_record, fresh, fresh_facts)
    result.update(tap_argv=argv, tap_invocations=1, image_review_required=False)
    result['tap'] = invoke(argv)  # One original normal driver tap; no retry branch.
    tap = result['tap']
    record_value = tap.get('record') if isinstance(tap.get('record'), dict) else {}
    result['start_dispatched'] = True if record_value.get('tap_dispatched') is True else None
    result['outcome'] = 'ORIGINAL_TAP_RETURNED' if tap['returncode'] == 0 else 'ORIGINAL_TAP_FAILED_OR_UNCERTAIN'
    result['runtime_live_admission_performed_by_original_driver'] = True
    return result, 0 if tap['returncode'] == 0 and record_value.get('passed') is True else 2


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--session', type=Path, required=True)
    ap.add_argument('--driver', type=Path, default=ROOT/'source/ordinary_task_driver.py')
    ap.add_argument('--business-seconds', type=int, default=300)
    ap.add_argument('--execute-reviewed-start', action='store_true')
    ap.add_argument('--reviewed-inspection', type=Path)
    ap.add_argument('--reviewed-frame-sha256')
    ap.add_argument('--reviewed-facts-sha256')
    args = ap.parse_args()
    driver = args.driver
    if driver != ROOT/'source/ordinary_task_driver.py':
        raise ValueError('only this bound controller is supported')
    binding = json.loads((ROOT/'BINDING.json').read_bytes())
    raw = driver.read_bytes()
    pin = binding['sources']['source/ordinary_task_driver.py']
    if len(raw) != pin['bytes'] or hashlib.sha256(raw).hexdigest() != pin['sha256']:
        raise ValueError('driver differs from its binding')
    d = types.ModuleType('hepta_start_review')
    d.__file__ = str(driver)
    exec(compile(raw, str(driver), 'exec'), d.__dict__)
    d.load_protocol()
    session = args.session
    d.need(session.is_absolute() and session.resolve() == session and session.parent == driver.parent/'sessions',
           'existing own session path required')
    state = read_state(d, session)
    record = state.get('latest_inspection')
    receipt, observation = read_inspection(d, state, record)
    try:
        facts = review_facts(d, state, observation, args.business_seconds)
    except (ValueError, RuntimeError, KeyError, TypeError) as error:
        if args.execute_reviewed_start:
            raise
        print(json.dumps(dict(host_only=True, phone_operations=0, start_dispatched=False,
            session=str(session), inspection=record, frame=receipt['frame'],
            observation=receipt['observation'], start_argv=None, image_review_required=True,
            message=type(error).__name__+': '+str(error)), ensure_ascii=False))
        return 0
    if args.execute_reviewed_start:
        d.need(sys.flags.isolated == 1 and sys.dont_write_bytecode and not sys.flags.optimize,
               'use python3 -I -B')
        d.need(Path(__file__).resolve().parent == ROOT, 'bound wrapper path required')
        delivery = json.loads(d.regular(ROOT/'DELIVERY.json'))
        d.need(delivery.get('passed') is True and delivery['review_helper'] == d.reference(Path(__file__)),
               'executing review helper differs from completed HOST publication')
        result, status = refresh_and_start(d, args, state, record, receipt, facts)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        return status
    d.need(not any((args.reviewed_inspection, args.reviewed_frame_sha256, args.reviewed_facts_sha256)),
           'review binding arguments require explicit --execute-reviewed-start')
    d.require_business_admission(state, {'task_budget': facts['requested_task_budget']}, args.business_seconds)
    age = time.monotonic() - receipt['observed_host_monotonic']
    refresh_argv = ['/usr/bin/python3', '-I', '-B', str(ROOT/'REVIEW_START.py'),
        '--session', str(session), '--business-seconds', str(args.business_seconds),
        '--execute-reviewed-start', '--reviewed-inspection', record['path'],
        '--reviewed-frame-sha256', receipt['frame']['sha256'], '--reviewed-facts-sha256', digest(facts)]
    print(json.dumps(dict(host_only=True, phone_operations=0, start_dispatched=False,
        session=str(session), display_id=state['display_id'], receipt_age_seconds=age,
        inspection=record, frame=receipt['frame'], observation=receipt['observation'],
        capture_argv=['/usr/bin/python3', '-I', '-B', str(driver), 'capture', '--session', str(session)],
        fresh_capture_required=True, start_argv=refresh_argv, image_review_required=True,
        review_facts=facts, review_facts_sha256=digest(facts),
        target=facts['target'], selected_point=facts['selected_point'],
        requested_task_budget=facts['requested_task_budget'], visible_task_budget=facts['visible_task_budget'],
        original_helper_seconds_remaining=900-(time.monotonic()-state['host_started_monotonic']),
        runtime_live_admission_still_required=True, saved_budget_live_admission_still_required=True,
        start_argv_performs_fresh_capture_and_exact_review_comparison=True), ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
