"""Audit local paired B04 receipts. No model, child process, SQLite or network."""
import argparse
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
PARENT = 'a0edb2a962e1ca9506d283ae407970624f29d17d'
REV5 = '02572ded0b3735ffd178161932c83fe4c7ed6b5d'
CLI = '0fa59d999a45552ea90d1131b95289ff4988496d7b25c59b03a8ae78bf6f4f74'
WORKER = '0436d755c209d652f742bd5fa9ffa090f9b0772edc65fb426b02cd1a4f953b2d'
RETAINED = '8313e57c61f1fef141d5c21e9981ce7cd5a40b0c59e5c42d328705258a4ff666'
POP = '1ea982ccae03d6bd37729583f1077818b6c5128c9e05c961f17695272bbe7c1c'
CHAIN = '660e56ddb933c9a30740599d86ea932d07dc6f5e'
TX = '1db59e0f4ad4cebbbad427ddad9474b840a112b227d0bc2bb13b041c8dddd1ef'
BYTES = {
    'verify83.py': (6016, 'afad48d0cd21e88009abd65ca476c462737bac15d3600b745d9a7cb0bbb779da'),
    'built.json': (1542, 'c14154e58ec4d2e398d0e78c8c3b5b5a3cce40939cb6ec7b33cb55f650d1f3f4'),
    'relay83.py': (6001, '6d65f0aa2a152440b50bd359d1c7fad97d8bf71eb5e858941d847498932fcc02'),
    'exchange83.py': (10899, '699393261844463c7b60627395afc4adf67a5935b5da035b27b45a06b5d69f4e'),
    'prime14.py': (7691, '8086c388a45878a23a9b1c799fc9c67622fd0240f8b66086a319a357a1eaa83d'),
    'open83': (25066072, '167d3af8e087f36146d98af8c76fbbc6a5267e81af4d36ec3c57edd6b63a12c5'),
    'build/debug/trnm-pon-node': (44878360, CLI),
}
PRIME = {
    'prime.json': (1791, '21070dcf66354bd7fe73e5d6160e5076afc5c46453d25739df421c8e761c4a48'),
    'bootstrap.json': (655, 'df35523fe7eef4389e7bc262450cd0e6026cdfc2f1d4444808a71527e0d87e43'),
    'manifest.json': (1507, '5c1cff9c48852a7f42d7e69a7dc7545f3d31579b4486a53d208a7cca184a1308'),
    'application.json': (28629, '587164e594fbd9e10024e563671529886934c4c227035c72268cbd852327a002'),
    'task.bin': (57412, '53279b321e4a1db820fec95b59daaadc720f9369a1ef27aee3c6bab34d51ad21'),
    'prefix.bin': (53571, '3cac50459bfdc0c5684c588e71e4b83872f77cb0f949514f686f743c82c72278'),
}
ROUTE = (1542, '72c6294cd28a71254f3581e96c72a06c1085f54d4b5a2aa6f124d8d1ad921dfe')
PINNED = {
    'hepta-infer-worker': (94845520, WORKER),
    'hepta-cell-population': (2827920, POP),
}
HISTORY = 'hepta-infer-worker-b04-retained'
TEST = 'deps/b04_ordinary-b45df9b484a6363c'
AGENTD = 'codex-hepta-agentd'
BIN = {
    PARENT: {
        TEST: (134808880, '087ddc801301d3100ae684631410d3efc661bd13ee6f9d5832b2981759618016'),
        AGENTD: (495314488, '30b2a9bd68f4ebf41445422c60eae01959ead56b80a129cd82b4d71b9c511f6e'),
        'codex': (563991560, '8ebbeda8b59de6e868d83a1c442b2caaf57f735cf7edfc361a146f97ae5e10a7'),
    },
    REV5: {
        TEST: (134840384, '24a1b937cb84bbb9e85dbb625fe819dcd38abb5dc71c8882f4253d5e5ce788e6'),
        AGENTD: (495314488, '652d594669beb9d458d3faf6d78187c5cdf22270f68a462ff3c1acd274e2e36a'),
        'codex': (563991560, 'bb0444e4b7b523346b2fd4fb2744d0442e3c7ca492a83641dd7be1cf716167ed'),
    },
}
CASES = {
    'group': 'ordinary_turn_routes_grouped_successor_through_worker_cli',
    'lost': 'ordinary_turn_recovers_lost_worker_reply_after_restart',
    'dispatch': 'ordinary_turn_checks_reconciliation_from_live_dispatch_copy',
    'fifth': 'ordinary_turn_executes_fifth_task_after_explicit_regrant',
    'revoked': 'ordinary_turn_denies_saved_fifth_replay_after_revocation',
}
# (exact selector class, binary cohort, runner outcome, test-only sibling set)
PLAN = {
    'native83group': ('group', PARENT, True, 'original'),
    'native83lost': ('lost', PARENT, True, 'original'),
    'native83dispatch': ('dispatch', PARENT, True, 'original'),
    'native83fifth': ('fifth', PARENT, False, 'without_agentd'),
    'native86shm': ('fifth', PARENT, False, 'without_agentd'),
    'native86base': ('fifth', PARENT, True, 'retained'),
    'native86agentd': ('fifth', PARENT, True, 'with_agentd'),
    'native86revoke': ('revoked', REV5, True, 'retained'),
    'native86fresh': ('fifth', REV5, True, 'retained'),
}
ARCHIVE_PIN = '9701e5f725185b7a41c3a9ea338338749e239216af319aceb4d693d549786918'
REPORTS = {
    'native83group': '7750bfad00969690580af1bd0fb1662bc08978b9c75e1d090d66576db9fb1181',
    'native83lost': '6e01d43a278bb50ea025609d7f67682a017de582a3468c4e533fef1e1e5ecf79',
    'native83dispatch': 'f0a7e1ce1f39d640bc175445b57b3e13c6ab18af7d15c15104e86bed08bfc2c6',
    'native83fifth': None,
    'native86shm': None,
    'native86base': '278efb32d7996752f48837aad674d035482dad78b6c745898504e478364241b3',
    'native86agentd': 'ff19794eaf2ca4033b2bfa4ae03929dcd9c779e28cf9e2160bd753cc1ccd8a55',
    'native86revoke': '088a8b13610a69e85fa833b3cd08eabbf950153c4db373ef766eda5e59e11bf2',
    'native86fresh': '92f9bf4ec832c5bacb56e7b671b2037b60cb9bfc1b7aa0a212c58ff24c55e8c9',
}
ACTIONS = ['packet-status', 'submit'] + ['packet-status'] * 5
NOT_READY = 'relay ValueError B04 controlled local fixture: test exited before request.ready'
TRACE_PIN = '89b5e56b66b3021ce4e992e0373259a715a7b56f49e22cc2a0d1cd9bdec9ed20'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), 'duplicate field')
    return obj


