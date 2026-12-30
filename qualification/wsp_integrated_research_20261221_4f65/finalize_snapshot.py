"""Publishable documents from observed results; no scientific calls."""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path('/workspace/scratch/4f65de059a71')
HERE=Path(__file__).resolve().parent
OUT=HERE/'public'
OUT.mkdir(exist_ok=True)
clock=json.loads((HERE/'CLOCK_OBSERVATION.json').read_text())
stamp=datetime.strptime(clock['current_time'],'%Y-%m-%d %H:%M:%S UTC').replace(tzinfo=timezone.utc)
local=stamp.astimezone(ZoneInfo('America/New_York'))
report_name='Hepta_WSP_Integrated_Research_20261221_4f65_ZH.md'
ledger_name='Hepta_WSP_Execution_Ledger_20261221_4f65.json'
old_report=ROOT/'deliverables'/report_name
old_ledger=ROOT/'deliverables'/ledger_name
assert os.getxattr(old_report,'user.library-file-version')==b'3'
assert os.getxattr(old_ledger,'user.library-file-version')==b'3'
prior=HERE/'previous_library_version3';prior.mkdir(exist_ok=True)
for src in [old_report,old_ledger]:
    dst=prior/src.name
    if not dst.exists():dst.write_bytes(src.read_bytes())
    else:assert dst.read_bytes()==src.read_bytes()
old=json.loads(old_ledger.read_text())
ledger=json.loads((HERE/'LEDGER_DRAFT.json').read_text())
ledger['assembled_at_utc']=stamp.isoformat()
ledger['assembled_at_user_timezone']=local.isoformat()
ledger['integration']['prior_snapshot_0620_EST']=old['integration']
ledger['session_calendar_window']={'start_utc':'2026-12-21T05:18:00+00:00','snapshot_utc':stamp.isoformat(),'elapsed_seconds':(stamp-datetime(2026,12,21,5,18,tzinfo=timezone.utc)).total_seconds(),'not_assistant_CPU_or_continuous_attention_measurement':True,'twenty_hours_claimed_completed':False}
ledger['assembly']['reviewed_Bellman_v3_library_file_id']='libfile_fde3_f-ac74ff5968f881919426f665aeb45532_8da960a3c0b48191a74898256d846263'
assert len({s['id']for s in ledger['stages']})==len(ledger['stages'])==62
(OUT/ledger_name).write_text(json.dumps(ledger,ensure_ascii=False,indent=2)+'\n')
current=(HERE/'CURRENT_UPDATE_ZH.md').read_text().replace('{{AS_OF_EST}}',local.strftime('%Y-%m-%d %H:%M:%S EST'))
assert '{{' not in current
(OUT/report_name).write_text(current+old_report.read_text())

theory=OUT/'bellman_potential_v3';theory.mkdir(exist_ok=True)
for rel in [
    'owner_inputs/bellman_potential_v3_20261221/BELLMAN_POTENTIAL_SHARED_PARAMETER_PROGRAM_V3_ZH.md',
    'owner_inputs/bellman_potential_v3_20261221/REVISION_IDENTITY.json',
    'owner_inputs/bellman_potential_v3_20261221/revise_from_retained_v1.py',
    'owner_inputs/bellman_potential_v3_20261221/delivery/Hepta_Bellman_Potential_Shared_Parameter_Editing_20261221_4f65_ZH.md',
    'owner_inputs/bellman_potential_v3_20261221/delivery/ASSEMBLY_RECEIPT.json',
    'owner_inputs/bellman_potential_v3_20261221/delivery/LIBRARY_LOCAL_METADATA_VERIFIED.json',
    'neuron_audit/bellman_potential_math_review/ORIGINAL_DOCUMENT.md',
    'neuron_audit/bellman_potential_math_review/INDEPENDENT_REVIEW_ZH.md',
    'neuron_audit/bellman_potential_math_review/v3_delta/INDEPENDENT_STATIC_DELTA_REVIEW_ZH.md',
    'neuron_audit/bellman_potential_math_review/v3_delta/RESULT.json']:
    src=ROOT/rel;dst=theory/src.name
    assert not dst.exists() or dst.read_bytes()==src.read_bytes()
    dst.write_bytes(src.read_bytes())
for name in ['assemble_ledger.py','finalize_snapshot.py','ASSEMBLY_SOURCE_PINS.json']:
    (OUT/name).write_bytes((HERE/name).read_bytes())
rows=[]
for p in sorted(OUT.rglob('*')):
    if p.is_file():
        b=p.read_bytes();rows.append({'path':str(p),'relative_path':str(p.relative_to(OUT)),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob_sha':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()})
receipt={'schema':'hepta.wsp.integrated-snapshot-assembly.v5','as_of_utc':stamp.isoformat(),'as_of_EST':local.isoformat(),'files':rows,'stage_count':len(ledger['stages']),'new_scientific_calls':0,'original_v3_report_bytes':old_report.stat().st_size,'original_v3_report_sha256':hashlib.sha256(old_report.read_bytes()).hexdigest(),'original_v3_ledger_bytes':old_ledger.stat().st_size,'original_v3_ledger_sha256':hashlib.sha256(old_ledger.read_bytes()).hexdigest(),'expected_library_previous_version':3,'original_history_retained':True}
(HERE/'ASSEMBLY_RECEIPT.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'report_bytes':(OUT/report_name).stat().st_size,'ledger_bytes':(OUT/ledger_name).stat().st_size,'stage_count':len(ledger['stages']),'public_files':len(rows),'new_scientific_calls':0},indent=2))
