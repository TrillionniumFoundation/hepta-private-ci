"""Positive local proof only. Default mode consumes normalized records, with no private task data."""
import argparse
import hashlib
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent
RID='native115stock'
CHAIN='878b8f9bbdd03b642ff9745283126232fa83210e'
TREE='042d1f5d74e785ae20323d7aff9e69cbff641935'
PARENT='c6f7d0ba7cbca8beab71411e826ddff500afba45'
SELECTOR='ordinary_turn_denies_saved_fifth_after_stock_fourth_reopen'
ASSETS={
    'build115.json':'d9c1c4de544f7578a8c2e02eda1462dc9f4e0cee70c1a2600aa6c2850768da47',
    'build_runner115.json':'e4f0d6b98181bd7b4bb573d7aa97f0848148699d870801405bdfedd9bb45a0df',
    'caller_runner115.json':'b23e5c5ccb5ac9d40be13d31623f4b23c7d4cda4734d3c5437d8f1144e6c33a9',
    'controls115.json':'0dc07f6a8edca1554e5fa039b4cdce49235db342bbc8bc886a2557aa05cda402',
    'controls115.py':'f42b5c27eaab7230e5555dd6501a4903243c1de6aa127ae391cba8721f873278',
    'extract115.py':'b96c035534fae6040a78aff7314a169ae7033eb552267235ad1020a612382f7c',
    'inputs115.json':'9758939eb05e09c32ea27db51db4de5a327f2117ec3ee0d9c7630a6c5c840f55',
    'inputs115.py':'493d93e40f190eb6140876a4d06338f92c6657bcbe55cd73f3b33b2d5d589f97',
    'project115.py':'a64952a028871ec073ad2f68da0e4856f41a1d21f7bef8b6102b9591a9b575d9',
    'projection115.json':'00e8397095941be203fe8de67398abcabdf1e198dff87ed5100187b83cc99269',
    'publication115.json':'5711e6a3007ab7b65bb626dc682bb94376206fef49035bf2cbb8832eb483a0b5',
    'reference115.json':'55d76c344aa59f4290353f893d1ff95250e6441a586a9268dfae81875056dea5',
    'remote115.json':'93b41b32af669d348f958ccb2670d07470f83357337285057cd7eee504460bdc',
    'source115.json':'e90e1f98007e6f6a5446adc61ed12a641aaf8133fd51525cda63ce7f38a680b6',
    'warnings115.json':'be670f3f1e714839fb5defa8a0c4d4af2211bbc84a4b8573d39e2c4133d773e8',
    'warnings115.py':'97dc154c779cd1ebbbda25e1805a6fb6cebff1a6b85ba2ca1b26e21bc9113be3',
}
ACTIONS=['packet-status','submit']+['packet-status']*5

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
    if name in ASSETS:
        require(sha(raw) == ASSETS[name], 'fixed input identity')
    return json.loads(raw,object_pairs_hook=unique)


def h_job(job,exit_code=0):
    same=job['counterpart']
    homes=2 if job['records'][0].startswith('file ') else 0
    require(same['home_substitutions']==homes and same['extra_newlines']==1 and same['same_selected_rows'] is True,
            'counterpart and raw stdout')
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


def precheck():
    source=read('source115.json')
    ref=read('reference115.json')
    for name in ('controls115.py','extract115.py','project115.py','inputs115.py','warnings115.py'):
        require(sha((HERE/name).read_bytes())==ASSETS[name],'input pin '+name)
    require(source['parent']=='82798769ce5d86782c5f66b3cbe0e61ce01b45b2' and source['tree']==TREE and
            ref['parent_fixture_tree']==source['prior']==PARENT and source['selector']==SELECTOR,
            'exact selected test and source')
    require(source['index_entries']==22612 and source['blobs_checked']==19,'scoped source checks')
    require(set(source['changed'])=={'codex-rs/hepta-agentd/tests/b04_ordinary.rs',
                                    'codex-rs/hepta-agentd/tests/support/b04_probe.rs'},'only two test modules')
    require(source['resolved']==ref['resolved']=={
        'trnm-protocol':CHAIN,'trnm-crypto-primitives':CHAIN,'trnm-release-bundle':CHAIN},
        'Fleet resolution')
    markers=source['expected_phases']
    require(source['expected_count']==len(markers)==66 and sum(x.startswith('B04_STOCK ')for x in markers)==3
            and not any('prefix_only=true' in line or 'B04_HISTORY' in line for line in markers),
            'stock expectation')
    return source, ref