def js(data):
    return json.loads(data, object_pairs_hook=unique)


def canonical(data):
    return json.dumps(data, sort_keys=True, allow_nan=False, separators=(',', ':'))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, pin=None):
    require(path.is_file() and not path.is_symlink(), 'missing expected file')
    b = path.read_bytes()
    if pin is not None:
        require((len(b), sha(b)) == pin, 'receipt digest')
    return b


def file_pin(path, pin):
    require(path.is_file() and path.stat().st_size == pin[0], 'pinned length')
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            digest.update(chunk)
    require(digest.hexdigest() == pin[1], 'artifact digest')


def validate_launch(name, launch):
    case, tree, complete, location = PLAN[name]
    require(set(launch) == {'status', 'records'}, 'launch fields')
    h = launch['status']
    require(h['state'] == ('succeeded' if complete else 'failed') and
            type(h['exit_code']) is int and h['exit_code'] == (0 if complete else 1), 'runner outcome')
    require(all(h[x] is True for x in ('terminal_publication_confirmed', 'output_complete', 'output_durable'))
            and all(h[x] is False for x in ('automatic_retry', 'timed_out', 'cancelled')), 'job terminal')
    for stream in ('stdout', 'stderr'):
        sizes = h['log_bytes'][stream]
        require(type(sizes['seen']) is int and sizes['seen'] == sizes['stored'] >= 0
                and h['log_synced'][stream] is True and h['log_errors'][stream] is None
                and h['log_truncated'][stream] is False, 'durable captured stream')
    lines = launch['records']
    require(len(lines) == 5 and h['log_bytes']['stdout']['seen'] >= sum(len(x) for x in lines), 'projection')
    require(lines[0] == ' '.join(('verified', name, CASES[case], BIN[tree][TEST][1], WORKER, POP))
            and lines[1] == 'prefix ready', 'selector and artifact binding')
    start = 2 if complete else 3
    if not complete:
        require(lines[2] == NOT_READY, 'stage at failure')
    exit_match = re.fullmatch(r'exit (0|101) ([0-9]+(?:\.[0-9]+)?) ([1-9][0-9]*) ([0-9a-f]{64})', lines[start])
    require(exit_match is not None, 'exit format')
    rc, duration, length, digest = exit_match.groups()
    require(int(rc) == (0 if complete else 101) and float(duration) > 0, 'test exit')
    if complete:
        require(lines[3:] == [f'progress {ACTIONS!r} 7 True', 'after [1, 0]'], 'relay and after')
    else:
        require(lines[4] == 'progress [] 0 False', 'relay empty')
    return (int(length), digest), dict(
        name=name, case=case, selector=CASES[case], tree=tree, location=location,
        agentd_sibling_sha256=None if location == 'without_agentd' else BIN[tree][AGENTD][1],
        test_binary_sha256=BIN[tree][TEST][1], h_exit=h['exit_code'], test_exit=int(rc),
        caller_sha256=digest, caller_bytes=int(length), linked=complete,
        request_ready='required_by_checked_relay' if complete else 'caller_exited_before_ready',
        prefix_submit=1, task_submit=int(complete), prime_calls=4,
        relay_calls=7 if complete else 0, after_depths=[1, 0] if complete else [],
        after_calls=2 if complete else 0, chain_cli_calls=13 if complete else 4,
    )


