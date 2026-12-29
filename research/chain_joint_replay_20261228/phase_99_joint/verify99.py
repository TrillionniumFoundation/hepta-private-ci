"""Audit the selected development receiver and its two independently launched local callers."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
PLAN = {'native99revoke': 'revoked', 'native99fresh': 'fifth'}
CHAIN = '878b8f9bbdd03b642ff9745283126232fa83210e'
PRIVATE = '4d5713289010f588d1bd5bdbb463b8416384958c'
FIXED = {
    'inputs99.json': '98d1d27886044a23ee1bc8bbafc18595a844cdcb105633f442748fc3ffb44eb7',
    'build_runner99.json': '5a6d04f046d05c0befe5d13a9e0d5994870ac7c15673323bb55f466c37b26f73',
    'build_material99.json': '82d0768b229e6ff5f3009711e34a606ba30cb58a3e4bc558939dcbd03131938b',
    'references99.json': 'a11e759f41fe727d0054df903890aaf4598e319e8dceaebbbec2f606a02272ab',
    'source99.json': '09027a8a6be45ecb7793dbd7d7cf35b449fccea373ff1b8eb7315f5b28d07069',
}
ACTIONS = ['packet-status','submit'] + ['packet-status']*5
AFTER = '53571c31b25abc7a1d8259d8e4546429ceaaad90c811e4270b5da7036605901d'
RETAINED = 'hepta-infer-worker-b04-retained'


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def render(x):
    return (json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()


def unique(items):
    result = dict(items)
    require(len(result)==len(items), 'duplicate key')
    return result


def read(name):
    raw = (HERE/name).read_bytes()
    if name in FIXED:
        require(sha(raw) == FIXED[name], 'fixed input identity')
    return json.loads(raw,object_pairs_hook=unique)


def h_job(job):
    status = job['status']
    require(status['state']=='succeeded' and type(status['exit_code']) is int and status['exit_code']==0, 'job exit')
    require(all(status[x] is False for x in ('cancelled','timed_out','automatic_retry')), 'job uninterrupted')
    require(all(status[x] is True for x in ('output_complete','output_durable','terminal_publication_confirmed')), 'terminal receipt')
    for stream in ('stdout','stderr'):
        lengths = status['log_bytes'][stream]
        require(lengths['seen']==lengths['stored']>=0 and status['log_errors'][stream] is None and
                status['log_synced'][stream] is True and status['log_truncated'][stream] is False,'stream integrity')
    rows = job['records']
    require(sum(len(line) for line in rows) <= status['log_bytes']['stdout']['stored'], 'selected record sizes')
    return rows


def build_stage(meta, source, ref, job):
    require(sha((HERE/'project99.py').read_bytes())=='342dcf5521b4f2bb459fb6f1adf51b557328234e7ad8f89a91f2cdfefe1657ab', 'local projection verifier')
    require(source['after']==source['dest']==PRIVATE and source['tree']==meta['tree']==ref['declared_tree'],
            'published source')
    require(dict(source['files'])==ref['revised_blobs'] and len(source['files'])==2, 'changed files')
    expected = {'trnm-crypto-primitives':CHAIN,'trnm-release-bundle':CHAIN,'trnm-protocol':CHAIN}
    require(meta['resolved']==expected and meta['cargo_lock']==ref['cargo_lock'] and
            meta['index_entries']==22612 and meta['blobs_checked']==17, 'three resolved dependencies')
    cal = ref['calibration']
    require(meta['receiver']==ref['fleet_revision']==cal['source']==CHAIN and
            meta['receiver_tree']==cal['tree'] and meta['fixture']==cal['fixture_source']==ref['old_receiver']!=CHAIN,
            'receiver versus fixture source')
    require(meta['cli']==dict(size=44897912,sha256=cal['cli_sha256']), 'development node')
    require(meta['helper']==dict(size=25087032,sha256='449aeb76f5ffd9c8bff55c14ebf6d9b4cab6bc78be7ba6bf1f4b07ac31c2a748'), 'empty receiver helper')
    require(meta['bazel_lock']=='8e79248692971fec2e3f1bf04b70110286eaf17cc3a64537361bdae4ac47fd71', 'recorded Bazel lock')
    expected_inputs = runpy.run_path(str(HERE/'project99.py'))['WEIGHTS']
    require(meta['pinned_test_inputs']==expected_inputs,'public routing test inputs')
    binaries = meta['binaries']
    test = meta['test']
    require(re.fullmatch(r'deps/b04_ordinary-[a-f0-9]{16}',test) and set(binaries)=={
        test,'codex','codex-hepta-agentd','hepta-cell-population','hepta-infer-worker',RETAINED}, 'current binary set')
    require(binaries['hepta-infer-worker']['sha256']=='0436d755c209d652f742bd5fa9ffa090f9b0772edc65fb426b02cd1a4f953b2d'
            and binaries['hepta-cell-population']['sha256']=='1ea982ccae03d6bd37729583f1077818b6c5128c9e05c961f17695272bbe7c1c',
            'same worker and population')
    require(binaries[RETAINED]['sha256']=='8313e57c61f1fef141d5c21e9981ce7cd5a40b0c59e5c42d328705258a4ff666',
            'retained experiment worker')
    scripts = read('inputs99.json')
    require(render(meta)==render(read('build_material99.json')) and render(job)==render(read('build_runner99.json')),
            'before and after targeted execution')
    expected_pins = {k:v['sha256'] for k,v in binaries.items()}
    expected_pins.update(cli=meta['cli']['sha256'],scr=ref['data_sources']['exchange97.py'])
    require(scripts['pins']==expected_pins and scripts['stack_bytes']==8388608
            and scripts['equal_except_case'] is True and scripts['explicit_test_selection'] is True,
            'launch source and observed pins')
    for name,kind in PLAN.items():
        require(scripts['scripts'][name]['selector']==ref['earlier'][kind]['selector'],'source selector')
    lines = h_job(job)
    expected = ['metadata 3']
    for name in ('bins','fixture'):
        require(meta['logs'][name]['bytes']>0, 'build log length')
        expected += ['start '+name,'finish '+name+' 0 '+meta['logs'][name]['sha256']]
    for name in (test,'codex','hepta-cell-population','hepta-infer-worker','codex-hepta-agentd',RETAINED):
        b = binaries[name]
        require(b['bytes'] > 0 and re.fullmatch('[0-9a-f]{64}',b['sha256']), 'artifact fingerprint')
        expected.append(f"ready {name} {b['bytes']} {b['sha256']}")
    expected.append('complete')
    require(lines==expected,'completed clean target build')
    return binaries[test]['sha256']


def call_stage(name, record, job, ref, test_pin):
    kind = PLAN[name]
    previous = ref['earlier'][kind]
    cli = ref['calibration']['cli_sha256']
    rows = h_job(job)
    require(rows[:2]==[f"verified {name} {previous['selector']} {test_pin} {cli}", 'prefix ready'], 'launcher binding')
    exit_record = re.fullmatch(r'exit 0 ([0-9.]+) ([0-9]+) ([a-f0-9]{64})',rows[2])
    require(exit_record, 'caller exit')
    duration, length, digest = exit_record.groups()
    require(record['caller']==dict(bytes=int(length),sha256=digest) and record['selector']==previous['selector'],
            'caller byte identity')
    require(render(record['phases'])==render(previous['phases']), 'fresh marker projection versus prior criteria')
    phases = record['phases']
    require(phases['rev5_replay_denied'] is (True if kind=='revoked' else None) and
            phases['marker_count']==(69 if kind=='revoked' else 67) and phases['provider_requests']==5 and
            phases['deliveries']==1 and phases['fifth_previous_h2'] is True and phases['fifth_reopened'] is True and
            phases['first_capture'] is False and phases['next_capture'] is False, 'coverage')
    window = re.fullmatch('B04_WINDOW maximum=3 window_ms=300000 prior=3 pending=false elapsed=true remaining_ms=([0-9]+)',rows[3])
    require(window and 0<int(window.group(1))<=300000 and float(duration)*1000>=int(window.group(1)), 'restart budget')
    markers = ['B04_WINDOW attempt=1 pending=false ready=true new_window=true',
               'B04_FIFTH fresh_denied=true worker=false unchanged=true',
               'B04_WINDOW attempt=2 pending=false ready=true new_window=false',
               'B04_FIFTH stock=true rebuilt=true revision=5 previous_h2=true new_claim=true computed=true',
               'B04_FIFTH terminal_reopen=true unchanged=true provider_requests=5 deliveries=1 calls=8 frames=3']
    if kind == 'revoked':
        markers += ['B04_WINDOW attempt=3 pending=false ready=true new_window=false',
                    'B04_FIFTH_REVOKED prior_revision=5 restarted=true same_replay=true source_denied=true time_valid=true caller_receipt=false history_denied=true saved_unchanged=true provider_requests=5 deliveries=1']
    require(rows[4:-5]==markers, 'post-reopen stages')
    require(re.fullmatch(r'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 25 filtered out; finished in [0-9.]+s', rows[-5]),'one test')
    receiver = record['receiver']
    info = receiver['linked']
    expected = dict(ref['calibration'],relay_bindings_checked=True)
    require(render(info)==render(expected) and info['hepta_exit_verified'] is False, 'distinct participant checks')
    check = render(info)
    require(receiver['linked_sha256']==sha(check) and receiver['linked_bytes']==len(check), 'linked verifier output')
    require(rows[-4:]==[f'progress {ACTIONS!r} 7 True','after [1, 0]','complete '+name,
                         f'checked {name} {sha(check)} {len(check)}'], 'exchange and independent exit')
    require(receiver['after']==dict(bytes=309,sha256=AFTER), 'after depths')
    commands = receiver['commands']
    require(len(commands)==14 and render(commands)==render(ref['commands']), 'command bytes against calibration')
    require(sum(v['action']=='submit' for v in commands.values())==2 and
            commands['init-1']['action']==commands['task-1']['action']=='submit', 'separate H1 and H2')
    require(sum(v['bytes'] for k,v in commands.items() if k!='bootstrap')==23659, 'node bytes')
    return dict(case=name,selector=record['selector'], test_binary_sha256=test_pin, caller_sha256=digest,
                build_linked=True, h_exit=0, caller_exit=0, passed=1, filtered=25,
                command_exit_zeros=13, helper_exit=0, prefix_submits=1, task_submits=1,
                provider_requests=5, deliveries=1, cold_reopen=True,
                after_depths=[1,0], fourth_to_fifth_same_h2=True,
                fifth_replay_denied_after_revocation=phases['rev5_replay_denied'],
                matching_marker_count=phases['marker_count'], verified_report_sha256=receiver['report_sha256'])


def audit(data, jobs):
    require(set(data)=={'build','cases','distinct_local_sessions'} and data['distinct_local_sessions']==2,
            'two local sessions')
    require(set(data['cases'])==set(PLAN) and set(jobs)==set(PLAN)|{'build'}, 'full denominator')
    meta = data['build']
    src, ref = read('source99.json'), read('references99.json')
    test = build_stage(meta,src,ref,jobs['build'])
    records = [call_stage(k,data['cases'][k],jobs[k],ref,test) for k in PLAN]
    reports = {r['verified_report_sha256'] for r in records}
    require(len(reports)==2 and all(re.fullmatch('[0-9a-f]{64}',v) for v in reports) and
            not reports.intersection(r['report_sha256'] for r in ref['earlier'].values()), 'current run reports')
    return dict(schema='local-matched-receiver-v1',hepta=PRIVATE, hepta_tree=meta['tree'],
                fleet=meta['resolved'], receiver=CHAIN, receiver_tree=meta['receiver_tree'],
                fixture_export=meta['fixture'], cli_sha256=meta['cli']['sha256'],
                build_directory_recreated=True, temporary_worker_reused=True, test_thread_stack_bytes=8388608,
                aggregate=dict(
                    native_tests=2, passed=2, filtered_per_test=25, calls=26, helper_calls=2,
                    prefix_submits=2,task_submits=2,task_inputs=1,revocation_probes=1),
                receipts=records, production=False, third_party_adoption=False,
                ordinary_credit=False, consensus_finality=False, efficacy_test=False,
                projection_sha256=sha(render(data)), launch_projection_sha256=sha(render(jobs)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-complete',action='store_true')
    args = parser.parse_args()
    missing = [k for k in ('projection99.json','launch99.json') if not (HERE/k).is_file()]
    if missing:
        print(json.dumps(dict(state='HOLD',missing=missing),sort_keys=True))
        if args.require_complete:
            raise SystemExit(1)
        return
    print(render(audit(read('projection99.json'),read('launch99.json'))).decode(),end='')


if __name__ == '__main__':
    main()
