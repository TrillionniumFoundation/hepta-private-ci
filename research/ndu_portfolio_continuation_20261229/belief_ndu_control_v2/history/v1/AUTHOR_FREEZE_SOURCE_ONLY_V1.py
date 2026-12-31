"""Freeze the paper and read-only dependencies; no scientific evaluation."""
from pathlib import Path
import ast, hashlib, json
W=Path('/workspace/scratch/ca8ebade3ce1');B=Path(__file__).parent
def identity(p):
    b=p.read_bytes()
    return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'lines':len(b.splitlines())}
paths=[B/'BELIEF_NDU_CONTROL_V1_ZH.md',Path(__file__),
 W/'root_persistent/encoder_control_reduction_source_v1/ENCODER_CONTROL_REDUCTION_V1_ZH.md',
 W/'root_persistent/root_encoder_control_acceptance_v1/ROOT_SOURCE_ACCEPTANCE_V1.json',
 W/'root_persistent/continuation_moment_calibration_source_v1/CONTINUATION_MOMENT_CALIBRATION_V1_ZH.md',
 W/'general_persistent/continuation_moment_calibration_source_review_v1/INDEPENDENT_SOURCE_REVIEW_V1.json',
 W/'root_persistent/root_moment_calibration_acceptance_v1/ROOT_SOURCE_ACCEPTANCE_V1.json']
rows=[identity(p) for p in paths];ast.parse(Path(__file__).read_text())
assert rows==[identity(p) for p in paths]
freeze={'schema':'hepta.belief-ndu-control-source-freeze.v1','status':'SOURCE_ONLY_INDEPENDENT_REVIEW_PENDING',
 'files':rows,'same_bytes_before_after':True,'candidate_imports':0,'scientific_executions':0,
 'numerical_roots':0,'model_calls':0,'media_reads':0,'provider_calls':0,
 'publication_authorized':False,'numerical_execution_authorized':False,
 'scope':'Finite known joint kernel and fixed observable filtration; deterministic nonanticipating policies.',
 'primary_sources':[
 {'doi':'10.1287/opre.21.5.1071','ref':'turn303475128search8','read_scope':'Author-uploaded original paper excerpt; classical risk-neutral control background.'},
 {'doi':'10.1016/j.ejor.2021.04.030','ref':'turn396089492search12','read_scope':'Publisher abstract and bibliographic metadata only; full paper not read.'}],
 'new_proofs':'Complete finite nested NDU derivation and three symbolic examples in the new paper.'}
p=B/'SOURCE_FREEZE_V1.json';p.write_text(json.dumps(freeze,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'paper':rows[0],'freeze':identity(p),'originals':len(rows)},ensure_ascii=False))
