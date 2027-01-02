#!/usr/bin/env python3
"""Fixed continuation of the failed Calculator032 recovery.

check-host and verify-proof are HOST-only. Only root executes phone modes.
The original failed result is immutable; this file establishes a separate chain.
"""
import argparse
import base64
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import stat
import sys
import time
import traceback
import types
import uuid

ROOT = Path('/home/qq/hepta-razr-7981e29f-recovery-r1/r4')
R3_SOURCE = ROOT.parent / 'r3/continue_recovery032.py'
R3_SOURCE_PIN = (35468, '70e15c6032a1cd095c8a6de24fa53a73afce5bd1a68ee7cece07ceb491bf23ab')
QUALIFIED_PREFLIGHT = ROOT.parent / 'r3/preflight-RESULT.json'
QUALIFIED_PREFLIGHT_PIN = (228050, '518f92c16f88cb4d86ab2c378f744e579db72ebc8525cd6d9d7b5578921c81e3')
LOCK_FAILURE = ROOT.parent / 'r3/remove-RESULT.json'
LOCK_FAILURE_PIN = (3961, '6dd37d24babf60b540e6e815a0cf79f9905a35e4990715969982b1aa5e5abf16')
FAILED_PREFLIGHT = ROOT.parent / 'preflight-RESULT.json'
FAILED_PREFLIGHT_PIN = (84909, '8eaa96e4f6bed30704f1e500ddde6c985ac634fac3df255c17c897b0cc0bcdd3')
OLD_SOURCE_PIN = (29544, 'b6a04244667957ad754e11988bca75415aa7e4fd6c9b2010003bdad70a42cf8a')
WRAPPER = Path('/home/qq/hepta-razr-d1b5e200-r8-calculator032-management-r1/operator-r1/calculator032_emergency_candidate.py')
WRAPPER_PIN = (53615, '3639cf0b7b8cb0d32ba213f7b32d80a29540aa1813e78f4a2c2d7c6d80090e14')
SIGNAL = WRAPPER.parent / 'SIGNAL-RESULT.json'
SIGNAL_PIN = (140773, '530b5955e17b43e099af8d4ecaac923cca4f9af2d2a0a7268d00c1926e7ee763')
R2_SOURCE = ROOT.parent / 'r2/continue_recovery032.py'
R2_SOURCE_PIN = (33234, 'f9ec1d582cf800384815ee2ce0ddc17a6f0a77366391c549bedbe3a91e2397da')
R2_FAILED = ROOT.parent / 'r2/preflight-RESULT.json'
R2_FAILED_PIN = (118276, 'b08133e9b061064f3cdea06f98df2aa8722956c4a652ff1927cd64ae14a4d31b')
R2_RECEIPT = ROOT.parent / 'r2/preflight/commands/0014-fixed-dormant3875-preflight.stdout'
R2_RECEIPT_PIN = (817, 'b1f4ba65006876e506281b41c8ef26e84a554694a9a0db2f98ce5d13da93ae4d')
BUILD = ROOT.parent / 'r3/helper-r2/build/RESULT.json'
BUILD_PIN = (11133, 'b65c840e4e90b5313089c2ff9d36854f39af95f448073f75e1d89e6f2517e1e4')
DEX_BYTES = 28440
ORIGINAL_REMOTE = '/data/local/tmp/hepta-calculator032-dormant3875-r8-r1'
ORIGINAL_DEX = ORIGINAL_REMOTE + '/probe.dex'
ORIGINAL_DEX_SHA = '050fa43b671cf27cfee2096b10bb7806e86b88c46bb1f70853af67e9441920fe'
DEX_SHA = '0c7c6fef948b36fd3306acffdc08057b5883f5c766566892722c381ac87cb452'
REMOTE = '/data/local/tmp/hepta-calculator032-dormant3875-7981e29f-r3'
DEX = REMOTE + '/probe.dex'
CLAIM = ORIGINAL_REMOTE + '/REMOVE-ATTEMPT.json'
CLASS = 'org.trillionnium.hepta.tools.FixedRecent3875'
SCHEMA = 'hepta.calculator032.dormant-and-journal-continuation.v4'
EXPECTED_RECENT = {
    'task_id': 3875, 'dump_task_token': 'd97d2d3',
    'affinity': '1010383:com.motorola.cn.calculator', 'user_id': 10,
    'full_uid': 1010383, 'root_task_id': 3875, 'last_display_id': 1059,
    'activity_component': 'com.motorola.cn.calculator/com.motorola.cn.calculator.Calculator',
    'base_component': 'com.motorola.cn.calculator/com.motorola.cn.calculator.Calculator',
    'base_flags': 402653184,
}


def need(ok, code):
    if not ok:
        raise RuntimeError('CONTINUE032_' + code)


def read_exact(path, pin):
    path = Path(path)
    a = path.lstat()
    need(path.is_absolute() and path.resolve() == path and stat.S_ISREG(a.st_mode)
         and a.st_nlink == 1, 'REGULAR_INPUT')
    data = path.read_bytes()
    z = path.lstat()
    need((a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns) ==
         (z.st_dev, z.st_ino, z.st_size, z.st_mtime_ns), 'UNCHANGED_INPUT')
    need((len(data), hashlib.sha256(data).hexdigest()) == pin, 'EXACT_INPUT_PIN')
    return data


