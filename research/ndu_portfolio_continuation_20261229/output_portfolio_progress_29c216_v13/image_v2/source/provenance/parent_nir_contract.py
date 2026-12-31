"""Fixed source-only contract; no model or project import."""
from pathlib import Path
SCHEMA = "ndu.natural-image-two-action.v1"
KEY = "ndu-natural-image-two-action-29c21622-v1"
TASK_ROOT = Path("/home/qian-qi/HeptaRuntimeTasks") / KEY
SOURCE = TASK_ROOT / "source_package"
INTERPRETER = "/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python"
ORIGINAL_ROOT = "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/image_state_actual_rog_v1"
ARCHIVES = {
 "private": dict(path=ORIGINAL_ROOT+"/image_state_private_results.zip",bytes=4935850,sha256="4013e3658c21cf8fe0aaffcfa248cee5e13375852ad555eaff37f3e803cf3e0b"),
 "public": dict(path=ORIGINAL_ROOT+"/image_state_public_results.zip",bytes=48668,sha256="48d7c001e32521164f55c0419cbbd35919b8492d2254f712aa44b44814f91e6a")}
SUBSET = dict(bytes=1148663,sha256="db5c13d3e8b857dce0afca031f3d981497070391b4dc88077aabc9f363189a84")
ENVIRONMENT = dict(python="3.12.3",torch="2.9.1+cpu",numpy="2.3.5",byteorder="little",device="cpu",dtype="float32",scan_mode="sequential")
N, H, W, PREFIX = 8, 28, 28, 14
FROZEN_NATURAL = "research/ndu_portfolio_continuation_20261229/natural_inputs"
PHASES = ("common_prefix","hold_decode","continue_encode","continue_decode","whole28_control","mlp_baseline")
PHASE_MACS = (1017856,466944,1017856,466944,2502656,527752)
LINEAR_COUNTS = (9,2,9,2,11,3)
TOTAL_MACS = 6000008
MODEL_OUTPUTS = ("HOLD","CONTINUE","FULL","MLP","ZERO","HALF")
PRODUCER_FLAGS = ("exact_source_and_original_assets_reviewed","finite_experiment_and_new_resource_profile_reviewed","current_runtime_environment_admitted")
READER_FLAGS = ("complete_producer_H_lifecycle_reviewed","complete_original_output_and_source_readback_reviewed","source_and_input_identities_admitted")
LIMITS = {
 "producer": dict(work_seconds=120,close_seconds=30,absolute_seconds=150,cpu_soft=90,cpu_hard=120,address_space_bytes=3*1024**3,file_bytes=8*1024**2,output_bytes=16*1024**2,names=128,archive_bytes=24*1024**2),
 "reader": dict(work_seconds=120,close_seconds=30,absolute_seconds=150,cpu_soft=90,cpu_hard=120,address_space_bytes=768*1024**2,file_bytes=2*1024**2,output_bytes=8*1024**2,names=64,archive_bytes=12*1024**2)}
SPLIT_TOLERANCE = (1,1000000)
QUALITY_FLOAT_TOLERANCE = (1,2**36)
SOURCE_MAX = 2*1024**2
SOURCE_NAMES_MAX = 64
ZIP_MEMBER_LIMIT = 128

