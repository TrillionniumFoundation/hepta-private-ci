"""One real call per case, preserving full live allocations and the u64 ABI."""
import ctypes
import hashlib
import os
from pathlib import Path
import struct
import time

SENTINEL = 0xA5
ALLOCATION_BYTES = 576
PAYLOAD_OFFSET = 16

def load_library(path, expected_sha, expected_size):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError('fixed regular shared object required')
    raw = path.read_bytes()
    if (type(expected_size) is not int or not 0 < expected_size <= 1048576
            or len(raw) != expected_size or hashlib.sha256(raw).hexdigest() != expected_sha):
        raise ValueError('actual linked shared object differs')
    library = ctypes.CDLL(str(path), mode=os.RTLD_LOCAL | os.RTLD_NOW)
    function = library.hepta_em_stats_merge_mstep
    function.argtypes = (ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_uint64)
    function.restype = ctypes.c_uint64
    return library, function

def allocate():
    result = (ctypes.c_ubyte * ALLOCATION_BYTES)()
    for i in range(ALLOCATION_BYTES):
        result[i] = SENTINEL
    return result

def native_call(function, words, *, input_len=288, output_len=80,
                input_pointer='valid', output_pointer='valid'):
    if (type(words) is not list or len(words) != 36
            or any(type(x) is not int or not -(1 << 63) <= x < (1 << 63) for x in words)):
        raise ValueError('exact thirty-six signed machine words required')
    if (type(input_len) is not int or type(output_len) is not int
            or not 0 <= input_len <= 544 or not 0 <= output_len <= 544
            or input_pointer not in ('valid', 'null', 'same_as_output')
            or output_pointer not in ('valid', 'null')):
        raise ValueError('unsupported bounded ABI case')
    if input_pointer == 'same_as_output' and output_pointer != 'valid':
        raise ValueError('overlap case requires a live shared allocation')
    input_storage, output_storage = allocate(), allocate()
    payload = struct.pack('<36q', *words)
    for i, byte in enumerate(payload, PAYLOAD_OFFSET):
        input_storage[i] = byte
    if input_pointer == 'same_as_output':
        for i, byte in enumerate(payload, PAYLOAD_OFFSET):
            output_storage[i] = byte
    input_address = ctypes.addressof(input_storage) + PAYLOAD_OFFSET
    output_address = ctypes.addressof(output_storage) + PAYLOAD_OFFSET
    if input_pointer == 'null':
        input_address = 0
    elif input_pointer == 'same_as_output':
        input_address = output_address
    if output_pointer == 'null':
        output_address = 0
    before_input, before_output = bytes(input_storage), bytes(output_storage)
    started_wall, started_cpu = time.monotonic_ns(), time.process_time_ns()
    returned = int(function(input_address, input_len, output_address, output_len))
    ended_cpu, ended_wall = time.process_time_ns(), time.monotonic_ns()
    after_input, after_output = bytes(input_storage), bytes(output_storage)
    observed_output = after_output[PAYLOAD_OFFSET:PAYLOAD_OFFSET + 80]
    return {'return_u64': returned, 'abi_status': returned >> 32,
            'core_status': returned & ((1 << 32) - 1),
            'returned_output_i64': list(struct.unpack('<10q', observed_output)),
            'output_payload_hex': observed_output.hex(),
            'input_before_hex': before_input.hex(), 'input_after_hex': after_input.hex(),
            'output_before_hex': before_output.hex(), 'output_after_hex': after_output.hex(),
            'input_len': input_len, 'output_len': output_len,
            'input_pointer': input_pointer, 'output_pointer': output_pointer,
            'allocation_bytes_each': ALLOCATION_BYTES, 'payload_offset': PAYLOAD_OFFSET,
            'input_allocation_unchanged': before_input == after_input,
            'output_allocation_unchanged': before_output == after_output,
            'output_outer_canaries_unchanged': (
                before_output[:PAYLOAD_OFFSET] == after_output[:PAYLOAD_OFFSET]
                and before_output[PAYLOAD_OFFSET + 80:] == after_output[PAYLOAD_OFFSET + 80:]),
            'call_wall_ns': ended_wall - started_wall,
            'call_process_cpu_ns': ended_cpu - started_cpu,
            'native_calls': 1,
            'measurement_scope': 'One ctypes entry including its wrapper overhead; no repeated timing loop. '
                                 'Allocated arrays remain live throughout the synchronous call.'}
