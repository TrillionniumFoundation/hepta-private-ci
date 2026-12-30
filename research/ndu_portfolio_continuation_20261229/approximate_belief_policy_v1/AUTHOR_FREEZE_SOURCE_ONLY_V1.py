"""Freeze a symbolic derivation and exact dependencies; no scientific execution."""
from pathlib import Path
import ast
import hashlib
import json

W=Path('/workspace/scratch/ca8ebade3ce1')
B=Path(__file__).parent
paths=[
 B/'APPROXIMATE_BELIEF_POLICY_V1_ZH.md',
 Path(__file__),
 W/'root_persistent/belief_ndu_control_source_v2/BELIEF_NDU_CONTROL_V2_ZH.md',
 W/'root_persistent/belief_ndu_control_source_v2/SOURCE_FREEZE_V2.json',
 W/'natural_persistent/belief_ndu_control_source_review_v1/INDEPENDENT_MATH_REVIEW_V1.json',
 W/'root_persistent/encoder_control_reduction_source_v1/ENCODER_CONTROL_REDUCTION_V1_ZH.md',
 W/'root_persistent/continuation_moment_calibration_source_v1/CONTINUATION_MOMENT_CALIBRATION_V1_ZH.md',
 W/'root_persistent/root_moment_calibration_acceptance_v1/ROOT_SOURCE_ACCEPTANCE_V1.json',
]
def pin(p):
 raw=p.read_bytes()
 return dict(path=str(p),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),lines=len(raw.splitlines()))
before=[pin(p) for p in paths]
assert before[0]['sha256']=='20ca12e6de5945af737d95c3bec2f785282e677f06e247a20d081367f1625127'
assert before[2]['sha256']=='14e4f546e2b5849e26835cd37f10d116530d90a74023e6b780e8bca1b0cccf49'
assert before[3]['sha256']=='28f007a1868c3a5e4ffbf6bdcc11bdac72204a9bebb9abe43ebac623dd495487'
assert before[4]['sha256']=='4d2562c25b00427976682315a416c0a776cbefe5198b5c87dcf32aaba3d85278'
ast.parse(Path(__file__).read_text())
assert before==[pin(p) for p in paths]
report=dict(schema='hepta.approximate-belief-policy-source-freeze.v1',
 status='SOURCE_ONLY_INDEPENDENT_MATH_REVIEW_PENDING',files=before,
 scope='Finite common task, joint hidden kernel, observable filtration and complete deterministic feedback.',
 dependency_review_scope='Belief V1 has independent 28-check peer; V2 is only S01-S03 clarification, its delta peer remains separate.',
 proofs=['weighted continuation Lipschitz','law-TV bound','conditional probability denominator cancellation',
 'controlled history-law coupling','uniform complete-policy model comparison',
 'two-model policy regret','belief/action-value error and full feedback composition'],
 same_bytes_before_after=True,candidate_imports=0,filter_calls=0,root_solves=0,
 scientific_executions=0,model_calls=0,media_reads=0,provider_calls=0,
 publication_authorized=False,numerical_execution_authorized=False,
 unknowns=dict(natural_kernel_error=None,learned_posterior_error=None,
 statistical_coverage=None,full_physical_cost=None))
target=B/'SOURCE_FREEZE_V1.json'
with target.open('x') as out:out.write(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(dict(paper=before[0],freeze=pin(target),originals=len(before))))

