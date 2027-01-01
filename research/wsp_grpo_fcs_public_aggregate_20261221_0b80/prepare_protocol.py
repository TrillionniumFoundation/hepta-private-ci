"""Source pinning only: target modules and public numerical data are not executed."""
from pathlib import Path
import ast,hashlib,json

root=Path(__file__).resolve().parent
names=['METHOD_AND_SCOPE_ZH.md','audit_core.py','qualifications.py','run_once.py','prepare_protocol.py','PINNED_SOURCE_IDENTITIES.json']
source_index=json.loads((root/'PINNED_SOURCE_IDENTITIES.json').read_text())
names += ['vendor/'+r['path'] for r in source_index['files']]
sources={}
for name in names:
    raw=(root/name).read_bytes()
    if name.endswith('.py'):
        ast.parse(raw,filename=name)
    sources[name]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
p=dict(schema='hepta.wsp-grpo-public-audit.v1',event='wsp0b80-grpo-fcs-public-aggregate-once-v1',
    status='DRAFT_NOT_FOR_EXECUTION',sources=sources,
    source_repository=source_index['repository'],source_commit=source_index['commit'],
    previously_exposed_table=True,confirmatory_preregistration_claimed=False,
    scope=dict(settings=20,methods=3,metrics=3,integer_marginals=180,
        upstream_FCS_synthetic_cases=16,transport_3sample_matrices=816,
        holm_families=8,tests_each=20,model_forwards=0,BP_steps=0),
    limits=dict(CPU_soft=12,CPU_hard=13,AS_bytes=256*1024**2,wall_alarm=20,timeout=25,
                total_output_bytes=4*1024**2,terminal_reserve=256*1024),
    raw_paired_predictions_available=False,synthetic_flow_witnesses_are_real_predictions=False,
    original_paired_p_values_recomputed=False,real_checkpoint_replication_completed=False)
raw=(json.dumps(p,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
(root/'PROTOCOL_DRAFT.json').write_bytes(raw)
print(json.dumps(dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),sources=len(sources),target_modules_executed=0)))