def built(meta, job, source, ref):
    require(all(meta[k]==v for k,v in source.items()),'build source linkage')
    require(meta['fixture']==meta['receiver']==ref['calibration']['source']==ref['calibration']['fixture_source']==CHAIN and
            meta['receiver_tree']==ref['calibration']['tree'],'locked public version')
    require(meta['cli']==ref['original_cli'] and meta['helper']==ref['helper'] and meta['fixture_pins']==ref['fixture_pins']
            and meta['pinned_test_inputs']==ref['pinned_test_inputs'],'calibration and exchange inputs')
    bins=meta['binaries']
    test=meta['test']
    names=(test,'codex','hepta-cell-population','hepta-infer-worker','codex-hepta-agentd')
    require(re.fullmatch(r'deps/b04_ordinary-[a-f0-9]{16}', test) and set(bins)==set(names),'no alternate worker')
    require(bins[test]['sha256']!=ref['parent_binaries'][ref['parent_test']]['sha256'],'new test')
    for name in ('hepta-cell-population','hepta-infer-worker'):
        require(bins[name]==ref['parent_binaries'][name], 'worker or population changed')
    rows=h_job(job)
    wanted=[f"file {k} {v['after']} {v['after_sha256']}" for k,v in sorted(source['changed'].items())]
    wanted+=['tree '+TREE,'metadata 3']
    for kind in ('bins','fixture'):
        require(meta['logs'][kind]['bytes']>0,'empty build log')
        wanted+=['start '+kind,'finish '+kind+' 0 '+meta['logs'][kind]['sha256']]
    require(len(rows)==15 and re.fullmatch(r'roster [0-9a-f]{64} 27',rows[8]),'single extra test')
    wanted.append(rows[8])
    for name in names:
        require(bins[name]['bytes']>0 and re.fullmatch('[0-9a-f]{64}',bins[name]['sha256']), 'artifact hash')
        wanted.append(f"ready {name} {bins[name]['bytes']} {bins[name]['sha256']}")
    require(rows==wanted+['complete'],'constructed trace')
    return dict(tree=TREE,parent=source['parent'],files_changed=2,receiver=CHAIN,three_packages=True,
                worker_sha256=bins['hepta-infer-worker']['sha256'],test_sha256=bins[test]['sha256'],
                artifacts=5,old_roster_plus_one=27,roster_sha256=rows[8].split()[1],
                unchanged_parent_executables=[name for name in names[1:] if bins[name]==ref['parent_binaries'][name]],
                retained_worker_installed=False)


def runner(pins,meta,ref):
    expected={k:v['sha256'] for k,v in meta['binaries'].items()}
    expected.update(cli=meta['cli']['sha256'],scr=ref['data_sources']['exchange106.py'])
    require(pins['selector']==SELECTOR and pins['rid']==RID and pins['pins']==expected and
            pins['stack_bytes']==8388608 and pins['public_inputs']==meta['pinned_test_inputs']
            and pins['parent_roster_sha256']=='96a13d72605da436d8e2933db058046108a0e39fc3fc3559a5ae8d3617e0f1d5'
            and pins['added_selectors']==1 and pins['fixture_worker_configured'] is False and
            'HEPTA_B04_RETAINED_SHA256' not in pins['env'],'isolated launcher')
    require(pins['build_sha256']=='a3571afffb872e8d46d166c632d845b48f5f71c87a0a33d1141cd847f7372bb4','reviewed build')