def check_launch_set(launches):
    require(set(launches) == set(PLAN) == set(REPORTS), 'all registered attempts')
    require(sha(canonical(launches).encode()) == ARCHIVE_PIN, 'frozen launch projection')


def module_at(exchange):
    for name, pin in BYTES.items():
        file_pin(exchange / name, pin)
    path = exchange / 'verify83.py'
    raw = read(path, BYTES['verify83.py'])
    module = dict(__name__='pinned_verify83', __file__=str(path))
    # Only the exactly pinned, side-effect-free verifier is loaded.
    exec(compile(raw, '<pinned verify83>', 'exec'), module)
    require((module['CLI'], module['SOURCE'], module['TASK']) == (CLI, CHAIN, TX), 'Chain source')
    return module


def chain_receipt(exchange, module, name, complete):
    root = exchange / 'runs' / name
    p, q = root / 'prime', root / 'normal'
    inputs = dict(PRIME)
    inputs.update({f'init-{i}.json': pin for i, pin in enumerate(module['INITIAL'])})
    for filename, pin in inputs.items():
        read(p / filename, pin)
    require(all(not list(d.glob('*.failure.json')) for d in (root, p, q)), 'no failed CLI action')
    prime = js(read(p / 'prime.json'))
    require(prime['outputs'] == module['rows'](module['INITIAL']) and prime['cli_sha256'] == CLI and
            prime['task_submits'] == 0 and prime['prefix_submits'] == 1 and
            prime['bootstrap']['receiver_height'] == 0 and prime['bootstrap']['admissions_by_helper'] == 0
            and prime['production'] is False, 'prime counts')
    expected = {'report.json', 'after-prefix.json', 'after-task.json', 'after.json'}
    expected.update(f'task-{i}.json' for i in range(7))
    require({x.name for x in q.iterdir()} == (expected if complete else set()), 'normal outputs')
    if not complete:
        return None, None
    old = sys.argv
    try:
        sys.argv = ['verify83.py', '--linked', str(root)]
        with redirect_stdout(io.StringIO()) as out:
            module['main']()
        result = js(out.getvalue())
    finally:
        sys.argv = old
    require(result['relay_bindings_checked'] is True and result['hepta_exit_verified'] is False
            and result['task_submits'] == 1 and result['task_calls'] == 7 and
            result['prefix_depth'] == 1 and result['task_depth'] == 0, 'linked verification')
    report_raw = read(q / 'report.json')
    report = js(report_raw)
    require(len(report_raw) == 1674 and [row['action'] for row in report['outputs']] == ACTIONS, 'actions')
    cold = js(read(q / 'after-task.json'))
    require(cold['local_owner_only'] is True and cold['production_activation'] is False and
            cold['pq_application_context']['packet_sha256'] == PRIME['task.bin'][1], 'local observation')
    return sha(report_raw), report['session_tag']