def verify_build_references(m, value):
    """The pinned Android SDK JAR exceeds the original generic 24 MiB cap."""
    references = []
    def visit(row):
        if type(row) is dict:
            if set(row) == {'path', 'bytes', 'sha256'}:
                references.append(row)
            else:
                for child in row.values():
                    visit(child)
        elif type(row) is list:
            for child in row:
                visit(child)
    visit(value)
    need(references, 'COMPLETE_BUILD_REFERENCES')
    for row in references:
        need(type(row['bytes']) is int and 0 <= row['bytes'] <= 64 * 1024 * 1024,
             'BOUNDED_PINNED_BUILD_REFERENCE')
        data = m.raw(Path(row['path']), row['sha256'], maximum=64 * 1024 * 1024)
        need(len(data) == row['bytes'], 'EXACT_BUILD_REFERENCE_SIZE')
    return len(references)


def load():
    # The frozen r2 HOST loader replays the original failed signal and r1 staging.
    legacy = types.ModuleType('frozen_continuation_r2')
    legacy.__file__ = str(R2_SOURCE)
    exec(compile(read_exact(R2_SOURCE, R2_SOURCE_PIN), str(R2_SOURCE), 'exec'), legacy.__dict__)
    m, deps, prior, original = legacy.load()
    failed = m.parse(read_exact(R2_FAILED, R2_FAILED_PIN))
    need(failed['passed'] is False and failed['resources_released'] is False
         and failed['cleanup_known'] is False and failed['journal_retired'] is False
         and failed['source'] == m.ref(R2_SOURCE) and failed['helper_dispatch_attempted'] is True
         and failed['error'] == 'RuntimeError: fixed-dormant3875-preflight: return=70; no automatic retry'
         and 'helper' not in failed, 'FROZEN_READONLY_R2_FAILURE')
    commands = m.command_refs(R2_FAILED.parent / 'preflight', 'fixed-dormant3875-preflight')
    command = m.parse(m.checkref(commands['command']))
    raw_receipt = read_exact(R2_RECEIPT, R2_RECEIPT_PIN)
    receipt = m.parse(raw_receipt)
    w = deps[0]
    expected = w.WIRELESS_ADB + ['shell', '-T', w.GUARD_PREFIX + 'exec ' + shlex.join([
        'run-as', 'org.trillionnium.hepta.local', 'su', '-c',
        legacy.helper_script('--preflight-readonly', failed['emergency_deadline_ms'])])]
    need(command['argv'] == expected and command['exit_code'] == 70 and command['automatic_retry'] is False
         and m.checkref(commands['stdout']) == raw_receipt and m.checkref(commands['stderr']) == b'',
         'EXACT_R2_FAILED_READ_COMMAND')
    need(receipt['passed'] is False and receipt['mode'] == '--preflight-readonly'
         and receipt['dex_sha256'] == ORIGINAL_DEX_SHA and receipt['dex_path'] == ORIGINAL_DEX
         and receipt['error'] == 'java.lang.IllegalStateException: DORMANT3875_COMPLETE_RECENTS'
         and receipt['exit_code_requested'] == 70, 'EXACT_R2_EOF_FAILURE')
    for flag in ('claim_attempted', 'claim_durable', 'remove_attempted', 'remove_returned', 'remove_result'):
        need(receipt[flag] is False, 'R2_NO_MUTATION_' + flag)
    legacy.verify_dormant_pairs(m, deps, failed['before'])
    m.result_refs(failed)
    build = m.parse(read_exact(BUILD, BUILD_PIN))
    need(build['schema'] == 'hepta.calculator032.dormant3875.eof-host-build.v1'
         and build['passed'] is True and build['phone_calls'] == 0 and build['android_execution'] is False
         and build['original_build'] == m.ref(legacy.BUILD), 'PINNED_EOF_HELPER_BUILD')
    need(build['artifact']['bytes'] == DEX_BYTES and build['artifact']['sha256'] == DEX_SHA,
         'EXACT_EOF_HELPER_DEX')
    need([x['label'] for x in build['commands']] ==
         ['javac', 'compile-regression', 'actual-binder-eof-regression', 'd8']
         and all(x['exit_code'] == 0 for x in build['commands'])
         and build['host_tests']['passed'] is True and build['host_tests']['positive'] == 2
         and build['host_tests']['expected_refusals'] == 2, 'ACTUAL_BOUNDED_EOF_REGRESSION')
    verify_build_references(m, build)
    verify_resume_evidence(m, deps)
    return m, deps, prior, build