def verify_phases(phases,source,ref):
    require(phases['test']==SELECTOR and phases['markers']==source['expected_phases'] and
            phases['marker_count']==66,'entire ordered phase projection')
    prior=ref['parent_revoked']
    require(prior['terminal_recovered_from_copy'] is True and prior['isolated_copy']=='retained_read' and
            prior['provider_requests']==phases['fixture_requests']==5,'previous experiment boundary')
    require(prior['population_trace_sha256']==phases['population'] and phases['registered_calls']==8 and
            phases['frames']==3 and phases['reference_deliveries']==1,'unchanged route and local delivery counts')
    controls=dict(retained_worker=False,prefix_recovered=False,dispatch_copy_exit=1,prefix_only_held=True,
                  stock_completed_reopened_revisions=[3,5],intended_caller_exit=73,window_ms=300000,
                  source_denied_after_revocations=[3,5],fifth_new_claim=True,first_capture=False,
                  next_capture=False,passed=1,filtered=26)
    require(render({k:phases[k] for k in controls})==render(controls),'claims and observability')
    require(0<phases['remaining_ms']<=300000 and float(phases['duration_seconds'])*1000>=phases['remaining_ms'],
            'restart limit')


def exchange(record,ref):
    info=record['linked']
    require(render(info)==render(dict(ref['calibration'],relay_bindings_checked=True)) and
            info['hepta_exit_verified'] is False and info['external_adoption'] is False,'separate checkers')
    require(record['after']==ref['after'] and record['commands']==ref['commands'],'14 calibrated commands')
    commands=record['commands']
    require(len(commands)==14 and commands['init-1']['action']==commands['task-1']['action']=='submit' and
            sum(x['action']=='submit' for x in commands.values())==2 and all(x['exit']==0 for x in commands.values()),
            'separate H1 and H2 submission')
    payload=render(info)
    require(record['linked_sha256']==sha(payload) and record['linked_bytes']==len(payload),'receipt')
    return sha(payload), len(payload)


def verify_call(body, job, receipt, source, ref):
    require(body['session']==RID,'run identity')
    phases=body['phases']
    verify_phases(phases,source,ref)
    proof_hash, proof_size = exchange(body['receiver'],ref)
    lines=h_job(job)
    require(lines[:2]==[f"verified {RID} {SELECTOR} {receipt['test_sha256']} {ref['calibration']['cli_sha256']}",
            'prefix ready'],'harness and CLI')
    exit_record=re.fullmatch(r'exit 0 ([0-9.]+) ([0-9]+) ([a-f0-9]{64})',lines[2])
    require(exit_record,'native exit')
    duration,length,digest=exit_record.groups()
    require(body['caller']==dict(bytes=int(length),sha256=digest) and
            float(duration)>=float(phases['duration_seconds'])-0.01,'native log')
    filtered=('B04_WINDOW ', 'B04_FIFTH ', 'B04_FIFTH_REVOKED ')
    if any(row.startswith('B04_STOCK ') for row in lines):
        filtered+=('B04_STOCK ',)
    expected=[r.replace('remaining_ms=*','remaining_ms='+str(phases['remaining_ms']))
              for r in phases['markers'] if r.startswith(filtered)]
    require(lines[3:-5]==expected,'runner observes same assertions')
    require(lines[-5]=='test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 26 filtered out; finished in '
            +phases['duration_seconds']+'s','libtest exit')
    require(lines[-4:]==[f'progress {ACTIONS!r} 7 True','after [1, 0]','complete '+RID,
                         f'checked {RID} {proof_hash} {proof_size}'],'exchange and independent exit')
    return dict(scope='opt-in loopback development run',selector=SELECTOR,test_passes=1,filtered=26,
                h_exit=0,caller_exit=0,caller_sha256=digest,marker_count=66,provider_requests=5,
                route_operations=8,route_frames=3,local_deliveries=1,retained_worker_used=False,
                fresh_stock_reopens=[3,5],completed_primary_output_equal=True,dispatch_prefix_recovered=False,
                dispatch_prefix_held=True,dispatch_copy_worker_exit=1,caller_loss_exit=73,window_ms=300000,
                withdrawn_source_denied=[3,5],fifth_reopened=True,one_task_input=True,helper_exit=0,
                cli_successes=13,task_submits=1,prefix_submits=1,active_depths=[1,0],
                task_report_sha256=body['receiver']['report_sha256'],first_capture=False,next_capture=False,
                production=False,external_adoption=False,ordinary_credit=False,model_improvement_assessed=False)


