"""One read-only audit of saved qualification evidence, without model execution."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
import numpy as np
from saved_numbers import arrays, close, gradient_checks, path_checks, require, unpack, work_macs

TOP_SHA = '0c5dbe4fa7b707068804c79c1aa241f4a817942f9cc20ef2af6496bb5845da30'
INNER_SHA = '0ad42dd189fdcad53fc8ec9786b26463bdc8905d81ae00bf5df5431de7b4a6c8'
RECEIPT_SHA = '81b4b89722684f604a0973ace7c3ebfa4c1d7523a6f03cdb9baa2f45ccb317ba'
SCI_SHA = '02a1b7ced37f204aef2627ef05e61d2c143fd94c25aed92ec019c81b64f5d766'
EXE_SHA = '042aa2f4bcf5e3022fbb400313d1fb13338d9c71c7cbad8823f471e2fdb51490'
JOB = '1a298a072dd-d253-37de'
PUBLICATION = '48d0160fee7c567fb0593591873050caa9832ff7'


def ident(path):
    require(path.is_file() and not path.is_symlink(), 'Regular evidence file required')
    value = path.read_bytes()
    return dict(bytes=len(value), sha256=hashlib.sha256(value).hexdigest())


def read(path):
    return json.loads(path.read_bytes())


def inventory(root):
    files = {}
    for path in sorted(root.rglob('*')):
        require(not path.is_symlink(), 'Evidence symlink')
        if path.is_file() and path != root/'MANIFEST.json':
            files[path.relative_to(root).as_posix()] = ident(path)
    return files


def closed(root, expected=None):
    value = ident(root/'MANIFEST.json')
    require(expected is None or value['sha256'] == expected, 'Pinned manifest')
    saved = read(root/'MANIFEST.json')
    require(saved == inventory(root), 'Full saved member set/bytes/SHA')
    return dict(manifest=value, members=len(saved), bytes=sum(x['bytes'] for x in saved.values()))


def host_terminal(path):
    original = read(path)
    values = []
    for part in original:
        require(part['status'] == 'fulfilled' and not part['value'].get('isError', False), 'Real tool read completed')
        values += [json.loads(x['text']) for x in part['value']['content'] if x['type'] == 'text']
    status = next(x for x in values if 'state' in x)
    streams = next(x for x in values if 'stdout' in x)
    require(status['job_id'] == streams['job_id'] == JOB and status['state'] == 'succeeded'
            and status['exit_code'] == 0 and status['timed_out'] is False and status['cancelled'] is False,
            'Exact original job succeeded')
    require(all(status[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed')), 'Authoritative terminal publication')
    raw = {}
    for name in ('stdout','stderr'):
        item=streams[name];raw[name]=bytes.fromhex(item['bytes_hex'])
        require(item['offset'] == 0 and item['eof'] is True and len(raw[name]) == item['size'] == item['next_offset'], 'Whole raw tool stream')
        require(status['log_synced'][name] and not status['log_truncated'][name]
                and status['log_bytes'][name]['seen'] == status['log_bytes'][name]['stored'] == len(raw[name]), 'Terminal log closure')
    require(len(raw['stdout']) == 89 and raw['stderr'] == b'', 'Original collector stream inventory')
    reply=json.loads(raw['stdout'])
    require(reply == dict(mode='qualification',passed=True,exit_code=0,actual_wrapper_exit_code=0),'Collector actual output')
    return dict(job_id=JOB,state=status['state'],exit_code=status['exit_code'],at_unix_ms=status['at_unix_ms'],
                output_complete=True,output_durable=True,terminal_publication_confirmed=True,
                stdout_bytes=89,stderr_bytes=0,raw_tool_source=ident(path))


def audit(args):
    root=args.run;inner=root/'stage/qualification';stage=root/'stage'
    before={str(p.relative_to(root)):ident(p) for p in root.rglob('*') if p.is_file()}
    manifests={name:closed(path,sha) for name,path,sha in [('collector',root,TOP_SHA),('stage',stage,None),('science',inner,INNER_SHA)]}
    require(ident(root/'QUALIFICATION_EXIT.json')['sha256'] == RECEIPT_SHA,'Fixed training exit receipt')
    host=host_terminal(args.host_terminal)
    collector,outer,result,receipt=[read(p) for p in [root/'RESULT.json',stage/'RESULT.json',inner/'RESULT.json',root/'QUALIFICATION_EXIT.json']]
    require(all(x['passed'] is True and x['exit_code'] == 0 for x in (collector,outer,result)), 'Three layers passed')
    require(collector['actual_wrapper_exit_code'] == 0 and collector['collector_final_waitid'] == 'ECHILD', 'Actual wrapper wait and collector closure')
    unreaped=collector['unreaped_wrapper_terminal']
    require(unreaped['si_status'] == 0 and unreaped['si_code'] == 1 and unreaped['si_pid'] == collector['pid_from_popen'],'Kernel terminal/code binding')
    require(outer['driver_exit_code'] == 0 and outer['timed_out'] is False and outer['output_complete'] is True
            and outer['descendant_cleanup']['complete'] is True and outer['descendant_cleanup']['observed'] == []
            and outer['descendant_cleanup']['final_waitid'] == 'ECHILD','Scientific owned-process closure')
    identities=[collector[k] for k in ('identity_before','identity_after','final_identity')]+[outer[k] for k in ('identity_before','identity_after')]
    require(all(x==identities[0] for x in identities),'All wrapper identities unchanged')
    science,execution=read(args.scientific_freeze),read(args.execution_freeze)
    require(ident(args.scientific_freeze)['sha256']==SCI_SHA and ident(args.execution_freeze)['sha256']==EXE_SHA,'Published freeze identity')
    expected=dict(source_freeze=ident(args.scientific_freeze),sources=science['sources'],inputs=science['inputs'],reference_model=science['reference_model'])
    require(result['identity_before']==result['identity_after']==identities[0]['science']==expected,'Science source/input identity')
    require(identities[0]['execution']==dict(source_freeze=ident(args.execution_freeze),sources=execution['files']),'Execution identity')
    require(receipt['actual_exit_code']==receipt['scientific_driver_exit_code']==0 and receipt['terminal_state']=='succeeded'
            and receipt['timed_out'] is False and all(receipt[k] is True for k in ('output_complete','output_durable','exit_confirmed')),'Downstream actual-exit receipt')
    require(receipt['source_freeze_sha256']==SCI_SHA and receipt['execution_freeze_sha256']==EXE_SHA
            and receipt['qualification_manifest_sha256']==receipt['scientific_manifest_sha256']==INNER_SHA
            and receipt['wrapper_manifest_sha256']==manifests['stage']['manifest']['sha256']
            and receipt['driver_identity']==science['sources']['qualify.py'],'Receipt exact dependency bindings')
    require(result['publication']==receipt['publication']==collector['scientific_publication']==outer['scientific_publication']==PUBLICATION,'Scientific publication binding')
    require(receipt['execution_publication']==collector['execution_publication']==outer['execution_publication']==PUBLICATION,'Execution publication binding')
    require(result['plan']==science['plan'] and result['completed_seeds']==result['attempted_seeds']==[1103,2207,3301]
            and result['forced_paths']==1920 and result['sampled_pi_paths']==12 and result['greedy_paths']==6
            and result['finite_difference_comparisons']==216 and result['optimizer_updates']==0,'Fixed completed scope')
    require(not result['evaluation_inputs_read'] and not result['evaluation_targets_read'] and not result['automatic_retry'],'No evaluation data or retry')
    require(result['baseline_checks']['ordered_pairs']==4 and result['baseline_checks']['actual_pair_arm_gradients']==12
            and result['baseline_checks']['optimizer_updates']==0,'Recorded analytic-pair scope')
    require(result['parameter_restore_asserted_for_completed_seeds']==[1103,2207,3301],'All completed seeds restored')
    runtime=result['runtime']
    require(runtime['python'].startswith('3.14.4') and runtime['numpy']=='2.3.5' and runtime['torch']=='2.14.0+cpu'
            and runtime['intraop']==2 and runtime['interop']==1 and runtime['deterministic'] is True,'Fixed actual runtime report')
    plan=science['plan'];journal=[json.loads(line) for line in (inner/'checks.jsonl').read_text().splitlines()]
    tests=[x for x in journal if x['kind'] in ('numeric','condition')]
    require(len(tests)==result['checks']==4191 and all(x['passed'] is True for x in tests),'Every recorded qualification check passed')
    require(len({x['name'] for x in tests})==len(tests),'Unique check names')
    require(all(x['finite'] and x['actual_shape']==x['expected_shape'] and x['maximum_error']>=0 for x in tests if x['kind']=='numeric'),'Journal numeric metadata')
    seed_reports={};totals=Counter()
    for seed in plan['seeds']:
        forced=unpack(inner,f'forced_{seed}');sampled=unpack(inner,f'sampled_pi_{seed}');greedy=unpack(inner,f'greedy_{seed}')
        paths=[forced['path'],*sampled['paths'],greedy['path']]
        records=[path_checks(path,plan) for path in paths]
        require([row['paths'] for row in records]==[640,2,2,2],'Saved forced/sample/greedy counts')
        require(np.array_equal(forced['metadata']['leaf'],np.tile(np.arange(320),2))
                and np.array_equal(forced['metadata']['input_row'],np.repeat(np.arange(2),320)), 'Forced 2-by-320 order')
        require(np.array_equal(forced['metadata']['route'],forced['path']['route']),'Forced route metadata')
        require(forced['selected_before']==forced['independent_reference_before'],'Equal independently instantiated initial state')
        require(work_macs(forced['work_calls'],forced['work_attempts'])==records[0]['linear_macs'],'Forced actual Linear work')
        sample_macs=work_macs(sampled['work_calls'],sampled['work_attempts'])
        require(sample_macs==sampled['actual_training_forward_macs']==sum(row['linear_macs'] for row in records[1:3])-2*5792,'Shared draft actual work')
        require(sampled['logical_inference_macs']==sum(row['linear_macs'] for row in records[1:3]),'Independent deployment ledger')
        require(work_macs(greedy['work_calls'],greedy['work_attempts'])==records[3]['linear_macs'],'Greedy actual work')
        for i,path in enumerate(sampled['paths']):
            require(np.array_equal(path['generator_before'],sampled['initial_rng'][i])
                    and np.array_equal(path['generator_after'],sampled['final_rng'][i]),'Saved pair RNG chain')
        require(not np.array_equal(sampled['initial_rng'][0],sampled['initial_rng'][1]),'Distinct saved replica streams')
        derived=gradient_checks(inner,seed,journal,plan)
        seed_reports[str(seed)]=dict(paths=records,gradients=derived)
        totals.update(forced_paths=640,sampled_pi_paths=4,greedy_paths=2,
                      gradient_tensor_comparisons=derived['gradient_tensor_comparisons'],finite_differences=72)
    events=[json.loads(x) for x in (stage/'events.jsonl').read_text().splitlines()]
    event_names=[x['event'] for x in events]
    require(event_names==['owner_prepared','leader_created','leader_observed_unreaped','group_signal_precondition',
                         'group_signal_attempt','group_signal_result','leader_reaped','adopted_final','stage_final'],
            'Owned leader observe/signal/reap/ECHILD order')
    require(events[6]['exit_code']==0 and events[7]['complete'] is True and events[7]['final_waitid']=='ECHILD'
            and events[7]['observed']==[] and events[8]['passed'] is True,'Saved successful owned cleanup')
    after={str(p.relative_to(root)):ident(p) for p in root.rglob('*') if p.is_file()}
    require(before==after,'No saved original changed during audit')
    return dict(passed=True,manifests=manifests,host=host,source_publication=result['publication'],
                scientific_freeze_sha256=SCI_SHA,execution_freeze_sha256=EXE_SHA,
                checks_recorded=4191,journal_rows=len(journal),totals=dict(totals),seeds=seed_reports,
                owner_event_names=[x['event'] for x in events],inputs_before_after_equal=True,
                scientific_elapsed_main_seconds=result['elapsed_seconds'],
                stage_elapsed_before_seal_seconds=outer['elapsed_before_final_seal'],
                collector_elapsed_before_seal_seconds=collector['elapsed_before_final_seal'])


def main():
    parser=argparse.ArgumentParser(__doc__)
    for name in ('run','host-terminal','scientific-freeze','execution-freeze','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(exist_ok=False);started=time.monotonic();code=1
    result=dict(schema='hepta.selected-qualification.saved-evidence-audit.v1',models_rerun=False,
                torch_imported=False,candidate_imported=False,training_updates=0,native_calls=0,
                raw_training_or_evaluation_inputs_read=False,rng_algorithm_replayed=False,
                started_utc=datetime.now(timezone.utc).isoformat())
    try:
        result.update(audit(args));code=0
    except BaseException:
        result.update(passed=False,failure=traceback.format_exc())
    result.update(actual_audit_return_code=code,elapsed_seconds=time.monotonic()-started)
    (args.output/'AUDIT.json').write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    print(json.dumps(dict(passed=result['passed'],exit_code=code,elapsed_seconds=result['elapsed_seconds'])),flush=True)
    return code


if __name__=='__main__':
    raise SystemExit(main())
