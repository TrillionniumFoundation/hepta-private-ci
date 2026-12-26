"""Whitelist saved observations only; no network, model, ledger or service action."""
import hashlib,json
from pathlib import Path
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parent
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def ny(ms):return datetime.fromtimestamp(ms/1000,timezone.utc).astimezone(ZoneInfo('America/New_York')).isoformat()
def main():
    P=ROOT/'private';originals={}
    def load(name):
        b=(P/name).read_bytes();originals[name]=pin(b);return json.loads(b)
    raw=load('READ.raw.json');interval=load('READ_INTERVAL.json')
    if raw['atomic_snapshot'] is not False or raw['truncated'] or len(raw['files'])!=3:raise ValueError('three full non-atomic files')
    data={};identities={}
    for f in raw['files']:
        b=f['text'].encode();role=Path(f['path']).parent.name
        if not f['eof'] or pin(b)!={'bytes':f['size'],'sha256':f['sha256']} or role in data:raise ValueError('original file identity')
        if (P/(role+'.status.json')).read_bytes()!=b:raise ValueError('saved file bytes')
        originals[role+'.status.json']=pin(b);data[role]=json.loads(b)
        identities[role]={**pin(b),'version':f['version'],'source_time_new_york':ny(data[role]['at_ms'])}
    if set(data)!={'control','input','evaluation'}:raise ValueError('fixed roles')
    regraw=load('REGISTRATION_READ.raw.json');f=regraw['files'][0];b=f['text'].encode()
    if len(regraw['files'])!=1 or not f['eof'] or pin(b)!={'bytes':f['size'],'sha256':f['sha256']}:raise ValueError('registration identity')
    reg=json.loads(b)
    x=load('EXECUTION_RESULT.json');terminal=load('EXECUTION_STATUS.raw.json');read=load('EXECUTION_READ.raw.json')
    stdout=bytes.fromhex(read['stdout']['bytes_hex'])
    if pin(stdout)!=originals['EXECUTION_RESULT.json'] or not read['stdout']['eof'] or read['stdout']['next_offset']!=len(stdout) or bytes.fromhex(read['stderr']['bytes_hex']):raise ValueError('complete exact diagnostic stdout')
    if not (terminal['state']=='succeeded' and terminal['exit_code']==0 and terminal['output_durable'] and terminal['output_complete'] and terminal['terminal_publication_confirmed']):raise ValueError('trusted read-only terminal')
    c,i,e=(data[n] for n in ['control','input','evaluation']);health=i['data_health'];rd=c['resource_diagnostics']['resource_diagnostics'];lr=c['latest_candidate_registration']
    if lr['candidate_id']!=reg['candidate_id']:raise ValueError('same registered candidate')
    priorraw=(ROOT.parent/'fresh_read_v5/FRESH_STATUS.public.json').read_bytes();prior=json.loads(priorraw)
    result={'schema':'hepta.wsp.pocket4.bounded-status-read.v6',
      'scope':'Three independently version-bound current status files, one linked historical registration receipt, and a later bounded service/journal observation. These are not an atomic host snapshot.',
      'read_interval_utc':interval,'source_files':identities,
      'training':{k:c[k] for k in ['state','reason','job_counts','current_blockers','last_candidate_id']},
      'registration':{k:lr[k] for k in ['candidate_id','parent_id','state','training_state','reason','future_observations','trial_allocated','registration_is_performance_result','next_action']},
      'registration_times':{'checked_new_york':ny(lr['checked_at_ms']),'training_end_new_york':ny(lr['candidate_window']['training_end_ms']),'embedded_historical_event_not_new_training':True},
      'checkpoint_registration_identity':{'candidate_manifest_sha256':reg['candidate_manifest_sha256'],'adapter_sha256':reg['price_calibration']['adapter_sha256'],
          'current_control_points_to_this_receipt':True,'receipt':{**pin(b),'version':f['version']},
          'receipt_event_new_york':ny(reg['checked_at_ms']),'new_weights_hash_or_tensor_scan':False,
          'scope':'Freshly read registration metadata identifies the previously registered candidate. Actual checkpoint files were not reread or rehashed.'},
      'resources':{'available_bytes':rd['memory_bytes']['MemAvailable'],'minimum_available_bytes':rd['minimum_available_bytes'],'full_memory_psi':rd['full_memory_psi'],'current_reasons':rd['reasons'],'causality':rd['workload_attribution']['causality']},
      'capture':{k:health[k] for k in ['data_state','quote_fresh_now','last_valid_quote_unknown','current_segment_counts','prior_regular_session_outage_unrecovered']},
      'capture_progress':{k:health['collector_progress'][k] for k in ['failure_reasons','count_semantics','started_at_ms','first_continuous_failure_ms']},
      'calendar_report':{k:health['calendar'][k] for k in ['calendar_regular_session_open','classification','next_regular_calendar_open_new_york','realtime_quote_subscription_admitted_by_calendar','trade_authority','calendar_holidays_and_scheduled_outages_not_proven']},
      'training_window':{k:c['training_window_preflight'][k] for k in ['ready','reason','future_data_availability_proven','training_budget_ms','trial_allocated']},
      'evaluation':{k:e[k] for k in ['active_prediction_workers','counts','observed','censored','latest_quote_ms','latest_quote_scope','canonical_owner_connected']},
      'reported_authority':{'automatic_trading':c['automatic_trading'],'broker_orders_sent':c['broker_orders_sent'],'automatic_promotion':c['automatic_promotion'],'old_mlp_training_enabled':c['old_mlp_training_enabled'],'observer_has_changed_none_of_these':True},
      'execution_observation':{'started_new_york':ny(x['started_unix_ns']/1000000),'finished_new_york':ny(x['finished_unix_ns']/1000000),'result_identity':originals['EXECUTION_RESULT.json'],
        'trusted_terminal_identity':originals['EXECUTION_STATUS.raw.json'],
        'units':{n:{'returncode':v['returncode'],'properties':{k:a for k,a in v['properties'].items() if not k.endswith('Timestamp')}} for n,v in x['units'].items()},
        'E5':{'journal_records_requested':24,'journal_records_observed':len(x['journal']['records']),'predicate':'IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID','matching_records':x['journal']['e5_invalid_records'],
            'matching_record_times_new_york':[ny(int(r['at_unix_us'])/1000) for r in x['journal']['records'] if r['e5_invalid_predicate_observed']],
            'ledger_not_read_or_modified':True,'terminal_order_evidence_not_created':True,'permissions_or_resume_not_granted':True}},
      'same_as_previous':{'job_counts':c['job_counts']==prior['training']['job_counts'],'candidate':c['last_candidate_id']==prior['training']['last_candidate_id'],'collector_segment':health['collector_progress']['started_at_ms']==prior['capture_progress']['started_at_ms']},
      'comparison':{'file':'fresh_read_v5/FRESH_STATUS.public.json',**pin(priorraw)},
      'observer_operations':{'status_files_read':3,'linked_registration_metadata_files_read':1,'new_model_weight_reads':0,'model_forward':0,'training':0,'broker_queries':0,'orders':0,'service_changes':0,'ledger_access':0,'readonly_service_queries':2,'bounded_execution_journal_records':24},
      'claim_scope':'Status, metadata references and service failure predicates only. No claim of full host census, actual checkpoint-byte immutability, closed order terminal, fresh quote recovery or trading performance.'}
    out=(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    if any(s in out for s in [b'/home/',b'/workspace/',b'ssh://',b'qian-qi']):raise ValueError('private projection')
    with (ROOT/'FRESH_STATUS.public.json').open('xb') as w:w.write(out)
    for n,p in originals.items():
        if pin((P/n).read_bytes())!=p:raise ValueError('original changed')
    receipt={'schema':'hepta.pocket4.saved-projection.v6','public':pin(out),'source_files':identities,'private_originals':originals,'originals_before_after_equal':True,'original_file_bytes_modified':False,'projection_method':'explicit field whitelist from saved original tool read; no scientific re-execution','new_remote_calls_during_projection':0}
    with (ROOT/'PROJECTION_RECEIPT.json').open('xb') as w:w.write((json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps({'public':pin(out),'E5_matching_records':result['execution_observation']['E5']['matching_records'],'job_counts':result['training']['job_counts'],'source_files':identities}))
if __name__=='__main__':main()