def expected_trace(case, complete):
    retained = case in ('fifth', 'revoked')
    lines = [f'B04_HOST verified_sha256={WORKER} bytes=94845520']
    if retained:
        lines.append(f'B04_HISTORY verified_sha256={RETAINED} bytes=94541832')
    lines.append(f'B04_POPULATION verified_sha256={POP}')
    if not complete:
        return lines
    lines.extend("""B04_GROUP observed=0 public_sha256=*
B04_GROUP request=first logits=*
B04_POPULATION request=first op=install_and_evaluate frames=1 journal=* reply=* selection=* class=M10
B04_LOCAL_REFERENCE first_reloaded=true terminal_replay=true deliveries=1
B04_CHAIN reference_from_spool=true
B04_COLD fresh=true selected=true ledger_recovered=true rebuilt=true revision=1
B04_CHAIN cold_reads=2 present=true height=2 local_only=true
B04_GROUP observed=1 public_sha256=*
B04_POPULATION request=first op=reopen frames=1 journal=* reply=* selection=* class=M10
B04_GROUP request=next logits=*
B04_POPULATION request=next op=install_and_evaluate frames=2 journal=* reply=* selection=* class=M10
B04_POPULATION request=first op=reopen frames=2 journal=* reply=* selection=* class=M10
B04_POPULATION request=next op=reopen frames=2 journal=* reply=* selection=* class=M10
B04_ORDINARY_HISTORY physical=2 first_capture=absent next_capture=absent
B04_CHAIN next_bound=true first_unbound=true
B04_GROUP phase=before_revoke calls=5 frames=2 journal=*
B04_RESTART old_store_released=true
B04_RESTART new_worker=true fresh_journal=true valid_ticket=true read_denied=true
B04_RESTART source_denied=true
B04_LOCAL_REFERENCE next=true stop_denied=true deliveries=1
B04_CHAIN stop_observed=true status_unchanged=true reference_deliveries=1
B04_RESTART independent_denied=true stop_dispatched=false provider_requests=2
B04_GROUP phase=cold_denied calls=5 frames=2 journal=*
B04_COLD fresh=true selected=true ledger_recovered=true train_source_denied=true
B04_COLD plain_succeeded=true final_use=true selected_input=false
B04_GROUP phase=plain_denied calls=5 frames=2 journal=*
B04_COLD plain_did_not_restore=true source_denied=true
B04_COLD explicit_fixture_regrant=true revision=3 rebuilt=true old_receipt_invalid=true
B04_COLD fresh_processes=4 responses=3 stop_dispatched=false deliveries=1
B04_RENEW fresh_read=true linked_to_next=true revision=3
B04_GROUP phase=regranted calls=5 frames=2 journal=*""".splitlines())
    if retained:
        lines.append('B04_HISTORY fixture_home=true one_turn=true temporary=true')
    lines.extend("""B04_GROUP observed=3 public_sha256=*
B04_POPULATION request=next op=reopen frames=2 journal=* reply=* selection=* class=M10
B04_GROUP request=fresh logits=*
B04_POPULATION request=fresh op=evaluate_current frames=3 journal=* reply=* selection=* class=M10
B04_POPULATION request=fresh op=reopen frames=3 journal=* reply=* selection=* class=M10""".splitlines())
    if case == 'dispatch' or retained:
        lines.append('B04_SNAPSHOT provider=4 response_sent=false complete_lines=true calls=8')
    if retained:
        lines.append('B04_HISTORY marker_consumed=true dispatch=fixture replay=stock copy=stock')
    if case != 'group':
        lines.extend("""B04_RECOVER dropped=true caller_exit=73 terminal=true client_receipt=false calls=8 frames=3 journal=*
B04_RECOVER fresh_caller=true terminal_unchanged=true calls=8 frames=3 journal=*""".splitlines())
    if case == 'dispatch' or retained:
        lines.append('B04_SNAPSHOT prefix=true dispatched=true observation=false isolated=true')
        if retained:
            lines.append('B04_SNAPSHOT terminal=true correlated=true same_output=true worker_exit=0')
            lines.append('B04_THREAD ready=true identity=true status=read turn=true output=true')
        else:
            lines.append('B04_SNAPSHOT terminal=false correlated=false reservation_held=true worker_exit=1')
            lines.append('B04_THREAD ready=true identity=true status=server_error mentions_ephemeral=true')
        lines.append('B04_SNAPSHOT primary_unchanged=true new_receipt=false calls=8 frames=3 journal=*')
    lines.extend("""B04_HOST cli_exit=0 terminal_success=true output_equals_journal=true
B04_RENEW fifth_process=true revision=3 rebuilt_value_used=true current_read_used=true
B04_ROUTE persisted=true first=M10 next=M10 plain=observed renewed=M10 stop=false
B04_RENEW fourth_response=true final_use_distinct=true old_receipt_invalid=true stop_dispatched=false
B04_RENEW after_response=true status_unchanged=true deliveries=1""".splitlines())
    if retained:
        lines.extend("""B04_REHOST inactive=true stopped=true old_listener_closed=true
B04_REHOST ready=true generation_advanced=true agent_changed=true peer_changed=true home_equal=true
B04_REHOST reader=fresh revision=3 prefix_only=true turn_equal=true output_equal=true
B04_REHOST provider_requests=4 primary_unchanged=true calls=8 frames=3 journal=*
B04_WINDOW maximum=3 window_ms=300000 prior=3 pending=false elapsed=true remaining_ms=*
B04_WINDOW attempt=1 pending=false ready=true new_window=true
B04_FIFTH fresh_denied=true worker=false unchanged=true
B04_PERMISSION revoked=true restart=true fresh=true access_denied=true prefix=false thread_read=false provider_requests=4 primary_unchanged=true
B04_WINDOW attempt=2 pending=false ready=true new_window=false
B04_PERMISSION grant=explicit revision=5 restart=true fresh=true old_invalid=true prefix_only=true turn_equal=true output_equal=true
B04_PERMISSION provider_requests=4 primary_unchanged=true deliveries=1 calls=8 frames=3 journal=*
B04_FIFTH stock=true rebuilt=true revision=5 previous_h2=true new_claim=true computed=true
B04_FIFTH terminal_reopen=true unchanged=true provider_requests=5 deliveries=1 calls=8 frames=3""".splitlines())
        if case == 'revoked':
            lines.append('B04_WINDOW attempt=3 pending=false ready=true new_window=false')
            lines.append('B04_FIFTH_REVOKED prior_revision=5 restarted=true same_replay=true source_denied=true time_valid=true caller_receipt=false history_denied=true saved_unchanged=true provider_requests=5 deliveries=1')
        lines.append('B04_HISTORY fixture_closed=true home_removed=true')
    return lines