def verify_resume_evidence(m, deps):
    read_exact(R3_SOURCE, R3_SOURCE_PIN)
    failed = m.parse(read_exact(LOCK_FAILURE, LOCK_FAILURE_PIN))
    need(failed['source'] == m.ref(R3_SOURCE) and failed['passed'] is False
         and failed['resources_released'] is False and failed['cleanup_known'] is False
         and failed['journal_retired'] is False
         and failed['error'] == 'RuntimeError: bounded operation lock wait expired',
         'EXACT_R3_BEFORE_PHONE_LOCK_FAILURE')
    for key in ('installed_before', 'active_before', 'before', 'helper_dispatch_attempted',
                'helper', 'admission', 'archive_dispatch_attempted', 'native_archive'):
        need(key not in failed, 'LOCK_FAILURE_PRECEDES_PHONE_' + key)
    wait = failed['operation_lock_wait']
    need(wait['finished_host_monotonic'] >= wait['deadline_host_monotonic']
         and wait['deadline_host_monotonic'] > wait['started_host_monotonic']
         and wait['original_deadline_extended'] is False and wait['phone_commands_retried'] is False,
         'ORIGINAL_BOUNDED_LOCK_FAILURE')
    directory = LOCK_FAILURE.parent / 'remove'
    need(directory.is_dir() and directory.resolve() == directory
         and sorted(x.name for x in directory.iterdir()) == ['RESULT.json'],
         'FAILED_REMOVE_DIRECTORY_HAS_NO_PHONE_LOGS')
    need(m.ref(directory / 'RESULT.json')['sha256'] == LOCK_FAILURE_PIN[1],
         'IDENTICAL_R3_LOCK_FAILURE_COPIES')
    qualified = m.parse(read_exact(QUALIFIED_PREFLIGHT, QUALIFIED_PREFLIGHT_PIN))
    need(qualified['schema'] == 'hepta.calculator032.dormant-and-journal-continuation.v3.preflight'
         and qualified['source'] == m.ref(R3_SOURCE) and qualified['passed'] is True
         and qualified['resources_released'] is False and qualified['journal_retired'] is False,
         'PRESERVED_SUCCESSFUL_R3_PREFLIGHT')
    verify_helper(m, deps, qualified['helper'], False)
    verify_dormant_pairs(m, deps, qualified['before'])
    verify_dormant_pairs(m, deps, qualified['after'])
    need(qualified['before']['outside'] == qualified['after']['outside'],
         'QUALIFIED_PREFLIGHT_PRESERVED_OTHER_RESOURCES')
    m.result_refs(qualified)
    m.result_refs(failed)


def dormant_projection(m, parsed, raw_recent, ps, o=None, state=None):
    """Pre-removal projection only; explicitly preserves presence of the recent."""
    need(parsed['tasks']['internal'].get('3875') == EXPECTED_RECENT,
         'EXACT_DORMANT_RECENT_FIELDS')
    text = raw_recent.decode('utf-8', 'strict')
    starts = list(re.finditer(r'(?m)^  \* Recent #[0-9]+: Task\{[^\n]+\}\n', text))
    blocks = [text[x.start():starts[i + 1].start() if i + 1 < len(starts) else len(text)]
              for i, x in enumerate(starts)]
    targets = [x for x in blocks if re.match(r'^  \* Recent #[0-9]+: Task\{d97d2d3 #3875 ', x)]
    need(len(targets) == 1, 'ONE_ORIGINAL_RECENT_BLOCK')
    target = targets[0]
    exact_lines = [
        '    userId=10 effectiveUid=u10a383 mCallingUid=0 mUserSetupComplete=false mCallingPackage=com.android.shell mCallingFeatureId=null',
        '    affinity=1010383:com.motorola.cn.calculator',
        '    autoRemoveRecents=false isPersistable=true activityType=1',
        '    Activities=[]',
        '    mRootProcess=ProcessRecord{8f69b3b 17726:com.motorola.cn.calculator/u10a383}',
        '    taskId=3875 rootTaskId=3875',
        '    isPerceptible=false',
        '    lastDisplayId=1059',
    ]
    lines = target.splitlines()
    for line in exact_lines:
        label = line.strip().split('=', 1)[0] + '='
        need(lines.count(line) == 1 and sum(x.strip().startswith(label) for x in lines) == 1,
             'EXACT_DORMANT_' + label)
    need(len(re.findall(r'(?m)^    lastActiveTime=953531488 \(inactive for [0-9]+s\)$', target)) == 1,
         'ORIGINAL_LAST_ACTIVE')
    adjusted = copy.deepcopy(parsed)
    del adjusted['tasks']['internal']['3875']
    outside = m.validate_census(adjusted, ps, o, state, True)
    return {'dormant_recent_present': True, 'resources_released': False,
            'dormant_recent': dict(EXPECTED_RECENT), 'outside': outside}


def dormant_pairs(m, deps, phone, out, label, baseline=None):
    w, o, b, state, *_ = deps
    deadline = time.monotonic() + 8
    waves = []
    roles = ['windows-before', 'window-details', 'windows', 'activities', 'displays',
             'recents', 'power-inventory', 'power', 'processes']
    for wave in (1, 2):
        name = label + '-' + str(wave)
        parsed, ps = b.release_absence_census(phone, out, name, deadline)
        raw = {role: m.ref(out / (name + '-' + role + '.txt')) for role in roles}
        value = dormant_projection(m, parsed, m.checkref(raw['recents']), ps, o, state)
        if baseline is None:
            baseline = value['outside']
        need(value['outside'] == baseline, 'UNCHANGED_IMMEDIATE_UNRELATED_RESOURCES')
        for display in (1058, 1059, 1060):
            m.require_window_absence(b, m.checkref(raw['window-details']), display)
        batch = m.parse(m.raw(out / (name + '-batch.json')))
        command = m.command_refs(out, name + '-batch')
        waves.append({'wave': wave, 'parsed': m.ref(out / (name + '-parsed.json')),
                      'batch': m.ref(out / (name + '-batch.json')), 'raw': raw, **command})
        need(batch['command_count'] == 9 and batch['input_commands'] == 0
             and batch['deadline_extended'] is False
             and batch['finished_host_monotonic'] < deadline, 'BOUNDED_FULL_CENSUS')
        if wave == 1:
            time.sleep(min(.2, max(0, deadline - time.monotonic())))
    return {'waves': waves, 'outside': baseline, 'window_seconds': 8,
            'deadline_extended': False, 'dormant_recent_present': True,
            'resources_released': False, 'last_finished_host_monotonic': time.monotonic()}


