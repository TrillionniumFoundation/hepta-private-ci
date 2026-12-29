"""Fixed new scientific scope; no executable code is run at import."""
PROFILE = 'ndu.direct-text.fixed-static15-pipeline.v2'
OPERATION_KEY = 'ndu-direct-text-static15-first-29c21622-20261227-v2'
SOURCE_ROOT = '/home/qian-qi/work/ndu-direct-text-static15-29c21622-20261227-v2/source'
OUTPUT_ROOT = '/home/qian-qi/work/ndu-direct-text-static15-29c21622-20261227-v2/first_pipeline_v2'
EXPECTED_PHASE_CALLS = {
    'admission': 2,
    'public_restore': 65,
    'owner_restore_and_replace': 23,
    'fees': 3,
    'fixed_endpoint': 78,
    'exposed_exports': 6,
    'saved_reference_comparison': 21,
    'original_smooth_forward': 3,
}
SUCCESS_NAMED_CALLS = 201
SUCCESS_EXTRA_SNAPSHOTS = 56
SUCCESS_LOGICAL_CAPTURES = 458
FAILED_NAMED_REQUEST_UPPER = 202
LIMITS = {
    'work_wall_seconds': 240,
    'child_CPU_soft_hard_seconds': [200, 220],
    'child_wait_seconds': 300,
    'normal_wall_seconds': 360,
    'outer_CPU_soft_hard_seconds': [30, 35],
    'outer_bootstrap_CPU_soft_hard_seconds': [30, 250],
    'address_space_bytes_each_process': 2 << 30,
    'raw_unique_retention_bytes': 1 << 30,
    'compressed_retention_bytes': 512 << 20,
    'archive_bytes': 768 << 20,
    'output_log_bytes_each': 8 << 20,
    'free_disk_bytes': 3 << 30,
    'named_capture_limit': 4096,
    'threads': 1,
    'CPU_quota_percent': 100,
}
