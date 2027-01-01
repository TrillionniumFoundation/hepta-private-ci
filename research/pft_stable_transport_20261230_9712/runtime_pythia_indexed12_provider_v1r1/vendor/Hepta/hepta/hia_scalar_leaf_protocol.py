"""Closed wire constants for the HIA-owned pure-u8 leaf producer.

This is a serialization contract, not an instruction encoder or plan optimizer.
All integers are unsigned little-endian u64 words. Native admission checks the
whole frame before emitting any output.
"""
MAGIC = int.from_bytes(b"HIALFV01", "little")
FRAME_VERSION = 1
HEADER_BYTES = 64
RECORD_BYTES = 64
MAX_OPS = 64
MAX_NAME = 192
MAX_FRAME = HEADER_BYTES + RECORD_BYTES * MAX_OPS + MAX_NAME
OUTPUT_BYTES = 4096
WORKSPACE_BYTES = 4096
BAD = 0xffffffff
ABI = 0xfffffffd
PLAN_SCHEMA = "hepta.hia.scalar-leaf-plan.v1"
PROFILE = "hepta.hia.pure-u8-sysv-leaf.x86_64.v1"
PRODUCER_PROFILE = "hepta.hia.native-pure-u8-leaf-producer.x86_64.v1"
MANIFEST_SCHEMA = "hepta.hia.native-scalar-leaf-producer.v1"
TARGET = "x86_64-unknown-linux-gnu"
VALUE_REGISTERS = {"rdx": 2, "r8": 8, "r9": 9}
OPCODES = {"const": 1, "int.add.wrap": 2, "int.sub.wrap": 3,
           "int.mul.wrap": 4, "bit.and": 5, "bit.or": 6,
           "bit.xor": 7, "bit.not": 8}
# Header: magic, version, op_count, return_value_id, name_length,
# input_register, reserved_zero, reserved_zero.
# Each record implicitly defines value (record_index + 1):
# opcode, destination_register, lhs_id, rhs_id, u8_literal,
# reserved_zero, reserved_zero, reserved_zero.
# Value zero is the sole parameter. Name bytes immediately follow all records.
# v1 reserves all form words; any nonzero form or future version is refused.
