"""Versioned pure-storage planner ABI; no model or compiler execution."""
HEADER_BYTES = 256
ROW_BYTES = 64
MAX_COORDINATES = 1024
MAX_INPUT_BYTES = HEADER_BYTES + MAX_COORDINATES * ROW_BYTES
OUTPUT_HEADER_BYTES = 768
SCRATCH_BYTES = 8 * 280
RESULTS_AT = OUTPUT_HEADER_BYTES + SCRATCH_BYTES
RESULT_ROW_BYTES = 96
OUTPUT_BYTES = RESULTS_AT + MAX_COORDINATES * RESULT_ROW_BYTES
MAGIC = int.from_bytes(b'HBXD0002', 'little')
SUCCESS_MAGIC = int.from_bytes(b'BXD_DONE', 'little')
EXPORT = 'hia_f64_dyadic128_f32_box_project_v2'
EXPORT_BOUND = 1048576
F32_MAX_WORD = 0x7f7fffff
F32_COUNT = 2 * F32_MAX_WORD + 1
F32_MAX_AS_F64 = 0x47efffffe0000000
ABS64 = 0x7fffffffffffffff
O_LOWER_RANK = 40
O_UPPER_EXCLUSIVE_RANK = 41
O_QUERY_CEIL_RANK = 42
O_SEARCH_STEPS = 29
MAX_DENOMINATOR_POWER = 1074
VERSION = 2

def input_at(b, index):
    return b.add(b.const(HEADER_BYTES), b.mul(index, b.const(ROW_BYTES)))

def result_at(b, index, word=0):
    return b.add(b.add(b.const(RESULTS_AT), b.mul(index, b.const(RESULT_ROW_BYTES))), b.const(word * 8))