def publication(source,meta,remote):
    target='56244dc2c8df14c08186163c7ff6854e6d2eaa86'
    require(meta['parent']==source['parent']==remote['base']==remote['common_base']
            and meta['ancestor']==source['prior']==PARENT and meta['tree']==TREE and
            meta['dest']==meta['after']==remote['head']==target, 'published source')
    require(meta['branch']=='feature/hepta-joint-native-session-ce49' and
            (remote['ahead'],remote['behind'],remote['count'],remote['status'])==(1,0,1,'ahead') and
            remote['too_large'] is not True, 'single private branch commit')
    files=remote['files']
    require(len(meta['files'])==len(files)==2 and set(dict(meta['files']))==set(source['changed']) and
            {v['path'] for v in files}==set(source['changed']), 'two changed test files')
    for k in files:
        key=k['path']
        require(k['status']=='modified' and k['head']==dict(meta['files'])[key]==source['changed'][key]['after'] and
                k['base']==source['changed'][key]['before'], 'remote blob and source')
    require((sum(k['additions'] for k in files),sum(k['deletions'] for k in files))==(153,27),'line deltas')
    return target


def diagnostics(data,build,caller):
    require(data['difference_per_build']==dict(only_step_directory_changed=True,kind='unused_patch',warning_headings=1),
            'isolated directory')
    prior={'bins':'8b091340210dfbadf5ee685f1bd07a8d2ad07db0db0174da6913895e42651725',
           'fixture':'538840b161eb670ddf9d8d339f911c37c01288402dc7bfecf5cc70052a5dc2ba'}
    for kind,deprecated,dead,total in [('bins',43,12,70),('fixture',40,18,73)]:
        old=data['108'][kind]
        new=data['115'][kind]
        require(old['sha256']==prior[kind] and {k:new[k] for k in ('bytes','sha256')}==build['logs'][kind],
                'build raw names and hashes')
        require(old['categories']==new['categories']==dict(dead_code=dead,deprecated=deprecated,lifetime_syntax=12,
                unexpected_cfgs=2,unused_patch=1) and old['diagnostics']==new['diagnostics']==sum(new['categories'].values())==total,
                'cargo warning classification')
        require(old['errors']==new['errors']==old['changed_file_primary']==new['changed_file_primary']==0 and
                old['heading_set_sha256']!=new['heading_set_sha256'], 'primary diagnostics')
    call=data['caller']
    require({k:call[k]for k in ('bytes','sha256')}==caller and call['diagnostics']==call['errors']==0,
            'caller diagnostics')
    return dict(bins=70,fixture=73,caller=0,changed_primary=0,publication_build_warning_free=False)


def audit(body,job):
    source,ref=precheck()
    material=read('build115.json')
    require(render(body['build'])==render(material),'shared build and complete projections')
    assets=built(material,read('build_runner115.json'),source,ref)
    runner(read('inputs115.json'),material,ref)
    require(read('inputs115.json')['runner_roster_sha256']==assets['roster_sha256'] and
            read('inputs115.json')['child_clears_retained'] is True,'worker choice')
    commit=publication(source,read('publication115.json'),read('remote115.json'))
    warnings=diagnostics(read('warnings115.json'),material,body['caller'])
    return dict(published_commit=commit,warnings=warnings,**assets,**verify_call(body,job,assets,source,ref))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--source-only',action='store_true')
    mode.add_argument('--build-only',action='store_true')
    opts=p.parse_args()
    if opts.source_only:
        source,_=precheck()
        result=dict(scope='source only',tree=source['tree'],files_changed=len(source['changed']),
                    planned_selector=SELECTOR,expected_ordered_markers=source['expected_count'])
    elif opts.build_only:
        result=built(read('build115.json'),read('build_runner115.json'),*precheck())
    else:
        result=audit(read('projection115.json'),read('caller_runner115.json'))
    print(render(result).decode(),end='')
