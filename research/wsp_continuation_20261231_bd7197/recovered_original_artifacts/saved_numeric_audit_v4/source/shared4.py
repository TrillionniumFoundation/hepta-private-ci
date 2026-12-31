"""Independent-budget saved-data audit; the original 360-second contract stays failed."""
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
V3=ROOT/'numeric_completion_v3';V2=ROOT/'continuation_v2';ORIGINAL=ROOT/'original_restored'
sys.path.insert(0,str(V3/'source'))
import shared3 as S3
from shared3 import digest,durable_json,read_json,environment,ORIGINAL_FREEZE,MODULE

EXECUTION_ID='bd719729-saved-numeric-audit-v4-LOCAL-once'
PRIOR_SECONDS=357.51868020099504
MAX_NEW_SECONDS=120.0
LEAF_SECONDS=120.0


def check_freeze4(path,expected):
    if digest(path)!=expected:raise ValueError('Independent audit freeze changed')
    f=read_json(path)
    if f['execution_id']!=EXECUTION_ID:raise ValueError('Wrong independent audit identity')
    for x in f['bound_files']:
        p=Path(x['path'])
        if p.is_symlink() or not p.is_file() or p.stat().st_size!=x['bytes'] or digest(p)!=x['sha256']:
            raise ValueError('Bound file changed: '+str(p))
    if environment()!=f['environment']:raise ValueError('Independent audit environment changed')
    return f


def check_review4(path,expected,freeze_sha):
    if digest(path)!=expected:raise ValueError('Independent source review changed')
    r=read_json(path)
    if not r.get('review_pass') or r.get('freeze_sha256')!=freeze_sha:raise ValueError('Review did not admit this audit')


def verify_prior_boundary4():
    old,v2,old_checkpoint=S3.verify_prior_boundary()
    a=V3/'actual_once';v3=read_json(a/'ACTUAL_EXECUTION.json');p=read_json(a/'NUMERIC_COMPLETION.json')
    stage=read_json(a/'NUMERIC_STAGE_RESULT.json');external=read_json(V3/'EXTERNAL_TERMINAL_OBSERVATION.json')
    q=read_json(a/'PREFIX_Q_CERTIFICATE.json')
    if v3['status']!='failed' or v3['counts_finalized'] or v3['new_scientific_seconds_to_failure_including_cleanup']!=41.54623983300007:
        raise ValueError('Third preserved failure changed')
    if stage['returncode']!=-15 or not stage['leaf_reaped'] or external['terminal_observation']['exit_code']!=1:
        raise ValueError('Real v3 failed external exit required')
    if digest(a/'NUMERIC_COMPLETION.json')!='6fee6ab0ee45af3c6c96cfae6e92e48209dfa97c0db990c501c40ffd51ea1da1':raise ValueError('V3 checkpoint bytes changed')
    if digest(a/'PREFIX_Q_CERTIFICATE.json')!='c4a9a59142277f56c78af65858420327c253a21efd664e0c47f9708a2f056963':raise ValueError('Saved first1024 q certificate changed')
    expected=dict(reference_event_updates=57344,reference_hypothesis_updates=688128,
        reference_histories_completed=768,maximum_mass_sum_bit_length=14096,deterministic_generator_replays=256)
    if p['status']!='running' or p['mechanical_checks_pass'] or p['reference_counters']!=expected:
        raise ValueError('Five-family mechanical checkpoint changed')
    if p['ideal_q_decision_ambiguous']!={'hcsn':0,'ewma':0} or not q['q_tolerance_pass']:
        raise ValueError('Required inherited numerical conditions missing')
    if any(a.rglob('*.pending')):raise ValueError('Different recoverable checkpoint exists')
    actual_prior=old['wrapper_seconds']+v2['new_scientific_seconds_to_failure_including_cleanup']+v3['new_scientific_seconds_to_failure_including_cleanup']
    if abs(actual_prior-PRIOR_SECONDS)>1e-10:raise ValueError('Preserved budget ledger changed')
    return old,v2,p
