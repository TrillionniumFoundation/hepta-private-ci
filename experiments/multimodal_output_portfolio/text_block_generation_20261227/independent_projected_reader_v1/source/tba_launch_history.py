"""Bind one explicit launch recovery without erasing the historical unknown.

Only original controller returns are interpreted. No process API, launch,
retirement, service mutation, or scientific callback is invoked here.
"""
import json
from actor72_io import save
from tba_contract import SCIENTIFIC_KEY


def audit(raws, request, start, expected, tool, out, check):
    original=json.loads(raws['INITIAL_NORMAL_REQUEST.json'])
    first=tool(raws['INITIAL_NORMAL_START.tool.json'])
    reused=tool(raws['SAME_KEY_RECONCILIATION.tool.json'])
    retire_request=json.loads(raws['RETIRE_UNKNOWN_REQUEST.json'])
    retired=tool(raws['RETIRE_UNKNOWN.tool.json'])
    decision=json.loads(raws['LAUNCH_RECOVERY_DECISION.json'])
    old=first['job'];new=start['job'];digest=old['request_digest']
    check('historical initial request is frozen scientific request',original==expected
          and original['idempotency_key']==SCIENTIFIC_KEY)
    check('initial START explicitly unknown',first['reused'] is False
          and old['launch_state']=='launch_unknown'
          and first['launch']['outcome']=='unknown'
          and first['launch']['status_authoritative'] is False
          and first['launch']['automatic_retry'] is False)
    for k in ('args','cwd','executable','host','idempotency_key'):
        check('historical initial START exact '+k,old[k]==original[k])
    check('same key queried without relaunch',reused['reused'] is True
          and reused['retried_launch'] is False and reused['launch'] is None
          and reused['job']['id']==old['id']
          and reused['job']['request_digest']==digest
          and reused['status']['job_id']==old['id']
          and reused['status']['outcome']=='unknown'
          and reused['status']['status_authoritative'] is False)
    check('retire exact original request identity',retire_request=={
          'host':original['host'],'job_id':old['id'],
          'expected_request_digest':digest,'acknowledge_historical_unknown':True})
    check('future launch fenced while old execution remains unknown',
          retired['schema']=='hepta.process-retire-unobserved-result.v1'
          and retired['job_id']==old['id'] and retired['request_digest']==digest
          and retired['state']=='retired_unobserved'
          and retired['future_original_launch_fenced'] is True
          and retired['retirement_publication_confirmed'] is True
          and retired['historical_execution_outcome']=='unknown'
          and retired['current_process_quiescence_verified'] is False
          and retired['business_effects_reverted'] is False
          and retired['original_request_must_not_be_replayed'] is True)
    check('recovery changed only idempotency key',set(original)==set(request)
          and [k for k in original if original[k]!=request[k]]==['idempotency_key']
          and request['idempotency_key']==SCIENTIFIC_KEY+'-launch-recovery-1'
          and new['id']!=old['id'] and new['request_digest']==digest
          and new['launch_state']=='launched' and start['reused'] is False
          and start['launch']['ok'] is True)
    check('root recovery decision preserves unknown history',decision=={
          'changed_request_fields':['idempotency_key'],
          'current_process_quiescence_verified':False,
          'exclusive_output_directory_create_precedes_all_science':True,
          'fence_sha256':retired['fence_sha256'],
          'future_original_launch_fenced':True,'historical_execution_outcome':'unknown',
          'new_request_is_one_explicit_launch_recovery':True,
          'old_request_replayed_after_fence':False,'original_job_id':old['id'],
          'original_output_not_deleted_or_replaced':True,'original_request_digest':digest,
          'same_fixed_output_directory':True,'scientific_success_claimed':False,
          'source_and_scientific_budget_unchanged':True})
    result={'schema':'ndu.T.original-launch-recovery-review.v1','passed':True,
            'original_job':old['id'],'original_launch_state':'launch_unknown',
            'original_historical_execution':'unknown','future_original_launch_fenced':True,
            'current_original_process_quiescence_proved':False,
            'recovery_job':new['id'],'same_scientific_request_digest':digest,
            'only_request_change':'idempotency_key','automatic_retry':False,
            'unchanged_exclusive_output_directory':request['args'][request['args'].index('--output')+1],
            'missing_remote_directory_not_proof_of_no_execution':True,
            'evidence_is_controller_originals_not_new_process_observations':True}
    save(out/'LAUNCH_HISTORY_REVIEW.json',result)
    return result