def verify_dormant_pairs(m, deps, value):
    w, o, b, state, *_ = deps
    need(value['window_seconds'] == 8 and value['deadline_extended'] is False
         and value['dormant_recent_present'] is True and value['resources_released'] is False
         and len(value['waves']) == 2, 'DORMANT_PAIR_SCOPE')
    roles = ['windows-before', 'window-details', 'windows', 'activities', 'displays',
             'recents', 'power-inventory', 'power', 'processes']
    deadline = None
    for number, wave in enumerate(value['waves'], 1):
        need(wave['wave'] == number and set(wave['raw']) == set(roles), 'COMPLETE_DORMANT_WAVE')
        chunks = [m.checkref(wave['raw'][role]) for role in roles]
        batch = m.parse(m.checkref(wave['batch']))
        command = m.parse(m.checkref(wave['command']))
        now_deadline = batch['deadline_host_monotonic']
        need(batch['command_count'] == 9 and batch['input_commands'] == 0
             and batch['deadline_extended'] is False
             and batch['started_host_monotonic'] < batch['finished_host_monotonic'] < now_deadline
             and 0 < now_deadline - batch['started_host_monotonic'] <= 8
             and (deadline is None or deadline == now_deadline), 'ORIGINAL_CENSUS_WINDOW')
        deadline = now_deadline
        need([len(x) for x in chunks] == batch['output_bytes']
             and [m.sha(x) for x in chunks] == batch['output_sha256'], 'COMPLETE_RAW_BYTES')
        need(command['exit_code'] == 0 and command['automatic_retry'] is False
             and m.checkref(wave['stderr']) == b'', 'REAL_DORMANT_CENSUS')
        nonces = re.findall(r'hepta_release_nonce=([0-9a-f]{32})', command['argv'][-1])
        need(len(nonces) == 1 and b._decode_release_census_batch(m.checkref(wave['stdout']), nonces[0]) == chunks,
             'EXACT_FRAMED_DORMANT_CENSUS')
        script = b._release_census_script(nonces[0], m.BOOT)
        need(command['argv'] == w.WIRELESS_ADB + ['shell', '-T', w.GUARD_PREFIX + 'exec ' + shlex.join(['sh', '-c', script])],
             'ORIGINAL_DORMANT_CENSUS_ARGV')
        parsed = m.parse(m.checkref(wave['parsed']))
        power = b.p.physical_power.parse_snapshot(chunks[4].decode(), chunks[7].decode())
        tasks = b.p.outer_recent.projection(chunks[5], chunks[3], m.BOOT, b.p.strict_main_task_ids)
        physical = m.replay_physical_projection(chunks, b, state)
        need(m.encoded(parsed['power']) == m.encoded(power)
             and m.encoded(parsed['tasks']) == m.encoded(tasks)
             and m.encoded(parsed['physical']) == m.encoded(physical),
             'DORMANT_REPARSED_SOURCE_DATA')
        need(dormant_projection(m, parsed, chunks[5], chunks[8], o, state)['outside'] == value['outside'],
             'DORMANT_OUTSIDE_IDENTICAL')
        for display in (1058, 1059, 1060):
            m.require_window_absence(b, chunks[1], display)


def original_stage_scripts(m, build):
    data = m.checkref(build['artifact'])
    scripts = ['set -eu; [ "$(id -u)" = 0 ]; umask 077; mkdir ' + shlex.quote(REMOTE)
               + '; set -C; : > ' + shlex.quote(DEX)]
    for start in range(0, len(data), 3072):
        encoded = base64.b64encode(data[start:start + 3072]).decode()
        scripts.append('set -eu; [ ! -L ' + shlex.quote(DEX) + ' ]; printf %s ' + shlex.quote(encoded)
                       + ' | base64 -d >> ' + shlex.quote(DEX))
    scripts.append('set -eu; chmod 600 ' + shlex.quote(DEX) + '; sha256sum ' + shlex.quote(DEX))
    return scripts


def guard_original_stage(m, phone, out):
    script = ('set -eu; [ "$(id -u)" = 0 ]; [ -d ' + shlex.quote(ORIGINAL_REMOTE)
              + ' ]; [ ! -L ' + shlex.quote(ORIGINAL_REMOTE) + ' ]; [ ! -e ' + shlex.quote(CLAIM)
              + ' ]; [ ! -L ' + shlex.quote(CLAIM) + ' ]; [ ! -L ' + shlex.quote(ORIGINAL_DEX)
              + ' ]; sha256sum ' + shlex.quote(ORIGINAL_DEX))
    _, data = m.root_call(phone, script, 'original-stage-shared-claim-readonly', 10)
    need(data == (ORIGINAL_DEX_SHA + '  ' + ORIGINAL_DEX + '\n').encode(), 'EXACT_ORIGINAL_STAGE_NO_CLAIM')
    return {'source_failed_preflight': m.ref(FAILED_PREFLIGHT), 'failed_r2_preflight': m.ref(R2_FAILED),
            'command': m.command_refs(out, 'original-stage-shared-claim-readonly'),
            'stage_writes': 0, 'original_claim_absent': True, 'original_dex_sha256': ORIGINAL_DEX_SHA}


