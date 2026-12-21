"""Display-only saved scalars and row identity; no new exact head arithmetic."""
import gzip
import hashlib
import json
import time
import zipfile
from fractions import Fraction as F
from pathlib import Path
root=Path(__file__).resolve().parent
started=time.process_time()
protocol=json.loads((root/'PROTOCOL_FROZEN.json').read_text())
run=root/'execution_v1'
result=json.loads((run/'RESULT_PUBLIC.json').read_text());parent=json.loads((run/'PARENT_RECEIPT.json').read_text())
gid=result['first_witness_group'];name='group_%05d_EXACT_WITNESS.private.json'%gid
witness=json.loads((run/name).read_text())
source=protocol['shared_inputs']['groups'];raw=Path(source['path']).read_bytes()
assert len(raw)==source['bytes'] and hashlib.sha256(raw).hexdigest()==source['sha256']
with zipfile.ZipFile(source['path']) as archive:
    rows=json.loads(gzip.decompress(archive.read('TARGET_ROWS.private.json.gz')))
comparisons=[]
for row in witness['comparisons']:
    comparisons.append(dict(unsafe_action=row['unsafe_action'],allowed_action=row['allowed_action'],strict=row['strict'],
        q0_margin_display=float(F(row['q0_margin_exact'])),lower_margin_display=float(F(row['lower_margin_exact'])),
        upper_margin_display=float(F(row['upper_margin_exact'])),exact_strings_preserved_in_witness=True))
summary=dict(group=gid,row_metadata=[dict(global_row=i,**rows[i]) for i in witness['row_indices']],comparisons=comparisons,
    parent_plus_child_CPU_seconds=parent['parent_cpu_seconds']+parent['child_user_seconds_observed']+parent['child_system_seconds_observed'],
    parent_entry_to_receipt_wall_seconds=parent['elapsed_entry_to_receipt_seconds'],
    actual_new_Q_forms=0,actual_new_value_or_advantage_calls=0,new_candidates=0,new_interval_breakpoints=0,
    source_result_sha256=hashlib.sha256((run/'RESULT_PUBLIC.json').read_bytes()).hexdigest(),
    source_witness_sha256=hashlib.sha256((run/name).read_bytes()).hexdigest(),cpu_seconds=time.process_time()-started)
(root/'SAVED_WITNESS_SUMMARY.private.json').write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n')
print(json.dumps(summary,sort_keys=True))
