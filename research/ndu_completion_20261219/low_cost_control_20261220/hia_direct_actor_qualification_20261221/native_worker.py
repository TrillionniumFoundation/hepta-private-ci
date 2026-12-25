"""Isolated calls into exactly hashed synthetic qualification bytes."""
import argparse
import ctypes as C
import hashlib
import json
import resource
import struct
from pathlib import Path
from kernel_spec import WIDTH, LOW, HIGH, WEIGHTS, EXPORT, PROBE, EXTENT, OUTPUT_BYTES, reference

I64_MIN, I64_MAX = -(1 << 63), (1 << 63) - 1
PROBES = ((0, 0, 0), (-1, 1, 0), (-3, -7, 5), (I64_MAX, 1, 0),
          (I64_MIN, 1, 0), (I64_MIN, 0, I64_MIN), (I64_MAX, 0, I64_MAX),
          (-(1 << 31), 1 << 31, 0), (I64_MAX, 2, 0), (I64_MIN, -1, 0),
          (I64_MAX, 1, 1), (I64_MIN, 1, -1))


def vectors():
    yield "zero", [0] * WIDTH
    yield "ones", [1] * WIDTH
    yield "minus_ones", [-1] * WIDTH
    yield "all_low", [LOW] * WIDTH
    yield "all_high", [HIGH] * WIDTH
    yield "alternating", [LOW if i % 2 else HIGH for i in range(WIDTH)]
    yield "ramp", [i - 48 for i in range(WIDTH)]
    yield "zigzag", [(i * 997) % 65536 + LOW for i in range(WIDTH)]
    for i in range(WIDTH):
        for value in (1, -1, LOW, HIGH):
            row = [0] * WIDTH
            row[i] = value
            yield f"basis_{i}_{value}", row
    for j, row in enumerate(WEIGHTS):
        for sign in (-1, 1):
            yield f"row_extreme_{j}_{sign}", [HIGH if w * sign >= 0 else LOW for w in row]


def matrix_cases(function, output):
    count = 0
    with output.open("x", encoding="utf-8") as stream:
        def emit(record):
            nonlocal count
            count += 1
            stream.write(json.dumps({"index": count, **record}, sort_keys=True) + "\n")
            stream.flush()

        def call(label, vector, expected_status=0, input_length=EXTENT, output_length=OUTPUT_BYTES,
                 null_input=False, null_output=False, overlap=None, adjacent=False):
            payload = struct.pack("<96q", *vector)
            source = C.create_string_buffer(b"S" * 16 + payload + b"\0" * max(0, input_length - EXTENT) + b"s" * 16)
            destination = C.create_string_buffer(b"D" * 16 + b"\xa5" * max(OUTPUT_BYTES, output_length) + b"d" * 16)
            if adjacent:
                source = C.create_string_buffer(b"S" * 16 + payload + b"\xa5" * OUTPUT_BYTES + b"s" * 16)
            source_before, destination_before = source.raw, destination.raw
            source_pointer = None if null_input else C.addressof(source) + 16
            destination_pointer = None if null_output else C.addressof(destination) + 16
            if overlap is not None:
                destination_pointer = C.addressof(source) + 16 + overlap
            if adjacent:
                destination_pointer = C.addressof(source) + 16 + EXTENT
            returned = function(source_pointer, input_length, destination_pointer, output_length)
            record = {"case": label, "input": vector, "input_length": input_length,
                      "output_length": output_length, "returned_u64": returned, "expected_status": expected_status,
                      "abi_status": returned >> 32, "core_status": returned & 0xffffffff,
                      "source_before_hex": source_before.hex(), "source_after_hex": source.raw.hex(),
                      "destination_before_hex": destination_before.hex(),
                      "destination_after_hex": destination.raw.hex(), "overlap": overlap, "adjacent": adjacent,
                      "null_input": null_input, "null_output": null_output}
            emit(record)
            assert returned == expected_status, record
            if expected_status:
                assert source.raw == source_before and destination.raw == destination_before
            else:
                expected = struct.pack("<3q", *reference(vector))
                if adjacent:
                    assert source.raw == source_before[:16 + EXTENT] + expected + source_before[16 + EXTENT + OUTPUT_BYTES:]
                    assert destination.raw == destination_before
                else:
                    assert source.raw == source_before
                    assert destination.raw == destination_before[:16] + expected + destination_before[16 + OUTPUT_BYTES:]
                actual = C.string_at(destination_pointer, OUTPUT_BYTES)
                assert list(struct.unpack("<3q", actual)) == reference(vector)

        for label, vector in vectors():
            call(label, vector)
        call("adjacent_owned_ranges", [1] * WIDTH, adjacent=True)
        zero = [0] * WIDTH
        for n in (0, 760, 767):
            call(f"input_length_{n}", zero, 10, input_length=n)
        for n in (0, 8, 16, 23, 25):
            call(f"output_length_{n}", zero, 11, output_length=n)
        call("input_extent_rejection", zero, 1 << 32, input_length=EXTENT + 1)
        call("output_extent_rejection", zero, 1 << 32, output_length=EXTENT + 1)
        call("null_input", zero, 2 << 32, null_input=True)
        call("null_output", zero, 2 << 32, null_output=True)
        for at in (0, 8):
            call(f"owned_overlap_{at}", zero, 4 << 32, overlap=at)
        for at in (0, 47, 95):
            for value in (LOW - 1, HIGH + 1, I64_MIN, I64_MAX):
                row = zero.copy(); row[at] = value
                call(f"domain_{at}_{value}", row, 12)
    assert count == 425
    return count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--cases", type=Path)
    parser.add_argument("--probe", type=int)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
    assert hashlib.sha256(args.library.read_bytes()).hexdigest() == args.sha256
    library = C.CDLL(str(args.library.resolve()))
    if args.probe is not None:
        row = PROBES[args.probe]
        function = getattr(library, PROBE)
        function.argtypes, function.restype = [C.c_int64] * 3, C.c_int64
        print(json.dumps({"probe": args.probe, "input": row}), flush=True)
        actual = function(*row)
        assert actual == row[0] * row[1] + row[2]
        print(json.dumps({"probe": args.probe, "actual": actual}), flush=True)
    else:
        function = getattr(library, EXPORT)
        function.argtypes = [C.c_void_p, C.c_uint64, C.c_void_p, C.c_uint64]
        function.restype = C.c_uint64
        assert args.cases is not None
        count = matrix_cases(function, args.cases)
        print(json.dumps({"passed": True, "byte_calls": count}), flush=True)


if __name__ == "__main__":
    main()