def stage_eof_helper(m, phone, out, build, stage):
    stage.update(artifact=build['artifact'], commands=[], complete=False, original_claim_path=CLAIM)
    scripts = original_stage_scripts(m, build)
    for index, script in enumerate(scripts):
        label = 'stage-eof-' + str(index).zfill(2)
        _, data = m.root_call(phone, script, label, 10)
        stage['commands'].append(m.command_refs(out, label))
        expected = (DEX_SHA + '  ' + DEX + '\n').encode() if index == len(scripts) - 1 else b''
        need(data == expected, 'NEW_FIXED_EOF_STAGE_OUTPUT')
    stage['complete'] = True


def verify_eof_stage(m, deps, build, stage):
    need(stage['artifact'] == build['artifact'] and stage['complete'] is True
         and stage['original_claim_path'] == CLAIM, 'EXACT_EOF_STAGE_SCOPE')
    scripts = original_stage_scripts(m, build)
    need(len(scripts) == len(stage['commands']), 'COMPLETE_EOF_STAGE_COMMANDS')
    w = deps[0]
    for index, (record, script) in enumerate(zip(stage['commands'], scripts)):
        command = m.parse(m.checkref(record['command']))
        expected = w.WIRELESS_ADB + ['shell', '-T', w.GUARD_PREFIX + 'exec ' + shlex.join([
            'run-as', 'org.trillionnium.hepta.local', 'su', '-c', script])]
        stdout = (DEX_SHA + '  ' + DEX + '\n').encode() if index == len(scripts) - 1 else b''
        need(command['argv'] == expected and command['exit_code'] == 0 and command['automatic_retry'] is False
             and m.checkref(record['stdout']) == stdout and m.checkref(record['stderr']) == b'',
             'EXACT_EOF_STAGE_COMMAND')


def outside_delta(old, current):
    changes = []
    def visit(a, b, path):
        if type(a) is not type(b):
            changes.append({'path': path, 'historical': a, 'current': b})
        elif type(a) is dict:
            for key in sorted(set(a) | set(b), key=str):
                if key not in a or key not in b:
                    changes.append({'path': path + '/' + str(key), 'historical': a.get(key), 'current': b.get(key)})
                else:
                    visit(a[key], b[key], path + '/' + str(key))
        elif a != b:
            changes.append({'path': path, 'historical': a, 'current': b})
    visit(old, current, '')
    return changes


def helper_script(mode, deadline, admission=None):
    args = ['app_process', '/system/bin', CLASS, mode, '--deadline-elapsed-ms', str(deadline),
            '--artifact-sha256', DEX_SHA]
    if admission is not None:
        args += ['--admission-sha256', admission]
    return ('set -eu; [ "$(id -u)" = 0 ]; [ ! -L ' + shlex.quote(DEX)
            + ' ]; [ "$(sha256sum ' + shlex.quote(DEX) + ' | cut -d " " -f 1)" = '
            + DEX_SHA + ' ]; unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH; export CLASSPATH='
            + shlex.quote(DEX) + '; exec ' + shlex.join(args))


def verify_helper(m, deps, record, apply):
    w = deps[0]
    command = m.parse(m.checkref(record['command']['command']))
    stdout = m.checkref(record['command']['stdout'])
    receipt = m.parse(m.checkref(record['receipt']))
    mode = '--remove-fixed3875-once' if apply else '--preflight-readonly'
    script = helper_script(mode, record['deadline_elapsed_ms'], record.get('admission_sha256'))
    expected = w.WIRELESS_ADB + ['shell', '-T', w.GUARD_PREFIX + 'exec ' + shlex.join(['run-as', 'org.trillionnium.hepta.local', 'su', '-c', script])]
    need(command['argv'] == expected and command['exit_code'] == 0 and command['automatic_retry'] is False
         and stdout == m.checkref(record['receipt']) and m.checkref(record['command']['stderr']) == b'',
         'ACTUAL_EXACT_HELPER_COMMAND')
    need(receipt['schema'] == 'hepta.calculator032.dormant3875.framework.v1' and receipt['passed'] is True
         and receipt['mode'] == mode and receipt['dex_sha256'] == DEX_SHA
         and receipt['dex_bytes'] == DEX_BYTES and receipt['dex_path'] == DEX
         and receipt['exit_code_requested'] == 0 and receipt['automatic_retry'] is False,
         'ACTUAL_HELPER_RECEIPT')
    for key in ('cleanup_known', 'release_proof', 'journal_retired'):
        need(receipt[key] is False, 'HELPER_NO_RELEASE_CLAIM_' + key)
    for key in ('UI_inputs', 'signals', 'settings_writes', 'app_launches', 'display_actions'):
        need(type(receipt[key]) is int and receipt[key] == 0, 'HELPER_NO_ACTION_' + key)
    need(receipt['started_elapsed_ms'] < receipt['finished_elapsed_ms'] < record['deadline_elapsed_ms']
         and record['deadline_elapsed_ms'] - receipt['started_elapsed_ms'] <= 5000,
         'ACTUAL_HELPER_DEADLINE')
    for key in ('claim_attempted', 'claim_durable', 'remove_attempted', 'remove_returned', 'remove_result'):
        need(receipt[key] is apply, 'HELPER_EXACT_MUTATION_' + key)
    need(receipt['framework_process_and_service_cleanup_possible'] is apply, 'DOCUMENTED_TASK_CLEANUP')
    if apply:
        need(receipt['admission_sha256'] == record['admission_sha256']
             and receipt['after']['recents']['target_present'] is False,
             'REMOVAL_BOUND_TO_ADMISSION')
    for section in ('first', 'before'):
        row = receipt[section]
        need(row['identity']['serial'] == m.SERIAL and row['identity']['boot_id'] == m.BOOT
             and row['identity']['uid'] == 0 and row['recents']['target_present'] is True
             and row['recents']['target_token'] == 'd97d2d3', 'HELPER_ORIGINAL_DORMANT_IDENTITY')
    return receipt


