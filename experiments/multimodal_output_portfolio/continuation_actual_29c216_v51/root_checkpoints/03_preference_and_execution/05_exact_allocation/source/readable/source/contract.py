"""One fixed synthetic rational qualification; no model or target inputs."""
PROFILE = 'ndu.joint-allocation.exact-four-dimensional.v1'
KEY = 'ndu-joint-allocation-exact-29c21622-v1'
ROOT = '/home/qian-qi/HeptaRuntimeTasks/' + KEY
CASE_COUNT, FACES_PER_CASE, TOTAL_FACES = 6, 162, 972
NEGATIVE_COUNT, COMPLETE_RECORDS = 2, 34
WORK, CLOSE, TOTAL, NORMAL = 45, 15, 60, 90
CPU_SOFT, CPU_HARD, ADDRESS_SPACE = 45, 55, 256 << 20
SOURCE_BYTES, SOURCE_FILE_BYTES, SOURCE_FILES = 2 << 20, 1 << 20, 64
RECORD_BYTES, OUTPUT_BYTES, OUTPUT_FILES = 4 << 20, 32 << 20, 64
ARCHIVE_BYTES, FREE_BYTES = 34 << 20, 96 << 20
SOLVER_OPS, OTHER_OPS, TOTAL_OPS = 100000, 10000, 800000


def resources():
    return {'work_seconds':WORK, 'closing_seconds':CLOSE, 'absolute_seconds':TOTAL,
            'normal_seconds':NORMAL, 'cpu_soft_seconds':CPU_SOFT, 'cpu_hard_seconds':CPU_HARD,
            'address_space_bytes':ADDRESS_SPACE, 'source_bytes':SOURCE_BYTES,
            'source_file_bytes':SOURCE_FILE_BYTES, 'source_files':SOURCE_FILES,
            'record_bytes':RECORD_BYTES, 'output_bytes':OUTPUT_BYTES, 'output_files':OUTPUT_FILES,
            'archive_bytes':ARCHIVE_BYTES, 'free_bytes':FREE_BYTES,
            'rational_input_bits':256, 'rational_result_bits':4096,
            'counted_arithmetic_operations':TOTAL_OPS, 'max_linear_system_dimension':5,
            'model_target_native_codec_interval_calls':0}