def trace_rows(raw, case, complete, tree):
    data = raw.decode('utf8')
    head = f'test {CASES[case]} ... '
    require(data.count(head) == 1 and data.count('running 1 test\n') == 1, 'one exact test')
    supplied = [s.removeprefix(head) for s in data.splitlines() if 'B04_' in s]
    expected = expected_trace(case, complete)
    require(len(supplied) == len(expected), 'marker count')
    rows = []
    for index, (line, format_line) in enumerate(zip(supplied, expected, strict=True)):
        normalized = re.sub(r'(?<==)[a-f0-9]{64}(?= |$)', '*', line) if 'verified_sha256=' not in line else line
        normalized = re.sub(r'logits=\[[-0-9,\[\]]+\]$', 'logits=*', normalized)
        normalized = re.sub(r'remaining_ms=[0-9]+$', 'remaining_ms=*', normalized)
        require(normalized == format_line, f'marker order or value at {index}')
        if line.startswith(('B04_GROUP ', 'B04_POPULATION request=')):
            rows.append(line)
    summary = re.findall(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; 0 ignored; 0 measured; '
                         r'(\d+) filtered out; finished in ([0-9.]+)s$', data, flags=re.M)
    require(len(summary) == 1, 'libtest terminator')
    result, passed, failed, filtered, duration = summary[0]
    require((result, int(passed), int(failed)) == (('ok', 1, 0) if complete else ('FAILED', 0, 1))
            and int(filtered) == (24 if tree == PARENT else 25), 'test denominator')
    evidence = dict(filtered=int(filtered), passed=int(passed), failed=int(failed), marker_count=len(supplied))
    if not complete:
        require(not rows and data.count('Expected range of matching incoming requests: == 4') == 1
                and data.count('Number of matched incoming requests: 0') == 1
                and 'The server did not receive any request.' in data, 'zero request before ready')
        return dict(evidence, mock_expected=4, mock_observed=0)
    require('panicked at' not in data and 'Verifications failed:' not in data, 'positive terminal')
    require(sha('\n'.join(rows).encode()) == TRACE_PIN and len(rows) == 18, 'grouped sequence')
    ops = [dict(v.split('=', 1) for v in line.split()[1:]) for line in rows if line.startswith('B04_POPULATION ')]
    require(len(ops) == 8, 'population denominator')
    for key, field, count in [('frames', 'journal', 3), ('request', 'reply', 3), ('request', 'selection', 2)]:
        index = {r[key]: r[field] for r in ops}
        require(len(set(index.values())) == count and all(index[r[key]] == r[field] for r in ops), 'stable rereads')
    require(ops[0]['selection'] != ops[2]['selection'] == ops[-1]['selection'], 'successor')
    require(all(x.endswith('journal=' + ops[-1]['journal']) for x in supplied
                if 'calls=8 frames=3 journal=' in x), 'reopen consistency')
    evidence.update(population_calls=len(ops), journal_frames=len({r['journal'] for r in ops}),
                    population_trace_sha256=TRACE_PIN, route_observed=[0, 1, 3],
                    deliveries=1, first_capture=False, next_capture=False, stop_dispatched=False,
                    plain_restored_source=False, old_receipt_invalid=True, provider_requests=4)
    if case != 'group':
        evidence.update(dropped_caller_exit=73, fresh_caller_read=True)
    if case == 'dispatch':
        evidence.update(isolated_copy_exit=1, isolated_copy='ephemeral_held', terminal_recovered_from_copy=False)
    if case in ('fifth', 'revoked'):
        waits = re.findall(r' remaining_ms=(\d+)$', data, flags=re.M)
        require(len(waits) == 1 and 0 < int(waits[0]) <= 300000 and
                float(duration) * 1000 >= int(waits[0]), 'unmodified restart window')
        evidence.update(isolated_copy_exit=0, isolated_copy='retained_read', terminal_recovered_from_copy=True,
                        window_ms=300000, prior_restarts=3, rev3_after_restart_denied=True,
                        explicit_fixture_revision=5, fifth_previous_h2=True, fifth_reopened=True,
                        provider_requests=5, rev5_replay_denied=True if case == 'revoked' else None)
    return evidence