def common_result(m, mode, build):
    return {'schema': SCHEMA + '.' + mode, 'passed': False, 'resources_released': False,
            'cleanup_known': False, 'journal_retired': False,
            'hardware_serial': m.SERIAL, 'phone_boot': m.BOOT, 'apk_sha256': m.APK,
            'task_id': m.TASK, 'generation': m.GEN, 'once_id': m.ONCE,
            'old_owner_pid': 16344, 'old_owner_start_ticks': 95352323, 'inner_display_id': 1059,
            'UI_inputs': 0, 'cleanup_requests_dispatched': 0, 'wrapper_signals': 0,
            'session_state_written': False, 'old_failures_rewritten': False,
            'npu_latch_touched': False, 'business_goal_verified': False, 'automatic_retry': False,
            'source': m.ref(Path(__file__)), 'original_wrapper': m.ref(WRAPPER),
            'qualified_r3_preflight': m.ref(QUALIFIED_PREFLIGHT), 'r3_lock_failure': m.ref(LOCK_FAILURE),
            'original_failed_preflight': m.ref(FAILED_PREFLIGHT), 'failed_r2_preflight': m.ref(R2_FAILED),
            'baseline_policy': 'Fresh complete per-phase baseline; unchanged immediate before/after. Historical differences retained.',
            'original_failed_signal': m.ref(SIGNAL), 'helper_build': m.ref(BUILD),
            'native_build': m.ref(m.NATIVE_ROOT / 'NATIVE-BUILD.json'), 'phone_app_launches': 0}


def verify_admission(m, value):
    admission = m.parse(m.checkref(value['admission']))
    need(admission['source'] == value['source']
         and admission['original_failed_signal'] == value['original_failed_signal']
         and admission['before'] == value['before']
         and admission['before_processes'] == value['before_processes']
         and admission['active_before'] == value['active_before']
         and admission['other_domains_before'] == value['other_domains_before']
         and admission['helper_build'] == value['helper_build']
         and admission['deadline_elapsed_ms'] == value['emergency_deadline_ms']
         and admission['old_failures_rewritten'] is False, 'EXACT_CURRENT_PHASE_ADMISSION')


