"""Audit the selected development receiver and its two independently launched local callers."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
PLAN = {'native108revoke': 'revoked', 'native108fresh': 'fifth'}
CHAIN = '878b8f9bbdd03b642ff9745283126232fa83210e'
PRIVATE = '4d5713289010f588d1bd5bdbb463b8416384958c'
TREE='c6f7d0ba7cbca8beab71411e826ddff500afba45'
PUBLISHED='82798769ce5d86782c5f66b3cbe0e61ce01b45b2'
FIXED = {
    'published108.json':'9b92eb892acba0ea7720bddee9af935311f6418f75e3d59c66b142272f21973a',
    'remote108.json':'1b7f897736591631c9a4c4b237b65b17533aaa768c3ad029b837d9bd38ff417c',
    'build_material108.json': '8a996f433b454fa17080234453e8d1cc5c14b3607210c8636447d2828c69a73f',
    'build_runner108.json': '814d906eb90f4a85d1bf9c8f14f712751c61127c04f96419802be3a140358409',
    'inputs108.json': 'db831148db703537f96ce0e5c53628d925b9fb098877a881646a2afa24c55506',
    'source108.json': '43b41b554c1cf198085818cf43b2125a36b87c3d23756cd9b0c26dd2587c3788',
    'precheck108.json': 'b1a10f8df1342e6bdcd0c161a95f3d052162e10b60ee70ec09b20d978edb3ca5',
    'initial108.json': '0aee793262a7ab27dd4a90d9f4e3a5140e3aadb0ea2f02c6520b23a0a9f3c535',
    'references108.json': '6c1786c553e0ed80bafe7913022f6ed244723599f043d7d6b8ed6e3c851c7fac',
}
ACTIONS = ['packet-status','submit'] + ['packet-status']*5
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


def h_job(job,exit_code=0):
    status = job['status']
    require(status['state']==('succeeded' if exit_code==0 else 'failed') and type(status['exit_code']) is int and status['exit_code']==exit_code, 'job exit')
    require(all(status[x] is False for x in ('cancelled','timed_out','automatic_retry')), 'job uninterrupted')
    require(all(status[x] is True for x in ('output_complete','output_durable','terminal_publication_confirmed')), 'terminal receipt')
    for stream in ('stdout','stderr'):
        lengths = status['log_bytes'][stream]
        require(lengths['seen']==lengths['stored']>=0 and status['log_errors'][stream] is None and
                status['log_synced'][stream] is True and status['log_truncated'][stream] is False,'stream integrity')
    rows = job['records']
    require(sum(len(line) for line in rows) <= status['log_bytes']['stdout']['stored'], 'selected record sizes')
    return rows


def precheck(source,ref,history,observed):
    initial=history['initial']
    lines=h_job(initial,1)
    require(len(lines)==1 and re.fullmatch(r'space [0-9]+',lines[0]) and int(lines[0].split()[1])>55*2**30,
            'initial stage stopped before builds')
    require(initial['failure']=={'type':'AssertionError','line':31,'stage':'copy'} and
            observed['target_created_after_check'] is True and observed['assertion_site']==31,'first assertion')
    expected=ref['binding']
    before=expected['before']
    names=[r['path'] for r in expected['files']]
    require(observed['actual_paths']==names and set(observed['initial_paths']).isdisjoint(names) and
            observed['patch_sha256']==expected['patch']['sha256'],'checked candidate paths')
    diagnostic=h_job(history['diagnostic'])
    expected_rows=[before, "('diff', '--name-only') "+names[0],names[1]]
    for item in expected['files']:
        path=item['path']
        expected_rows.append(path+' '+item['after']+' 100644 '+item['before']+' 0\t'+path)
    require(expected_rows==diagnostic,'working tree after application and unstaged parent')
    require(source['tree']==expected['after']==TREE and source['prior']==before and
            expected['hepta']==PRIVATE and expected['applied'] is False and expected['check_exit']==0,
            'parent, candidate, reference status')
    require(source['delta']=={r['path']:dict(bytes=r['bytes'],sha256=r['sha256'],git_blob=r['after'])
                              for r in expected['files']},'two files actual byte identity')
    require(source['stale_literal_count']==0 and source['old_pins_checked']==9 and
            [len(expected['updates'][n]) for n in names]==[5,6] and source['blobs_checked']==17,
            'selected source identities')
    require(source['resolved']==ref['resolved']=={
        'trnm-crypto-primitives':CHAIN,'trnm-release-bundle':CHAIN,'trnm-protocol':CHAIN}
        and source['cargo_lock']==ref['cargo_lock'] and source['bazel_lock']==ref['bazel_lock']
        and source['index_entries']==22612,'three resolved dependencies')
    wire=json.dumps(expected['reference'],sort_keys=True,separators=(',',':')).encode()
    require(len(wire)==474 and sha(wire)==expected['reference_sha256'] and
            expected['reference']['chain_source']==CHAIN,'task reference')
    return expected['reference_sha256']


def build_stage(meta, source, ref, job):
    require(sha((HERE/'project108.py').read_bytes())=='beed22ee00129acbc51c8437219493c1f7801cc6feed9d4bcf002f8b606d0ec0',
            'original verifier')
    precheck(source,ref,read('initial108.json'),read('precheck108.json'))
    require(all(meta[k]==v for k,v in source.items()),'matched source')
    cal = ref['calibration']
    require(meta['receiver']==cal['source']==CHAIN==meta['fixture']==cal['fixture_source'] and
            meta['receiver_tree']==cal['tree'] and meta['fixture']!=ref['original_fixture'],
            'same revision exporter and receiver')
    require(meta['fixture_pins']==ref['fixture_pins'],'fixed packet ids')
    p=meta['fixture_pins']
    reference=ref['binding']['reference']
    require(p['manifest.json']['sha256']==reference['manifest_sha256'] and
        p['application.json']['sha256']==reference['configuration_sha256'] and
        p['task/packet.bin']==dict(bytes=57412,sha256=reference['packet_sha256']) and
        p['prefix.bin']['bytes']==53571,'same packet set')
    require(meta['cli']==ref['original_cli']==dict(size=44897912,sha256=cal['cli_sha256']),'same development binary')
    require(meta['helper']==ref['helper']!=ref['prior_helper'],'independent helper for new fixture')
    expected_inputs = runpy.run_path(str(HERE/'project108.py'))['WEIGHTS']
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
    lines=h_job(job)
    expected=['file '+q['path']+' '+q['after']+' '+q['sha256'] for q in ref['binding']['files']]
    expected+=['tree '+TREE,'metadata 3']
    [prior_test]=[v for k,v in ref['previous_binaries'].items() if k.startswith('deps/b04_ordinary-')]
    require(binaries[test]['sha256']!=prior_test['sha256'],'new test binary')
    scripts = read('inputs108.json')
    require(render(meta)==render(read('build_material108.json')) and render(job)==render(read('build_runner108.json')),
            'before and after targeted execution')
    expected_pins = {k:v['sha256'] for k,v in binaries.items()}
    expected_pins.update(cli=meta['cli']['sha256'],scr=ref['data_sources']['exchange106.py'])
    require(scripts['pins']==expected_pins and scripts['stack_bytes']==8388608
            and scripts['equal_except_case'] is True and scripts['explicit_test_selection'] is True,
            'launch source and observed pins')
    for name,kind in PLAN.items():
        require(scripts['scripts'][name]['selector']==ref['earlier'][kind]['selector'],'source selector')
    require(scripts['precheck']==read('precheck108.json') and scripts['public_inputs']==meta['pinned_test_inputs']
            and scripts['linked_verifier']==ref['data_sources']['verify106.py']
            and scripts['build_script_sha256']==scripts['precheck']['sources']['staged'],
            'unchanged construction after staging')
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
    require(receiver['after']==ref['after'], 'after depths')
    commands = receiver['commands']
    require(len(commands)==14 and render(commands)==render(ref['commands']), 'command bytes against calibration')
    require(sum(v['action']=='submit' for v in commands.values())==2 and
            commands['init-1']['action']==commands['task-1']['action']=='submit', 'separate H1 and H2')
    require(sum(v['bytes'] for k,v in commands.items() if k!='bootstrap')==23659, 'node bytes')
    return dict(case=name,selector=record['selector'], test_binary_sha256=test_pin, caller_sha256=digest,
                build_linked=True, h_exit=0, caller_exit=0, passed=1, filtered=25,
                command_exit_zeros=13, helper_exit=0, prefix_submits=1, task_submits=1,
                provider_requests=phases['provider_requests'], deliveries=phases['deliveries'],
                population_calls=phases['population_calls'], journal_frames=phases['journal_frames'],
                terminal_recovered_from_retained_copy=phases['terminal_recovered_from_copy'],
                route_observed=phases['route_observed'], old_receipt_invalid=phases['old_receipt_invalid'],
                rev3_denied_after_restart=phases['rev3_after_restart_denied'], stop_dispatched=phases['stop_dispatched'],
                fifth_authorization_revision=phases['explicit_fixture_revision'], cold_reopen=True,
                first_capture=phases['first_capture'], next_capture=phases['next_capture'],
                after_depths=[1,0], fourth_to_fifth_same_h2=True,
                fifth_replay_denied_after_revocation=phases['rev5_replay_denied'],
                matching_marker_count=phases['marker_count'], verified_report_sha256=receiver['report_sha256'])


def publication(meta,record,remote):
    require(record['parent']==remote['common_base']==remote['base']==PRIVATE and
            record['ancestor']==meta['prior'] and record['after']==record['dest']==remote['head']==PUBLISHED and
            record['tree']==meta['tree']==TREE,'publication target')
    require(remote['ahead']==remote['count']==1 and remote['behind']==0 and remote['status']=='ahead' and
            remote['too_large'] is not True,'one commit from parent')
    change=read('references108.json')['binding']['files']
    require(len(record['files'])==len(remote['files'])==2 and
            dict(record['files'])=={f['path']:f['after'] for f in change},'recorded files')
    for r,f in zip(remote['files'],change,strict=True):
        require(r['status']=='modified' and r['path']==f['path'] and r['base']==f['before'] and
                r['head']==f['after']==meta['delta'][r['path']]['git_blob'],'remote file objects')
    require(sum(f['additions'] for f in remote['files'])==sum(f['deletions'] for f in remote['files'])==7,
            'two changed files, seven lines replaced')
    return PUBLISHED


def job_count(jobs):
    return len(jobs)+len(read('initial108.json'))


def audit(data, jobs):
    require(job_count(jobs)==5,'distinct runner denominator')
    require(set(data)=={'build','cases','distinct_local_sessions'} and data['distinct_local_sessions']==2,
            'two local sessions')
    require(set(data['cases'])==set(PLAN) and set(jobs)==set(PLAN)|{'build'}, 'full denominator')
    meta = data['build']
    src, ref = read('source108.json'), read('references108.json')
    test = build_stage(meta,src,ref,jobs['build'])
    published=publication(meta,read('published108.json'),read('remote108.json'))
    records = [call_stage(k,data['cases'][k],jobs[k],ref,test) for k in PLAN]
    reports = {r['verified_report_sha256'] for r in records}
    require(len(reports)==2 and all(re.fullmatch('[0-9a-f]{64}',v) for v in reports) and
            not reports.intersection(r['report_sha256'] for r in ref['earlier'].values()), 'current run reports')
    return dict(schema='same-revision-export-and-caller-v1',parent_hepta=PRIVATE, published_hepta=published, tested_tree=meta['tree'],
                first_launcher=dict(exit=1,stage='source path assertion',build_started=False,tests_started=False),
                corrected_launcher_exit=jobs['build']['status']['exit_code'],
                files_changed=2, literal_updates=11, old_pin_count=meta['old_pins_checked'],
                old_pins_in_selected_sources=meta['stale_literal_count'],
                selected_sources=meta['blobs_checked'], previously_exported_from=ref['original_fixture'],
                reference_sha256=ref['binding']['reference_sha256'],material=meta['fixture_pins'],
                fleet=meta['resolved'], receiver=CHAIN, receiver_tree=meta['receiver_tree'],
                fixture_export=meta['fixture'], cli_sha256=meta['cli']['sha256'],
                new_build_directory=True, temporary_worker_reused=True, test_thread_stack_bytes=8388608,
                source_claim='published-topic-branch-and-verified-tree', reference_bytes=474,
                ordinary_learning_capture=False, effective_model_improvement=False,
                history_scope='authorized-controlled-fixture', network_scope='loopback',
                aggregate=dict(
                    native_tests=len(records), passed=sum(r['passed'] for r in records), filtered_per_test=25,
                    cli_calls=sum(r['command_exit_zeros'] for r in records),
                    helper_calls=sum(r['helper_exit']==0 for r in records),
                    prefix_submits=sum(r['prefix_submits'] for r in records),
                    task_submits=sum(r['task_submits'] for r in records),task_inputs=1,
                    revocation_probes=sum(r['fifth_replay_denied_after_revocation'] is True for r in records)),
                receipts=records, production=False, third_party_adoption=False,
                ordinary_credit=False, consensus_finality=False, efficacy_test=False,
                projection_sha256=sha(render(data)), launch_projection_sha256=sha(render(jobs)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-complete',action='store_true')
    args = parser.parse_args()
    precheck(read('source108.json'),read('references108.json'),read('initial108.json'),read('precheck108.json'))
    needed=['projection108.json','launch108.json','inputs108.json','build_runner108.json','build_material108.json']
    missing = [k for k in needed if not (HERE/k).is_file()]
    if missing:
        print(json.dumps(dict(state='HOLD',missing=missing),sort_keys=True))
        if args.require_complete:
            raise SystemExit(1)
        return
    print(render(audit(read('projection108.json'),read('launch108.json'))).decode(),end='')


if __name__ == '__main__':
    main()