def check_debug(debug, tree, location):
    expected = dict(BIN[tree], **PINNED)
    if location in ('with_agentd', 'without_agentd'):
        expected[HISTORY] = (94541832, RETAINED)
    if location == 'without_agentd':
        expected.pop(AGENTD)
        require(not (debug / AGENTD).exists(), 'absent sibling')
    for filename, pin in expected.items():
        file_pin(debug / filename, pin)
    if location in ('without_agentd', 'with_agentd'):
        # Only these sets are isolated test copies. Do not assume a full Cargo build has no other artifacts.
        names = {str(x.relative_to(debug)) for x in debug.rglob('*') if x.is_file()}
        require(names == set(expected), 'isolated sibling set')



FLEET = '878b8f9bbdd03b642ff9745283126232fa83210e'
OLD_AGENT = '5a78edf17348844a2b1bebcd12bb147cbf0ae99a102a3286956f5b0a00628494'
BUILD_PIN = (1980, '23583e73d6dee1441ca43b37326d9c315e282dcc2e7122bdcdb85f2d0d77cf9d')
SOURCE_PIN = (5618, 'c0d2917ed9666b61e751475a986457643e410dfe079bc6da608d184acfa30a2c')
BUILD_LOG = (86378, '55e46d17b608ea20b772071de39e59da309e6cb0550c3aaa83b0ad1f60730ae0')