def execute(mode):
    need(mode in ('remove', 'archive'), 'RESUME_ONLY_REMOVE_OR_ARCHIVE')
    need(Path(__file__).resolve() == ROOT / 'continue_recovery032.py', 'FIXED_CONTINUATION_PATH')
    m, deps, prior, build = load()
    w, o, b, state, journal, native, getter, wm, historic = deps
    if mode in ('remove', 'archive'):
        required = QUALIFIED_PREFLIGHT if mode == 'remove' else ROOT / 'remove-RESULT.json'
        previous = m.parse(read_exact(required, QUALIFIED_PREFLIGHT_PIN) if mode == 'remove' else m.raw(required))
        expected_source = m.ref(R3_SOURCE) if mode == 'remove' else m.ref(Path(__file__))
        need(previous['passed'] is True and previous['source'] == expected_source, 'QUALIFIED_PREVIOUS_PHASE')
        verify_helper(m, deps, previous['helper'], mode == 'archive')
        if mode == 'archive':
            m.verify_pair_files(previous['after'], b, o, state, True, w)
            need(previous['after']['outside'] == previous['before']['outside'], 'REMOVAL_IMMEDIATE_RELEASE_BASELINE')
    out = ROOT / mode
    out.mkdir(mode=0o700)
    result = common_result(m, mode, build)
    m.putnew(ROOT / (mode + '-INTENT.json'), m.encoded(result))
    fd = None
    locked = False
    try:
        identity = b.LOCK.lstat()
        need(stat.S_ISREG(identity.st_mode) and identity.st_nlink == 1 and identity.st_uid == 1000
             and identity.st_gid == 1000 and stat.S_IMODE(identity.st_mode) == 0o600, 'ORIGINAL_OPERATION_LOCK')
        fd = os.open(b.LOCK, os.O_RDWR | os.O_NOFOLLOW)
        result['operation_lock_wait'] = {}
        b.acquire_operation_lock(fd, identity, time.monotonic() + b.OPERATION_LOCK_WAIT_SECONDS,
                                 result['operation_lock_wait'])
        locked = True
        b.operation_lock_identity(fd, identity)
        m.exact(o.SESSION / 'STATE.json', o.STATE_PIN)
        class FixedContinuationPhone(b.Phone):
            def allow(self, command):
                need(command and command[0] in ('getprop', 'cat', 'head', 'dumpsys', 'ps',
                     'sha256sum', 'pm', 'cmd', 'sh', 'run-as'), 'NO_UI_OR_NEW_APP')
                return super().allow(command)
        phone = FixedContinuationPhone(out, fd, copy.deepcopy(state))
        need(type(phone.scripts) is set, 'ORIGINAL_SCRIPT_ALLOWLIST_INITIALIZED')
        phone.original_signal_finished = True
        def domains(label, expect_active):
            io = out / (label + '-domain-io')
            io.mkdir(mode=0o700)
            domain_phone = FixedContinuationPhone(io, fd, copy.deepcopy(state))
            domain_phone.original_signal_finished = True
            return m.private_domains(b, domain_phone, state, io, label, expect_active)
        result['installed_before'] = phone.installed()
        need(result['installed_before']['apk_sha256'] == m.APK, 'ORIGINAL032_PRODUCT')
        data, meta = m.read_journal(phone, b, o, out, 'active-before.json')
        m.unchanged_journal(data, meta)
        result['active_before'] = meta
        if mode == 'preflight':
            result['stage_adoption'] = guard_original_stage(m, phone, out)
            result['stage'] = {}
            stage_eof_helper(m, phone, out, build, result['stage'])
            verify_eof_stage(m, deps, build, result['stage'])
        result['other_domains_before'] = domains('before', True)
        result['before_processes'] = m.processes(phone, b, o, journal, out, 'before', historic, True)
        if mode == 'archive':
            result['removal_result'] = m.ref(ROOT / 'remove-RESULT.json')
            result['before'] = m.pairs(phone, b, o, state, out, 'before', True)
        else:
            result['before'] = dormant_pairs(m, deps, phone, out, 'before')
            verify_dormant_pairs(m, deps, result['before'])
        result['historical_outside_delta'] = outside_delta(prior['before']['outside'], result['before']['outside'])
        api = b.explicit_readonly_api()
        clock = api.device_clock(phone, out, 'dispatch-clock', b.explicit_readonly_context())
        need(clock['boot_count'] == 86, 'ORIGINAL_BOOT_COUNTER')
        result['dispatch_clock'] = clock
        age = time.monotonic() - result['before']['last_finished_host_monotonic']
        need(0 <= age <= 1.5, 'FINAL_HOST_CENSUS_1500MS')
        result['final_census_age_seconds'] = age
        deadline = clock['elapsed_ms'] + 5000
        result['emergency_deadline_ms'] = deadline
        admission = {'schema': SCHEMA + '.' + mode + '.admission', 'source': result['source'],
                     'original_failed_signal': m.ref(SIGNAL), 'before': result['before'],
                     'before_processes': result['before_processes'], 'active_before': result['active_before'],
                     'other_domains_before': result['other_domains_before'], 'helper_build': m.ref(BUILD),
                     'deadline_elapsed_ms': deadline, 'old_failures_rewritten': False}
        m.putnew(out / 'ADMISSION.json', m.encoded(admission))
        result['admission'] = m.ref(out / 'ADMISSION.json')
        age = time.monotonic() - result['before']['last_finished_host_monotonic']
        need(0 <= age <= 1.5, 'FINAL_HOST_CENSUS_1500MS_AFTER_DURABLE_ADMISSION')
        result['final_census_age_at_dispatch_seconds'] = age
        if mode == 'archive':
            nonce = uuid.uuid4().hex
            result['archive_nonce'] = nonce
            result['archive_admission'] = result['admission']
            result['archive_dispatch_attempted'] = True
            _, data = m.native_call(phone, native, '--archive-original-journal-once', nonce, deadline,
                                   result['archive_admission']['sha256'])
            m.putnew(out / 'native-archive.json', data)
            receipt = m.parse(data)
            m.require_archive_receipt(receipt, nonce, result['archive_admission']['sha256'])
            result.update(native_archive=receipt, native_receipt=m.ref(out / 'native-archive.json'),
                          native_command=m.command_refs(out, 'fixed-original-owner-archive'))
        else:
            apply = mode == 'remove'
            helper_mode = '--remove-fixed3875-once' if apply else '--preflight-readonly'
            digest = result['admission']['sha256'] if apply else None
            script = helper_script(helper_mode, deadline, digest)
            result['helper_dispatch_attempted'] = True
            _, data = m.root_call(phone, script, 'fixed-dormant3875-' + mode, 10)
            m.putnew(out / 'helper.json', data)
            result['helper'] = {'receipt': m.ref(out / 'helper.json'),
                                'command': m.command_refs(out, 'fixed-dormant3875-' + mode),
                                'deadline_elapsed_ms': deadline}
            if apply:
                result['helper']['admission_sha256'] = digest
            verify_helper(m, deps, result['helper'], apply)
        result['after_processes'] = m.processes(phone, b, o, journal, out, 'after', historic, True)
        if mode == 'preflight':
            result['after'] = dormant_pairs(m, deps, phone, out, 'after', result['before']['outside'])
        else:
            result['after'] = m.pairs(phone, b, o, state, out, 'after', True, result['before']['outside'])
        result['other_domains_after'] = domains('after', mode != 'archive')
        data, meta = m.read_journal(phone, b, o, out, 'active-after.json', optional=mode == 'archive')
        result['active_after'] = meta
        if mode == 'archive':
            need(data is None and meta.get('missing') is True and meta.get('exit_code') == 40, 'ACTIVE_RETIRED')
            data, meta = m.read_journal(phone, b, o, out, 'archived-original.json', archive=True)
            m.unchanged_journal(data, meta)
            result['archived_original'] = meta
        else:
            m.unchanged_journal(data, meta)
        result['installed_after'] = phone.installed()
        need(result['installed_after'] == result['installed_before'], 'INSTALLED_PRODUCT_PRESERVED')
        m.exact(o.SESSION / 'STATE.json', o.STATE_PIN)
        read_exact(SIGNAL, SIGNAL_PIN)
        read_exact(FAILED_PREFLIGHT, FAILED_PREFLIGHT_PIN)
        read_exact(R2_FAILED, R2_FAILED_PIN)
        read_exact(R2_SOURCE, R2_SOURCE_PIN)
        read_exact(R3_SOURCE, R3_SOURCE_PIN)
        read_exact(LOCK_FAILURE, LOCK_FAILURE_PIN)
        read_exact(QUALIFIED_PREFLIGHT, QUALIFIED_PREFLIGHT_PIN)
        result['passed'] = True
        result['resources_released'] = mode in ('remove', 'archive')
        result['cleanup_known'] = result['journal_retired'] = mode == 'archive'
    except BaseException as error:
        result.update(error=type(error).__name__ + ': ' + str(error), traceback=traceback.format_exc())
    finally:
        if fd is not None:
            if locked:
                fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)
        m.putnew(out / 'RESULT.json', m.encoded(result))
        m.putnew(ROOT / (mode + '-RESULT.json'), m.encoded(result))
    print(json.dumps({'passed': result['passed'], 'cleanup_known': result['cleanup_known'], 'mode': mode,
                      'result': m.ref(ROOT / (mode + '-RESULT.json')), 'error': result.get('error')}, ensure_ascii=False))
    return 0 if result['passed'] else 1


