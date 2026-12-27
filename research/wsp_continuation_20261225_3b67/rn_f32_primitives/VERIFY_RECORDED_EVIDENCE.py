#!/usr/bin/env python3
"""Verify the retained RN-F32 q1/q2 bytes; no HIA, oracle, native, or model execution."""
import argparse
import collections
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import sqlite3
import sys
import tempfile
import traceback
import zipfile

sys.dont_write_bytecode = True
ARCHIVE = {'bytes': 1420883, 'sha256': '38626fd610606221a94a9efe5474ee63dcd88ddd81b59a9c3c13867f87225cfa'}
Q1_ARCHIVE = {'bytes': 569595, 'sha256': 'dbcf67cd267305565b0a3e7fe1c2e6f143c46520c1fe928c5fbaa52c11ec16f5'}
Q2_RESULT = {'bytes': 2963, 'sha256': '961e97597fa920d6c7e253044eb83b8afb1cf3f1bb88c16b0f5b3b08712c76d1'}
Q2_PROTOCOL = {'bytes': 51877, 'sha256': 'bc8f50cbbb2c825ac6206fcaefdceac5920855b764b073eeb0bc126b440d8b40'}
Q2_QUALIFY = {'bytes': 19430, 'sha256': 'e6849b452be67ebb880920307f85c6380b18f769e5abc09c9f5707850ad69701'}
MAIN_JOB = '1a2aee5d977-d253-2966e'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def load(raw):
    return json.loads(raw)


def verified_zip(raw, expected):
    require(pin(raw) == expected, 'archive full-byte identity')
    archive = zipfile.ZipFile(io.BytesIO(raw))
    infos = archive.infolist()
    require(len(infos) < 2048 and len({i.filename for i in infos}) == len(infos), 'unique bounded members')
    require(sum(i.file_size for i in infos) <= 64 * 1024 * 1024, 'uncompressed byte bound')
    require(all(not i.is_dir() and not PurePosixPath(i.filename).is_absolute() and
                '..' not in PurePosixPath(i.filename).parts for i in infos), 'ordinary member names')
    require(archive.testzip() is None, 'zip CRC')
    manifest = load(archive.read('ORIGINAL_FILE_MANIFEST.json'))['files']
    require(set(manifest) | {'ORIGINAL_FILE_MANIFEST.json'} == set(archive.namelist()), 'complete manifest')
    for name, identity in manifest.items():
        require(pin(archive.read(name)) == identity, 'manifest identity: ' + name)
    return archive, manifest


def pairs(raw):
    intents, responses = {}, {}
    for row in (load(line) for line in raw.splitlines()):
        require(row['phase'] in ('intent', 'response'), 'no unknown/error journal event')
        target = intents if row['phase'] == 'intent' else responses
        require(row['sequence'] not in target, 'duplicate journal sequence')
        target[row['sequence']] = row
    require(set(intents) == set(responses) == set(range(1, len(intents) + 1)), 'complete journal axis')
    for key, intent in intents.items():
        response = responses[key]
        require(response['tool'] == intent['tool'] and response['arguments'] == intent['arguments'],
                'journal request-response identity')
        require(response['response']['status'] == 'completed', 'completed service call')
    return list(intents.values()), list(responses.values())


def database(raw, folder, label):
    path = folder / (label + '.sqlite3')
    with path.open('xb') as stream:
        stream.write(raw)
    connection = sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True)
    try:
        connection.execute('PRAGMA query_only=ON')
        require(connection.execute('PRAGMA integrity_check').fetchone()[0] == 'ok', 'SQLite integrity')
        counts = {table: connection.execute('SELECT COUNT(*) FROM ' + table).fetchone()[0]
                  for table in ('contexts', 'requests', 'costs', 'execution_budgets', 'slots', 'leases')}
        states = connection.execute('SELECT DISTINCT state FROM requests').fetchall()
        require(states == [('completed',)], 'no pending/unknown mutating request')
        costs = connection.execute('SELECT tool,status,wall_ns FROM costs ORDER BY sequence').fetchall()
        require(all(row[1] == 'completed' for row in costs), 'all service costs completed')
    finally:
        connection.close()
    require(path.read_bytes() == raw, 'readonly temporary database bytes unchanged')
    return counts, costs