def source_bindings():
    source = js(read(HERE / 'sources87.json', SOURCE_PIN))
    require(source['parent_tree'] == PARENT and source['candidate_tree'] == REV5 and
            source['fleet_dependency_revision'] == FLEET and source['exchange_cli_revision'] == CHAIN,
            'private source trees and external node')
    build = js(read(HERE / 'build87.json', BUILD_PIN))
    first = build['build_substep_only']
    last = build['pins_after_test']
    require(build['pins_host_exit'] == 0 and first[0] == 'patched ' + REV5 and
            first[2] == 'chain ' + repr([(k, FLEET) for k in source['resolved']]), 'selected source')
    require(first[3].split()[0:3] == ['case', 'build', '0'] and first[3].split()[-1] == BUILD_LOG[1]
            and f'binary {AGENTD} 496077016 {OLD_AGENT}' in first, 'initial build')
    require(last[0].split()[2] == BIN[REV5][TEST][1] and last[0].endswith(' 26'), 'new test binary')
    for k, (n, h) in dict(PINNED, **BIN[REV5]).items():
        if k != TEST:
            require(sum(line.startswith(f'verified {k} {n} {h} ') for line in last) == 1, 'post-test pin')
    return dict(parent_commit=source['parent_commit'], private_trees=[PARENT, REV5],
                source_manifest_sha256=SOURCE_PIN[1], selected_build_sha256=BUILD_PIN[1],
                fleet_cargo_revision=FLEET, development_node_revision=CHAIN,
                build_agentd_sha256=OLD_AGENT, post_test_agentd_sha256=BIN[REV5][AGENTD][1])


def local_build(compiled):
    file_pin(compiled / 'test86/build.log', BUILD_LOG)
    debug = compiled / 'joint86-02572de-isolated/artifacts/debug'
    peer = debug / 'deps/codex_hepta_agentd-7169a06f3049de22'
    require((debug / AGENTD).samefile(peer), 'post-test Agentd sibling')


def verify(launches, base):
    check_launch_set(launches)
    exchange = base / 'step83/exchange'
    calls = base / 'step79dispatch'
    compiled = base / 'step20/strict/pair57'
    roots = {
        PARENT: compiled / 'bridge76-a0edb2a-isolated/artifacts/debug',
        REV5: compiled / 'joint86-02572de-isolated/artifacts/debug',
    }
    local_build(compiled)
    module = module_at(exchange)
    file_pin(calls / 'step18-weight/current.i16le', ROUTE)
    file_pin(calls / 'build/debug' / HISTORY, (94541832, RETAINED))
    output, seen, checked = [], set(), set()
    for name, (case, tree, complete, location) in PLAN.items():
        pin, record = validate_launch(name, launches[name])
        folder = calls / name
        debug = folder / 'bin_for_tests/debug' if location in ('without_agentd', 'with_agentd') else roots[tree]
        if (debug, location) not in checked:
            check_debug(debug, tree, location)
            checked.add((debug, location))
        log = read(folder / 'caller.log', pin)
        record.update(trace_rows(log, case, complete, tree))
        report_pin, session = chain_receipt(exchange, module, name, complete)
        require((report_pin is not None) == complete, 'same stage')
        if complete:
            require(session not in seen, 'distinct exchange session')
            seen.add(session)
        record['relay_report_sha256'] = report_pin
        output.append(record)
    return summarize(launches, output)


