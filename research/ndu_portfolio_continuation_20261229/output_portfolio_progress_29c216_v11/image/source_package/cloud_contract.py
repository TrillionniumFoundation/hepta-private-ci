"""One new CPU600 cloud experiment. No model import or scheduler operation."""
from pathlib import Path
PROFILE = "ndu.natural-image-two-action.colab.v1"
TASK = "ndu-natural-image-two-action-colab-29c21622-v1"
ROG_ROOT = Path("/home/qian-qi/HeptaRuntimeTasks") / TASK
PARENT_MF = "163772a5b226b8261220a0d2509bcb903f7c92345f1f90e26a4e603de8c509fe"
PARENT_ZIP = {"bytes":155477,"sha256":"373cc2166ea51c3ad2fbf0f4f717a091860954783e2dd21c74a962cb768e1d63"}
PLATFORM_PROFILE = "private-ml-cpu600-as16g-art96m-v1"
ACCOUNT = "sunfo"
PROCESS_PROFILE = {"name":"private-cpu-process-600-as16g-v1","wall_seconds":600,
 "cpu_soft_seconds":550,"cpu_hard_seconds":560,"address_space_bytes":16<<30,"file_bytes":4<<20,
 "nofile":64,"core_bytes":0,"nice":15,"affinity_count":1,"scope":"scientific-child-process",
 "cgroup_enforced":False,"aggregate_memory_or_CPU_quota_claimed":False}
PRIVATE_PARTS = {
 "IMAGE_PRIVATE.part00":{"bytes":3145728,"sha256":"8243a92bdcdf525b3073a784a217dac8f1ecb7fc9266bd59082ac5e5a82c21bd"},
 "IMAGE_PRIVATE.part01":{"bytes":1790122,"sha256":"5b52324e5b7cf09e1e57d394cebd5f41e7774840c48fba4478101a525f54b9e8"},
 "IMAGE_PUBLIC.zip":{"bytes":48668,"sha256":"48d7c001e32521164f55c0419cbbd35919b8492d2254f712aa44b44814f91e6a"}}
PRIVATE_NAMES = tuple(sorted((*PRIVATE_PARTS,"CARRIER_SOURCE.zip","ROOT_PLAN.json")))
FLAGS = ("exact_source_assets_and_fixed_eight_reviewed","cloud_capability_gate_and_control_comparison_reviewed",
         "mechanical_two_process_binding_authorized","bounded_complete_retention_reviewed")
RUNTIME_POLICY = {"name":"observed-cloud-cpu-f32-v1","python_major":3,"python_minor_min":10,"python_minor_max":13,
 "torch_major":2,"torch_minor_min":1,"numpy_major_allowed":[1,2],"device":"cpu","dtype":"float32",
 "scan_mode":"sequential","byteorder":"little","threads":1,"interop_threads":1,"deterministic":True,
 "weights_only_load":True,"cpu_zero_tensor_numpy_probe":True,"cross_version_equivalence_claimed":False}
CHILD_LIMITS = {
 "producer":{"work_seconds":120,"close_seconds":30,"absolute_seconds":150,"cpu_soft":90,"cpu_hard":120,
             "address_space_bytes":12<<30,"file_bytes":4<<20},
 "reader":{"work_seconds":120,"close_seconds":30,"absolute_seconds":150,"cpu_soft":90,"cpu_hard":120,
             "address_space_bytes":768<<20,"file_bytes":4<<20}}
OWNER_LIMITS = {"work_seconds":500,"close_seconds":60,"absolute_seconds":560,"cpu_soft":90,"cpu_hard":120,
                "address_space_bytes":768<<20,"file_bytes":4<<20}
ROLE_CAPS = {
 "producer":{"parts":7,"archive":20<<20,"raw":16<<20,"names":128,"one":8<<20},
 "reader":{"parts":4,"archive":12<<20,"raw":8<<20,"names":64,"one":2<<20}}
PART_BYTES=3<<20
JOURNAL_BYTES=512<<10
LOG_BYTES=256<<10
OWNER_METADATA_BYTES=2<<20
SOURCE_CAP=2<<20
ROLE_NAMES=("producer","reader")
ARTIFACTS=tuple([f"{r}.part{i:02d}" for r in ROLE_NAMES for i in range(ROLE_CAPS[r]["parts"])] +
 [f"{r}.{suffix}" for r in ROLE_NAMES for suffix in ("journal.jsonl","manifest.json","stdout.log","stderr.log","lifecycle.json")] +
 ["OWNER_STARTED.json","OWNER_FINAL.json","MECHANICAL_BINDING.json","OWNER_FAILURE.json",
  "ROOT_PLAN.original.json","OWNER_SOURCE_BEFORE_AFTER.json"])
PLATFORM_ARTIFACTS=("hepta-input-attestation.json","hepta-process-resources.json")

