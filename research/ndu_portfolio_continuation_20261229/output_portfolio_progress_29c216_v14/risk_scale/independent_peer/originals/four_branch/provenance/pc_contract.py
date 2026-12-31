"""Frozen pilot registration. This file is data plus stdlib; no experiment."""
from pathlib import Path
SCHEMA="ndu.postencoder-image-output-control.v1"
KEY="ndu-postencoder-image-output-control-29c21622-v1"
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks")/KEY
TASK_ROOT=ROOT
SOURCE=ROOT/"source_package"
INTERPRETER="/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python"
ENVIRONMENT={"python":"3.12.3","torch":"2.9.1+cpu","numpy":"2.3.5","byteorder":"little"}
ARCHIVES={
 "private":{"path":str(ROOT/"asset_inputs/private.zip"),"bytes":4935850,"sha256":"4013e3658c21cf8fe0aaffcfa248cee5e13375852ad555eaff37f3e803cf3e0b"},
 "public":{"path":str(ROOT/"asset_inputs/public.zip"),"bytes":48668,"sha256":"48d7c001e32521164f55c0419cbbd35919b8492d2254f712aa44b44814f91e6a"}}
FROZEN_NATURAL="research/ndu_portfolio_continuation_20261229/natural_inputs"
REGIONS=("refiner_train","selector_fit","selection_gate","diagnostic_test")
COUNTS=(64,16,16,8)
WARMUP_UPDATES=16
SELECTOR_UPDATES=16
HORIZON=2
SEED=2955
COST_DENOMINATOR=1<<26
COST={"full_encoder":254464,"hidden_affine":8192,"decode":50176,
      "refinement":6144,"selector":260,"base":312832,"continue":56320,"mlp":65969}
REFINER_SHAPES=(("A",(32,128)),("a",(32,)),("B",(64,32)),("b",(64,)))
SELECTOR_SHAPES=(("weight",(2,130)),("bias",(2,)))
LIMITS={
 "producer":{"work_seconds":180,"close_seconds":30,"absolute_seconds":210,"cpu_soft":120,"cpu_hard":150,
  "address_space_bytes":4<<30,"file_bytes":8<<20,"output_bytes":64<<20,"names":192,"archive_bytes":72<<20},
 "reader":{"work_seconds":120,"close_seconds":30,"absolute_seconds":150,"cpu_soft":90,"cpu_hard":120,
  "address_space_bytes":768<<20,"file_bytes":2<<20,"output_bytes":8<<20,"names":64,"archive_bytes":12<<20}}
SOURCE_MAX=2<<20
SOURCE_NAMES_MAX=64
ZIP_MEMBER_LIMIT=128
PRODUCER_FLAGS=("new_source_and_complete_assets_reviewed","fixed_splits_exposed_test_and_forced_warmup_reviewed",
 "new_training_resource_profile_and_observed_runtime_reviewed")
READER_FLAGS=("full_new_producer_H_lifecycle_reviewed","complete_retained_originals_reviewed",
 "source_and_input_generations_admitted")
# Per-state continuation is deterministic. No cross-image batch variance is
# substituted for a conditional risk law. Registered quality uses fixed uniform
# task weights only; the common scalar gamma is exactly one.
CONDITIONAL_RISK={"law":"dirac","gamma":[1,1],"h":[1,1],"beta":[0,1],"per_state_risk_penalty":0}
MAX_TENSOR_BUNDLE_BYTES=1<<20
MAX_TENSOR_FIELDS=512