def audit(path, temporary_parent):
    require(path.is_file() and path.stat().st_size == ARCHIVE['bytes'], 'exact input size')
    archive, manifest = verified_zip(path.read_bytes(), ARCHIVE)
    prior, prior_manifest = verified_zip(archive.read('prior/RN_F32_Q1_FAILURE_RAW.zip'), Q1_ARCHIVE)
    require(pin(archive.read('q2/QUALIFY.py')) == Q2_QUALIFY, 'frozen q2 source')
    require(pin(archive.read('q2/PROTOCOL.json')) == Q2_PROTOCOL, 'frozen q2 protocol')
    require(pin(archive.read('q2/run_q2/RESULT.json')) == Q2_RESULT, 'real q2 result identity')
    protocol = load(archive.read('q2/PROTOCOL.json'))
    result = load(archive.read('q2/run_q2/RESULT.json'))
    require(result['passed'] and result['phase'] == 'complete' and not result['failures'], 'q2 reported success')
    freeze = load(archive.read('q2/FREEZE.json'))
    for name, identity in freeze['files'].items():
        require(pin(archive.read('q2/' + name)) == identity, 'unchanged frozen member: ' + name)
    for name in ('ORACLE.json', 'WORKLOAD.json'):
        require(archive.read('q2/run_q2/' + name) == prior.read('q1/run_q1/' + name), 'q1/q2 byte identity: ' + name)
    oracle = load(archive.read('q2/run_q2/ORACLE.json'))['cases']
    workload = load(archive.read('q2/run_q2/WORKLOAD.json'))
    require(workload['cases'] == [{'function': row['function'], 'arguments': row['arguments'],
                                  'expected': row['expected_observation']} for row in oracle],
            'workload uses original stored independent reference')
    require(workload['warmup_iterations'] == 0 and workload['repetitions'] == 1, 'no extra warmup/repetition')
    measured_raw = archive.read('q2/run_q2/MEASUREMENTS.json')
    require(pin(measured_raw) == result['measurement_artifact'], 'actual measurement identity')
    measured = load(measured_raw)
    require(measured['planned_cases'] == len(measured['observations']) == len(oracle) == 481, 'complete481 axis')
    counts = collections.Counter()
    for index, (row, expected) in enumerate(zip(measured['observations'], oracle)):
        require(row['index'] == index and row['function'] == expected['function'] and
                row['arguments'] == expected['arguments'], 'actual case identity')
        for label in ('baseline_vm', 'candidate_vm', 'baseline_native', 'candidate_native'):
            actual = row[label]
            require({key: actual[key] for key in expected['expected_observation']} == expected['expected_observation'],
                    'exact stored observation: ' + str(index) + ':' + label)
            counts[label] += 1
    require(dict(counts) == {x: 481 for x in ('baseline_vm', 'candidate_vm', 'baseline_native', 'candidate_native')},
            'four complete observation groups')
    evaluation = load(archive.read('q2/run_q2/EVALUATION.json'))
    require(all(evaluation[k] for k in ('termination_confirmed', 'report_complete', 'planned_workload_complete')) and
            evaluation['outcome'] == 'unchanged' and not evaluation['adopted'], 'original terminal evaluation')
    require(pin(archive.read('q2/run_q2/PRIMITIVES.so')) == result['native_image'], 'actual compiled image bytes')
    intents, responses = pairs(archive.read('q2/run_q2/JOURNAL.jsonl'))
    tools = collections.Counter(row['tool'] for row in intents)
    require(tools == {'hia_describe': 1, 'hia_read': 34, 'hia_artifact': 4, 'hia_context': 1,
                      'hia_candidate': 1, 'hia_verify': 2, 'hia_emit': 1, 'hia_evaluate': 1}, 'complete service ledger')
    submitted = [r['arguments']['source'] for r in intents
                 if r['tool'] == 'hia_artifact' and r['arguments']['source']['kind'] == 'path']
    require(submitted == [{'kind': 'path', 'path': protocol['operation_root'] + '/WORKLOAD.json',
                           'expected_sha256': result['workload']['sha256'],
                           'max_bytes': result['workload']['bytes']}], 'one pinned actual path handoff')
    old_result = load(prior.read('q1/run_q1/RESULT.json'))
    old_intents, _ = pairs(prior.read('q1/run_q1/JOURNAL.jsonl'))
    require(not old_result['passed'] and old_result['failures'][0]['type'] == 'ValidationError', 'original q1 failure retained')
    require([r['tool'] for r in old_intents] == ['hia_describe', 'hia_read', 'hia_artifact'], 'q1 pre-execution evidence')
    with tempfile.TemporaryDirectory(prefix='rn-record-audit-', dir=temporary_parent) as tmp:
        folder = Path(tmp).resolve()
        old_counts, old_costs = database(prior.read('q1/run_q1/service/state.sqlite3'), folder, 'q1')
        new_counts, new_costs = database(archive.read('q2/run_q2/service/state.sqlite3'), folder, 'q2')
    require(old_counts == {'contexts': 0, 'requests': 1, 'costs': 3, 'execution_budgets': 0, 'slots': 0, 'leases': 0},
            'q1 has service cost, no execution/context/lease')
    require(new_counts == {'contexts': 1, 'requests': 10, 'costs': 45, 'execution_budgets': 1, 'slots': 0, 'leases': 0},
            'q2 final completed database')
    exit_raw = archive.read('jobs/' + MAIN_JOB + '/exit.json')
    terminal = load(exit_raw)
    witness = load(archive.read('jobs/' + MAIN_JOB + '/exit.witness.json'))
    require(witness['exit_sha256'] == pin(exit_raw)['sha256'] and witness['job_id'] == terminal['job_id'] == MAIN_JOB and
            witness['launch_nonce'] == terminal['launch_nonce'], 'durable exit witness binding')
    require(terminal['exit_code'] == 0 and terminal['output_complete'] and terminal['output_durable'] and
            not terminal['cancelled'] and not terminal['timed_out'], 'trusted succeeded terminal')
    for field in ('model_forwards', 'backward', 'owned_slot_invocations'):
        require(result[field] == 0, 'no out-of-scope call')
    return {'schema': 'hepta.rn-f32-independent-record-audit.v1', 'passed': True,
            'archive': ARCHIVE, 'payload_members': len(manifest), 'q1_nested_payload_members': len(prior_manifest),
            'observations': dict(counts), 'q1_database': old_counts, 'q2_database': new_counts,
            'service_call_pairs': len(intents), 'service_tools': dict(tools),
            'q1_service_cost_ns': str(sum(int(r[2]) for r in old_costs)),
            'q2_service_cost_ns': str(sum(int(r[2]) for r in new_costs)),
            'q1_oracle_cases_retained': 481, 'q2_original_oracle_cases': 481,
            'q2_original_Core_cases': 962, 'q2_original_native_cases': 962,
            'new_oracle_Core_native_model_calls': 0,
            'scope': 'independent stored-byte/record audit; not a new arithmetic reference or compiler refinement proof'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--temporary-parent', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        report = audit(args.archive, args.temporary_parent)
    except BaseException as error:
        report = {'schema': 'hepta.rn-f32-independent-record-audit.v1', 'passed': False,
                  'new_oracle_Core_native_model_calls': 0, 'error_type': type(error).__name__,
                  'message': str(error), 'traceback': traceback.format_exc()}
    with args.output.open('xb') as stream:
        stream.write((json.dumps(report, sort_keys=True, indent=2) + '\n').encode())
    print(json.dumps({'passed': report['passed'], 'output': str(args.output),
                      'new_oracle_Core_native_model_calls': 0}, sort_keys=True))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
