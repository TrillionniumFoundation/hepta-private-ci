"""Freeze a separately budgeted saved-data audit; no model or numerical execution."""
import argparse
from datetime import datetime,timezone
from pathlib import Path
from shared4 import *


def resource_admission():
    memory={}
    for line in Path('/proc/meminfo').read_text().splitlines():
        name,value=line.split(':',1)
        if name in ('MemAvailable','MemTotal'):memory[name]=int(value.split()[0])*1024
    disk=os.statvfs(ROOT)
    result=dict(observed_utc=datetime.now(timezone.utc).isoformat(),memory=memory,
        filesystem_available_bytes=disk.f_bavail*disk.f_frsize,affinity=sorted(os.sched_getaffinity(0)),
        required_free_memory_bytes=1342177280,required_free_disk_bytes=134217728,
        provider='LOCAL_OFFLINE_SAVED_DATA_AUDIT',cloud_execution_attempted=False)
    if memory['MemAvailable']<result['required_free_memory_bytes'] or result['filesystem_available_bytes']<result['required_free_disk_bytes']:
        raise RuntimeError('Insufficient resources for one bounded saved-data audit')
    if not result['affinity']:raise RuntimeError('No admitted CPU')
    return result


def main(output):
    verify_prior_boundary4()
    previous_freeze=V3/'NUMERIC_FREEZE.json'
    if digest(previous_freeze)!='782fbee60f38c4af241fb8e735f742fed40e3a704e8d55791ca5c6cc8c74ce90':raise ValueError('V3 freeze changed')
    if digest(V3/'NUMERIC_COMPLETION_V3_FULL_EVIDENCE.zip')!='6948a4935d770687b83e99bbe800116e477ece5803e2e662b99674c7bc3894b8':raise ValueError('V3 archive changed')
    expected={Path(x['path']):x['sha256'] for x in read_json(previous_freeze)['bound_files']}
    extras=[previous_freeze,V3/'INDEPENDENT_SOURCE_REVIEW.json',V3/'EXTERNAL_DISPATCH_OBSERVATION.json',
        V3/'EXTERNAL_TERMINAL_OBSERVATION.json',V3/'NUMERIC_COMPLETION_V3_FULL_EVIDENCE.zip']
    extras += [p for p in (V3/'actual_once').rglob('*') if p.is_file()]
    for directory in ('exact_dyadic_readout_v1','exact_dyadic_readout_v2'):
        extras += [p for p in (ROOT/directory).rglob('*') if p.is_file()]
    extras += [ROOT/'independent_hia_review'/name for name in (
        'EXACT_DYADIC_READOUT_INDEPENDENT_REVIEW.json','V3_ACTUAL_FAILURE_INDEPENDENT_REVIEW.json',
        'V2_ACTUAL_FAILURE_INDEPENDENT_REVIEW.json','Q_BANK_GLOBAL_BOUND_REVIEW_ZH.md')]
    here=Path(__file__).resolve().parent
    required=('shared4.py','extract_rules4.py','prepare4.py','audit_worker.py','audit_owner.py','dyadic_readout.py',
        'original_tail_rules.py','original_final_rules.py','RULE_DERIVATION.json','PROTOCOL_ZH.md')
    extras += [here/name for name in required]
    extras += [p for p in (here.parent/'drafts').rglob('*') if p.is_file()]
    for path in extras:expected[path]=digest(path)
    for path,sha in expected.items():
        if path.is_symlink() or digest(path)!=sha:raise ValueError('Bound input identity changed')
    for p in here.glob('*.py'):compile(p.read_text(),str(p),'exec')
    output=Path(output).resolve()
    f=dict(schema='hepta.saved-data-audit-freeze.bd7197.v4',execution_id=EXECUTION_ID,
        frozen_utc=datetime.now(timezone.utc).isoformat(),adapter_root=str(here),root=str(ROOT),
        source_root=str(ORIGINAL/'source'),output_root=str(output.parent/'actual_once'),
        artifact_path=str(output.parent/'SAVED_NUMERIC_AUDIT_V4_FULL_EVIDENCE.zip'),environment=environment(),
        resource_admission=resource_admission(),
        bound_files=[dict(path=str(p),bytes=p.stat().st_size,sha256=sha) for p,sha in sorted(expected.items())],
        budget=dict(original_failed_seconds=240.11971519999497,v2_failed_scientific_seconds=75.852725168,
            v3_failed_scientific_seconds=41.54623983300007,original_360_second_contract_status='CLOSED_FAILED',
            original_contract_actual_seconds=PRIOR_SECONDS,original_contract_unused_seconds=360-PRIOR_SECONDS,
            prior_scientific_seconds=PRIOR_SECONDS,new_audit_budget_is_separate=True,
            maximum_new_scientific_seconds=MAX_NEW_SECONDS,leaf_seconds=LEAF_SECONDS,outer_seconds=180,
            cpu_count=1,wrapper_address_space_bytes=67108864,leaf_address_space_bytes=1006632960),
        expected_new_actual=dict(core_calls=0,integer_reference_histories=384,integer_reference_events=32768,
            integer_reference_hypotheses=393216,derived_exact_mirror_references=128,generator_replays=256,
            tail_readout_enclosures=4096,bootstrap_invocations=1),
        old_killed_checker_actual_bounds=dict(reference_histories=[1024,1280],reference_events=[81920,98304],
            reference_hypotheses=[983040,1179648],generator_replays=[1024,1280],bootstrap_invocations=[4,5],
            readout_enclosures=[16384,20480]),
        v3_killed_checker_actual_bounds=dict(reference_histories=[768,1024],reference_events=[57344,81920],
            reference_hypotheses=[688128,983040],generator_replays=[256,512],bootstrap_invocations=[1,2],
            readout_enclosures=[4096,8192]),
        inherited_validation=dict(mechanical_rows=1280,statistic_families=5,q_tolerance_certified_rows=1024),
        unique_logical_reference_histories=1536,main_and_cold_replay=False,original_three_failures_preserved=True,
        scientific_dispatches_at_freeze=0,production_writes=0)
    durable_json(output,f,exclusive=True);check_freeze4(output,digest(output))
    print(json.dumps(dict(path=str(output),sha256=digest(output),bound_files=len(f['bound_files']),science_calls=0)))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();main(a.output)
