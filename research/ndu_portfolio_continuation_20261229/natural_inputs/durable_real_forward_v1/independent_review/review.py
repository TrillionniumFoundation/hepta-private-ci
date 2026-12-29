"""Read-only JSON/SQLite/hash audit; imports no Torch or project module."""
import hashlib
import json
from pathlib import Path
import sqlite3
import time
import traceback

BASE = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
ROOT = BASE / 'execution/durable_real_forward_actual_rog_v1'
OUT = BASE / 'durable_real_forward_independent_review_v1'
AXES = ('dense_macs', 'neural_calls', 'events', 'output_bytes')
LIMITS = dict(dense_macs=2532864, neural_calls=20, events=171, output_bytes=19536)
PREFIX = dict(dense_macs=2023936, neural_calls=7, events=160)
SUFFIX = dict(dense_macs=508928, neural_calls=13, events=11)
CHECKS = {}


def ident(path):
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def read(path):
    return json.loads(path.read_bytes(), parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def check(name, condition):
    CHECKS[name] = bool(condition)
    if not condition:
        raise AssertionError(name)


def totals(records, field=None, axes=AXES):
    rows = records.values() if isinstance(records, dict) else records
    rows = list(rows)
    return {a:sum((r[field] if field else r)[a] for r in rows) for a in axes}


def causal(view):
    rows = []
    for e in view['events']:
        if e['kind'] not in ('admit', 'complete_state'):
            continue
        p=e['payload']; f=p['frontier']
        row=[e['kind'],e['process_id'],p['operation_id'],f['revision'],f['state_digest']]
        row.append([p['action'],p['cost']] if e['kind']=='admit' else p['outcome'])
        rows.append(row)
    return rows


def audit_owner(view, label):
    ops=view['operations']; run=view['run']; events=causal(view)
    check(label+'_counts',len(ops)==run['used_operations']==36 and len(events)==72)
    by_id={r['operation_id']:r for r in ops}
    check(label+'_unique',len(by_id)==36)
    check(label+'_four_axis_conservation',run['initial']==LIMITS and
          totals([r['ticket'] for r in ops],'cost')==LIMITS and not any(run['remaining'].values()))
    previous={e['process_id']:(0,e['payload']['frontier']['state_digest'])
              for e in view['events'] if e['kind']=='register_state'}
    for i in range(0,72,2):
        a,c=events[i:i+2]; op=by_id[a[2]]; revision,state=previous[a[1]]
        check(label+'_causal_pair_'+str(i//2),a[0]=='admit' and c[0]=='complete_state'
              and a[1:4]==c[1:4] and a[3]==revision+1 and a[4]==state
              and a[5]==[op['ticket']['action'],op['ticket']['cost']]
              and c[4]==op['result_digest'] and c[5]==op['outcome'])
        previous[a[1]]=(c[3],c[4])
    check(label+'_terminal',all(p['status']=='stopped' and p['pending_operation'] is None
          and previous[p['process_id']]==(p['revision'],p['state_digest']) for p in view['processes']))
    return events


def sql_view(con, run_id):
    result={}
    for table,target,order in (('runs','run','run_id'),('processes','processes','process_id'),
                              ('operations','operations','operation_id'),('events','events','sequence')):
        rows=[dict(x) for x in con.execute('SELECT * FROM '+table+' WHERE run_id=? ORDER BY '+order,(run_id,))]
        for row in rows:
            for name in ('initial','remaining','binding','actions','ticket','payload'):
                if name in row:row[name]=json.loads(row[name])
        result[target]=rows[0] if table=='runs' else rows
    return result


def main():
    OUT.mkdir(exist_ok=False)
    started=time.perf_counter(); passed=False; error=None; details={}
    try:
        receipt=read(ROOT/'ROG_RUN_RECEIPT.json'); inventory=read(ROOT/'ARTIFACT_INVENTORY.json')
        report=read(ROOT/'results/QUALIFICATION.json'); private=ROOT/'results/private_state_fixtures'
        check('receipt_identity',ident(ROOT/'ROG_RUN_RECEIPT.json')['sha256']=='93aa09639a9cf8409326fc9fcd5909adae64f1a98c25507ec6b36875c33e1bfc')
        check('qualification_identity',ident(ROOT/'results/QUALIFICATION.json')==receipt['qualification_identity'])
        check('inventory_identity',ident(ROOT/'ARTIFACT_INVENTORY.json')==receipt['artifact_inventory'])
        for row in inventory['files']:
            path=ROOT/row['path']
            check('artifact_'+row['path'],not path.is_symlink() and ident(path)=={k:row[k] for k in ('bytes','sha256')})
            if path.is_relative_to(private):
                check('private_'+row['path'],row['visibility']=='private' and path.stat().st_mode & 0o077==0)
        check('inventory_22',len(inventory['files'])==receipt['artifact_file_count']==22)
        check('reported_checks',report['passed'] is True and all(x is True for x in report['checks'].values()))
        check('single_launch',receipt['passed'] and receipt['launch_count']==1 and receipt['scientific_exit_code']==0 and not receipt['timed_out'])
        check('stopped_before_reads',receipt['group_cleanup']['live_after']==[] and receipt['group_cleanup']['leader_exit_code']==0
              and receipt['artifact_reads_after_process_group_stopped'] is True)
        check('wrapper_v3',receipt['supervisor_identity']['sha256']=='fc90951f5fb60b9c5e331effa8b3c906cc4bf03d26039180e598baa119919dec')
        check('cgroup_and_affinity',receipt['supervisor_cpu_affinity']==[0,1] and all(receipt[k]['fields']['memory.max']=='2147483648'
              and receipt[k]['fields']['cpu.max']=='200000 100000' for k in ('cgroup_before','cgroup_after')))
        check('no_oom',all(int(line.split()[1])==0 for line in receipt['cgroup_after']['fields']['memory.events'].splitlines()))
        check('wall_and_memory',receipt['process_tree_stopped_wall_seconds']<120 and int(receipt['cgroup_after']['fields']['memory.peak'])<2147483648)
        command=receipt['command']; repo=Path(command[command.index('--repo')+1])
        freeze_path=Path(command[command.index('--source-freeze')+1]); freeze=read(freeze_path)
        check('science_freeze',ident(freeze_path)==receipt['source_freeze_identity'] and
              receipt['source_freeze_sha256']==report['source_freeze_sha256']=='4cf30d8bdc46b5c00b7950043d19ffcf1cd5e015d4b69e21da106c27bd1dfcb8')
        for name,row in freeze['files'].items():
            check('source_'+name,ident(repo/name)=={k:row[k] for k in ('bytes','sha256')})
        inputs=Path(command[command.index('--private-inputs')+1])
        for name,row in report['inputs'].items():check('input_'+name,ident(inputs/name)==row)
        check('manifest_binding',report['inputs']['INPUT_MANIFEST.json']==receipt['input_manifest_identity'])
        for name in ('text.pt','image.pt','speech.pt','image.config.json','speech.config.json','INPUT_MANIFEST.json'):
            check('weights_only_'+name,ident(private/'resume_weights_only'/name)==report['inputs'][name])
        check('no_resume_raw_files',all(not (private/'resume_weights_only'/name).exists() for name in
              ('text.tokens.u8','image.pixels.u8','speech.pcm.s16le','speech.valid.u32le')))
        crash=read(private/'crash_child/COMMITTED_EXIT.json'); resume=read(private/'resume_child/QUALIFICATION.json')
        check('child_embedded_exact',crash==report['crash_exit'] and resume==report['resume'])
        for name,key in (('CRASH','crash_process'),('RESUME','resume_process')):
            process=read(private/(name+'_PROCESS_RECEIPT.json'))
            check(name+'_receipt',process==report[key] and not process['timed_out'])
            for stream in ('stdout','stderr'):
                check(name+'_'+stream,ident(private/(name.lower()+'.'+stream+'.log'))==process[stream])
        check('actual_crash_and_distinct_pids',report['crash_process']['exit_code']==crash['exit_code']==61
              and report['resume_process']['exit_code']==0
              and report['crash_process']['pid']==crash['pid'] and report['resume_process']['pid']==resume['pid']
              and len({receipt['scientific_pid'],crash['pid'],resume['pid']})==3)
        check('post_commit_exit',crash['complete_transaction_returned'] is True and crash['bridge_returned_to_caller'] is False
              and crash['operation_id']=='text:009' and crash['committed_frontier']['revision']==10)
        check('no_manual_crash_pt',not list((private/'crash_child').glob('*.pt')) and crash['no_manual_tensor_snapshot_written'] is True)
        check('resume_request_identity',ident(private/'OWNER_REQUEST.json')==resume['request_identity'])
        check('resumed_payload_identity',ident(private/'resume_child/FINAL_PAYLOADS.pt')==resume['final_payloads'])
        check('resume_zero_raw_and_local_only',resume['raw_input_loader_invocations']==0 and resume['manual_snapshot_files_read']==0
              and resume['recovered_operation']=='text:009' and resume['recovered_logical_bytes']==1
              and resume['local_acknowledgement'] is True and resume['external_delivery_acknowledged'] is False)
        check('resume_report_checks',resume['passed'] is True and all(x is True for x in resume['checks'].values()))
        a,b=report['uninterrupted_owner'],report['resumed_owner']
        ca,cb=audit_owner(a,'uninterrupted'),audit_owner(b,'resumed')
        check('all_72_projected_events_equal',ca==cb)
        check('crash_prefix_12_operations',len(crash['owner']['operations'])==crash['owner']['run']['used_operations']==12
              and causal(crash['owner'])==ca[:24])
        check('resume_owner_exact',resume['owner']==b)
        check('epochs_fenced',all(p['epoch']==0 for p in a['processes']) and all(p['epoch']==1 for p in b['processes']))
        fields=('process_id','operation_id','action','quoted_cost','observed_cost','state_digest','outcome')
        physical=report['uninterrupted_records']; suffix=resume['physical_records']
        check('physical_sequence_36_and_24',len(physical)==36 and len(suffix)==24 and
              [[r[k] for k in fields] for r in physical[12:]]==[[r[k] for k in fields] for r in suffix])
        check('physical_four_axes',totals(physical,'observed_cost')==LIMITS and all(r['observed_cost']==r['quoted_cost'] for r in physical+suffix))
        ops={r['operation_id']:r for r in a['operations']}
        check('physical_records_bound_to_reservations',all(r['observed_cost']==ops[r['operation_id']]['ticket']['cost']
              and r['state_digest']==ops[r['operation_id']]['result_digest'] for r in physical))
        three_axes=AXES[:3]
        parent=totals(report['measured_parent_model_forwards'],axes=three_axes)
        prefix=totals(crash['measured_model_forwards'],axes=three_axes)
        tail=totals(resume['measured_model_forwards'],axes=three_axes)
        check('actual_prefix_and_suffix',prefix==crash['measured_totals']==PREFIX and tail==resume['measured_totals']==SUFFIX)
        check('actual_parent_double_reference',parent=={k:2*LIMITS[k] for k in three_axes})
        all_forward={k:parent[k]+prefix[k]+tail[k] for k in three_axes}
        check('actual_forward_totals',all_forward==report['measured_full_experiment_forwards']==dict(dense_macs=7598592,neural_calls=60,events=513))
        check('physical_suffix_costs_match_hooks',{k:totals(suffix,'observed_cost')[k] for k in three_axes}==tail)
        database=private/'durable_owner.sqlite'; db_before=ident(database)
        con=sqlite3.connect('file:'+str(database)+'?mode=ro&immutable=1',uri=True)
        con.row_factory=sqlite3.Row
        for run_id,view in (('uninterrupted',a),('crash-resume',b)):
            check('sqlite_view_'+run_id,sql_view(con,run_id)==view)
            stored=dict(con.execute('SELECT * FROM durable_limits WHERE run_id=?',(run_id,)).fetchone())
            snap=con.execute('SELECT coalesce(sum(length(payload)),0) FROM snapshots WHERE run_id=?',(run_id,)).fetchone()[0]
            emission=con.execute('SELECT coalesce(sum(length(emission)),0) FROM outbox WHERE run_id=? AND acknowledged=0',(run_id,)).fetchone()[0]
            expected_storage=report['storage'][run_id]
            check('sqlite_storage_'+run_id,stored['retained_bytes']==snap+emission==expected_storage['retained_bytes']
                  and stored['maximum_bytes']==expected_storage['maximum_bytes']==67108864
                  and snap==expected_storage['snapshot_bytes'] and emission==expected_storage['unacknowledged_emission_bytes'])
            for s in con.execute('SELECT payload,payload_digest,state_digest,process_id FROM snapshots WHERE run_id=?',(run_id,)):
                check('sqlite_snapshot_bytes_'+run_id+'_'+s['process_id'],hashlib.sha256(s['payload']).hexdigest()==s['payload_digest']
                      and s['state_digest']==next(p['state_digest'] for p in view['processes'] if p['process_id']==s['process_id']))
        ack=[tuple(r) for r in con.execute('SELECT run_id,operation_id,acknowledged,length(emission) FROM outbox WHERE acknowledged<>0')]
        check('one_local_ack_only',ack==[('crash-resume','text:009',1,None)])
        for x in con.execute('SELECT run_id,operation_id,emission_digest,emission FROM outbox WHERE acknowledged=0'):
            check('sqlite_outbox_hash_'+x['run_id']+'_'+x['operation_id'],hashlib.sha256(x['emission']).hexdigest()==x['emission_digest'])
        con.close();check('database_unchanged',ident(database)==db_before)
        check('reported_reference_values',report['original_reference']['passed'] is True and
              all(x is True for x in report['original_reference']['exact_equalities'].values()) and
              all(x==0 for x in report['original_reference']['max_abs_errors'].values()) and
              all(x is True for x in report['final_state_equal'].values()))
        check('state_digest_binding',all(p['state_digest']==resume['final_state_digests'][p['process_id']] for p in a['processes']))
        check('declared_scope',report['training_updates']==0 and report['external_delivery_acknowledged'] is False
              and report['objective']['same_context_multimodal_claim'] is False
              and report['objective']['ndu_utility_or_global_optimality_claim'] is False)
        for label,env in (('full',report['environment']),('resume',resume['environment'])):
            check('environment_'+label,env['cpu_affinity']==[0,1] and env['threads']==2 and env['interop_threads']==1
                  and env['per_process_rlimit_as']==[2147483648,2147483648] and env['wall_seconds']<120)
        check('all_original_artifacts_unchanged',all(ident(ROOT/r['path'])=={k:r[k] for k in ('bytes','sha256')} for r in inventory['files']))
        details=dict(original_receipt=ident(ROOT/'ROG_RUN_RECEIPT.json'),qualification=ident(ROOT/'results/QUALIFICATION.json'),
            source_freeze=ident(freeze_path),verified_source_count=len(freeze['files']),artifact_count=22,
            input_count=len(report['inputs']),causal_events_per_successful_run=72,reservations_per_run=36,
            actual_owner_event_counts=[len(a['events']),len(b['events'])],fixed_successful_cost=LIMITS,
            actual_prefix=prefix,actual_suffix=tail,actual_parent=parent,actual_full_forwards=all_forward,
            parent_pid=receipt['scientific_pid'],crash_pid=crash['pid'],resume_pid=resume['pid'],
            reported_original_reference=report['original_reference'],reported_final_state_equal=report['final_state_equal'],
            process_tree_stopped_seconds=receipt['process_tree_stopped_wall_seconds'],
            cgroup_peak_bytes=int(receipt['cgroup_after']['fields']['memory.peak']),storage=report['storage'])
        passed=True
    except BaseException:
        error=traceback.format_exc();(OUT/'failure.txt').write_text(error)
    result=dict(schema='hepta.durable-real-independent-artifact-review.v1',passed=passed,checks=CHECKS,
        details=details,error=error,elapsed_seconds=time.perf_counter()-started,
        reviewer_source=ident(Path(__file__)),original_artifacts_modified=False,
        model_or_torch_imports=0,native_or_scientific_reruns=0,tensor_numerics_independently_replayed=False,
        scope='Independent original-byte identities, full JSON relations, causal/reservation arithmetic, read-only SQLite rows and BLOB hashes; numerical equality remains the original frozen scientific observation.')
    raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    (OUT/'REVIEW.json').write_bytes(raw)
    print(json.dumps(dict(passed=passed,checks=len(CHECKS),review_path=str(OUT/'REVIEW.json'),review=ident(OUT/'REVIEW.json'),error=error)),flush=True)
    return 0 if passed else 1


if __name__=='__main__':
    raise SystemExit(main())