def summarize(launches, records):
    check_launch_set(launches)
    require([x['name'] for x in records] == list(PLAN) and set(launches) == set(PLAN), 'denominator')
    reports = set()
    for r in records:
        _, expected = validate_launch(r['name'], launches[r['name']])
        require(all(canonical(r[k]) == canonical(v) for k, v in expected.items()), 'projection mismatch')
        require(r['marker_count'] == len(expected_trace(r['case'], r['linked'])) and
                r['filtered'] == (24 if r['tree'] == PARENT else 25) and
                (r['passed'], r['failed']) == (int(r['linked']), int(not r['linked'])), 'selector count')
        require(r['relay_report_sha256'] == REPORTS[r['name']], 'linked run report')
        if r['linked']:
            digest = r['relay_report_sha256']
            require(re.fullmatch('[0-9a-f]{64}', digest) and digest not in reports, 'distinct report')
            reports.add(digest)
            require(r['population_trace_sha256'] == TRACE_PIN and r['population_calls'] == 8 and
                    r['journal_frames'] == 3 and r['deliveries'] == 1 and r['first_capture'] is False and
                    r['next_capture'] is False and r['stop_dispatched'] is False and r['old_receipt_invalid'] is True
                    and r['plain_restored_source'] is False, 'linked fields')
            retained = r['case'] in ('fifth', 'revoked')
            require(r['provider_requests'] == (5 if retained else 4), 'response denominator')
            if r['case'] != 'group':
                require(r['dropped_caller_exit'] == 73 and r['fresh_caller_read'] is True, 'child exit')
            if r['case'] == 'dispatch':
                require(r['isolated_copy_exit'] == 1 and r['terminal_recovered_from_copy'] is False,
                        'ephemeral copy remains held')
            if retained:
                require(r['isolated_copy_exit'] == 0 and r['terminal_recovered_from_copy'] is True and
                        r['rev3_after_restart_denied'] is True and r['window_ms'] == 300000 and
                        r['explicit_fixture_revision'] == 5 and r['fifth_previous_h2'] is True and
                        r['fifth_reopened'] is True and r['rev5_replay_denied'] is
                        (True if r['case'] == 'revoked' else None), 'retention or revocation')
        else:
            require(r['relay_report_sha256'] is None and (r['mock_expected'], r['mock_observed']) == (4, 0)
                    and 'deliveries' not in r, 'pre-ready failure')
    sums = {k: sum(r[k] for r in records) for k in
            ('passed', 'failed', 'prefix_submit', 'task_submit', 'prime_calls', 'relay_calls', 'after_calls', 'chain_cli_calls')}
    require(sums['passed'] == sums['task_submit'] == len(reports) and
            sums['passed'] + sums['failed'] == len(records), 'attempt totals')
    return dict(schema='b04-two-sided-local-v1', sources=source_bindings(), chain_source=CHAIN, task=TX, chain_cli_sha256=CLI,
                worker_sha256=WORKER, retained_worker_sha256=RETAINED, population_sha256=POP,
                historical_matrix_sha256=ROUTE[1], verify83_sha256=BYTES['verify83.py'][1],
                trusted_launches_sha256=sha(canonical(launches).encode()), attempts=len(records),
                totals=sums, records=records, external_user_evidence=0, production_activation=False,
                external_adoption=False, credit_proven=False, consensus_finality_proven=False,
                independent_trials_claimed=False, distinct_chain_task_payloads=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, help='original r4 archive for full replay')
    parser.add_argument('--launches', type=Path, default=HERE / 'launches87.json')
    parser.add_argument('--projection', type=Path, default=HERE / 'verified87.json')
    parser.add_argument('--require-revoked', action='store_true')
    args = parser.parse_args()
    launches = js(read(args.launches))
    if args.root:
        receipt = verify(launches, args.root.resolve(strict=True))
    else:
        archived = read(args.projection)
        require(sha(archived) == 'afd13d45f07d8e736c685eb938452c5e3d58ce3ebf57130d54f7c353f7ae5df8',
                'compact record pin')
        saved = js(archived)
        receipt = summarize(launches, saved['records'])
        require(canonical(saved) == canonical(receipt), 'aggregate mismatch')
    if args.require_revoked:
        require(any(r.get('rev5_replay_denied') is True for r in receipt['records']), 'rev5 re-open missing')
    print(json.dumps(receipt, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