def verify():
    m, deps, prior, build = load()
    w, o, b, state, journal, native, getter, wm, historic = deps
    preflight, removal, archive = [m.parse(m.raw(path)) for path in
                                   (QUALIFIED_PREFLIGHT, ROOT / 'remove-RESULT.json', ROOT / 'archive-RESULT.json')]
    for phase, value in zip(('preflight', 'remove', 'archive'), (preflight, removal, archive)):
        expected_schema = 'hepta.calculator032.dormant-and-journal-continuation.v3' if phase == 'preflight' else SCHEMA
        expected_source = m.ref(R3_SOURCE) if phase == 'preflight' else m.ref(Path(__file__))
        need(value['schema'] == expected_schema + '.' + phase and value['passed'] is True
             and value['source'] == expected_source and value['original_failed_signal'] == m.ref(SIGNAL),
             'EXACT_SUCCESSFUL_CONTINUATION_PHASE')
        m.verify_scope(value)
        verify_admission(m, value)
        m.verify_private_domain(value['other_domains_before'], True, b, state, w)
        m.verify_private_domain(value['other_domains_after'], phase != 'archive', b, state, w)
        m.verify_process_evidence(value['before_processes'], o, historic, True)
        m.verify_process_evidence(value['after_processes'], o, historic, True)
        if phase == 'archive':
            m.verify_pair_files(value['before'], b, o, state, True, w)
        else:
            verify_dormant_pairs(m, deps, value['before'])
            verify_helper(m, deps, value['helper'], phase == 'remove')
        if phase == 'preflight':
            verify_eof_stage(m, deps, build, value['stage'])
            verify_dormant_pairs(m, deps, value['after'])
        else:
            m.verify_pair_files(value['after'], b, o, state, True, w)
        need(value['before']['outside'] == value['after']['outside'], 'IMMEDIATE_UNRELATED_RESOURCES_PRESERVED')
        need(value['historical_outside_delta'] == outside_delta(prior['before']['outside'], value['before']['outside']),
             'HISTORICAL_DIFFERENCES_RETAINED')
        m.unchanged_journal(m.checkref(value['active_before']['file']), value['active_before'])
        if phase != 'archive':
            m.unchanged_journal(m.checkref(value['active_after']['file']), value['active_after'])
        need(value['installed_before'] == value['installed_after'] and value['installed_before']['apk_sha256'] == m.APK,
             'ORIGINAL_APK_PRESERVED')
        m.result_refs(value)
    need(archive['resources_released'] is True and archive['cleanup_known'] is True
         and archive['journal_retired'] is True, 'FINAL_COMPLETE_RELEASE')
    need(archive['removal_result'] == m.ref(ROOT / 'remove-RESULT.json'), 'ARCHIVE_ACTUAL_REMOVAL')
    m.verify_native_command(archive, native, w, archive=True)
    m.require_archive_receipt(archive['native_archive'], archive['archive_nonce'], archive['archive_admission']['sha256'])
    need(archive['native_archive'] == m.parse(m.checkref(archive['native_receipt'])), 'ORIGINAL_ARCHIVE_STDOUT')
    m.unchanged_journal(m.checkref(archive['archived_original']['file']), archive['archived_original'])
    need(archive['active_after'].get('missing') is True and archive['active_after'].get('exit_code') == 40,
         'FINAL_ACTIVE_ABSENT')
    print(json.dumps({'schema': SCHEMA + '.verification', 'passed': True, 'phone_calls': 0,
                      'cleanup_known': True, 'physical_inputs': 0, 'old_failure_preserved': True,
                      'result': m.ref(ROOT / 'archive-RESULT.json')}))
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=['check-host', 'remove-once', 'archive-once', 'verify-proof'])
    args = p.parse_args()
    if args.mode == 'check-host':
        m, _, _, build = load()
        print(json.dumps({'schema': SCHEMA + '.host-check', 'passed': True, 'phone_calls': 0,
                          'helper_artifact': build['artifact'], 'original_failed_signal': m.ref(SIGNAL)}))
        return 0
    if args.mode == 'verify-proof':
        return verify()
    return execute({'remove-once': 'remove', 'archive-once': 'archive'}[args.mode])


if __name__ == '__main__':
    raise SystemExit(main())

