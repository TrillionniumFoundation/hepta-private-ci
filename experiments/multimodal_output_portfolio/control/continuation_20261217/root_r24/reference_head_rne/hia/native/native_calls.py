"""Actual borrowed-byte qualification; consumes an already officially built shared ELF.

This module performs real synchronous native calls only when ROOT's bounded carrier
loads it. It is not a compiler, a Core verifier, a fallback, or a runtime tool
registration. The fixed compile/selected-owner closure is an outer prerequisite.
"""
from contextlib import ExitStack
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import stat
import struct
import unittest

STATUS = {"NonFinite": 1, "Overflow": 2, "DivisionByZero": 3, "OutOfDomain": 4,
          "Shape": 5, "InvalidRequest": 6, "ParameterRange": 7}
MAX_NATIVE_FILE = 64 * 1024 * 1024

def require(condition, message):
    if not condition:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def exact_pin(row):
    return {name: row[name] for name in ("bytes", "sha256", "git_blob")}

def read_fd_complete(fd, maximum):
    before = os.fstat(fd)
    require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= maximum,
            "ordinary bounded shared library")
    os.lseek(fd, 0, os.SEEK_SET)
    chunks = []
    total = 0
    while total < before.st_size:
        block = os.read(fd, min(65536, before.st_size - total))
        require(bool(block), "short native artifact")
        chunks.append(block)
        total += len(block)
    require(not os.read(fd, 1), "native artifact grew")
    after = os.fstat(fd)
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(tuple(getattr(before, x) for x in fields) ==
            tuple(getattr(after, x) for x in fields), "native artifact changed")
    return b"".join(chunks)

def save_new(directory, name, raw):
    require(type(name) is str and "/" not in name and "\\" not in name and name not in ("", ".", ".."),
            "single output filename")
    require(len(raw) <= 1024 * 1024, "bounded qualification output")
    path = directory / name
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(fd)
    finally:
        os.close(fd)
    require(path.read_bytes() == raw, "complete qualification output readback")
    return {"name": name, **identity(raw)}

def qualify_library(library_path, library_pin, parameters, primitive_tsv,
                    activation_tsv, head_cases, output_directory, check_deadline):
    require(platform.system() == "Linux" and platform.machine().lower() in ("x86_64", "amd64")
            and struct.calcsize("P") == 8 and ctypes.sizeof(ctypes.c_size_t) == 8
            and ctypes.sizeof(ctypes.c_uint64) == 8, "Linux x86_64 LP64 host")
    require(type(parameters) is bytes and len(parameters) == 208896, "fixed parameter extent")
    require(type(primitive_tsv) is str and type(activation_tsv) is str, "decoded frozen TSV")
    require(type(head_cases) is list and len(head_cases) == 4, "four frozen head cases")
    output_directory = Path(output_directory)
    info = output_directory.lstat()
    require(stat.S_ISDIR(info.st_mode) and not output_directory.is_symlink(),
            "existing private output directory")
    check_deadline()
    from hepta import hia_agent_runner as official_runner
    from hepta import hia_program_selfhost as official_selfhost
    from hepta import native_mapping_identity as official_mapping
    support = (
        (official_runner, "c9baec938d93ff7408229f31eb7288cfac1a036f"),
        (official_selfhost, "5e35228d000846d2bfedf1de6ae3f7420c7f3d52"),
        (official_mapping, "539c1c045803e185e925f48d7e9f2b816ea1dccd"),
    )

    def support_identity():
        observed = []
        for module, git_blob in support:
            source_path = Path(module.__file__)
            require(source_path.suffix == ".py", "ordinary source module required")
            source_fd = os.open(source_path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
            try:
                source_pin = identity(read_fd_complete(source_fd, 1024 * 1024))
            finally:
                os.close(source_fd)
            require(source_pin["git_blob"] == git_blob, "fixed actual native support source")
            observed.append({"module": module.__name__, **source_pin})
        return observed

    observed_support = support_identity()
    _sealed_native_functions = official_runner._sealed_native_functions
    BUFFER_PROFILE = official_runner.BUFFER_PROFILE
    with ExitStack() as custody:
        fd = os.open(library_path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
        custody.callback(os.close, fd)
        original = read_fd_complete(fd, MAX_NATIVE_FILE)
        require(identity(original) == exact_pin(library_pin), "actual emitted library identity")
        signatures = {
            "reference_head_rne": {"abi": BUFFER_PROFILE, "params": ["readbuf", "readbuf", "mutbuf"], "returns": ["u32"]},
            "reference_primitive_rne": {"abi": BUFFER_PROFILE, "params": ["readbuf", "mutbuf"], "returns": ["u32"]},
        }
        functions = custody.enter_context(_sealed_native_functions(original, signatures))
        del original
        head = functions["reference_head_rne"]
        primitive = functions["reference_primitive_rne"]
        head.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        primitive.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 2
        head.restype = ctypes.c_uint64
        primitive.restype = ctypes.c_uint64
        rows, response_files = [], []
        counters = {"native_calls": 0, "primitive_rows": 0, "activation_rows": 0,
                    "arithmetic_error_rows": 0, "head_cases": 0,
                    "core_error_cases": 0, "abi_cases": 0}

        def owned(raw):
            require(type(raw) is bytes and 0 < len(raw) <= 208897, "bounded live argument bytes")
            return (ctypes.c_ubyte * len(raw)).from_buffer_copy(raw)

        def invoke(function, arguments):
            check_deadline()
            value = int(function(*arguments))
            counters["native_calls"] += 1
            check_deadline()
            return value >> 32, value & 0xffffffff

        def native_primitive(op, a, b):
            raw = struct.pack("<III", op, a, b)
            request, response = owned(raw), owned(b"\xa5" * 4)
            got = invoke(primitive, [ctypes.addressof(request), len(request),
                                     ctypes.addressof(response), len(response)])
            require(bytes(request) == raw, "native primitive changed readonly input")
            return got, bytes(response)

        def native_head(praw, rraw, output_bytes=12292):
            pbuf, rbuf, out = owned(praw), owned(rraw), owned(b"\xa5" * output_bytes)
            got = invoke(head, [ctypes.addressof(pbuf), len(pbuf), ctypes.addressof(rbuf),
                                len(rbuf), ctypes.addressof(out), len(out)])
            require(bytes(pbuf) == praw and bytes(rbuf) == rraw, "native head changed readonly inputs")
            return got, bytes(out)

        def expected(text):
            if text.startswith("!"):
                require(text[1:] in STATUS, "known frozen error")
                return STATUS[text[1:]], b"\xa5" * 4
            require(len(text) == 8 and all(c in "0123456789abcdef" for c in text), "frozen hex word")
            return 0, struct.pack("<I", int(text, 16))

        def head_request(spec):
            require(len(spec["input_words"]) == 16 and spec["sigma"] in (-1, 0, 1),
                    "fixed head request shape")
            return struct.pack("<4si16I", b"HRF1", spec["sigma"],
                               *(int(word, 16) for word in spec["input_words"]))
        class NativeTests(unittest.TestCase):
            def test_01_primitive_rows(self):
                source_rows = primitive_tsv.splitlines()
                self.assertEqual(len(source_rows), 2580)
                for index, line in enumerate(source_rows):
                    fields = line.split("\t")
                    self.assertEqual(len(fields), 4)
                    operation, ah, bh, text = fields
                    self.assertIn(operation, ("add", "mul", "div"))
                    code, wanted = expected(text)
                    got, response = native_primitive({"add": 0, "mul": 1, "div": 2}[operation],
                                                     int(ah, 16), int(bh, 16))
                    rows.append({"phase": "primitive", "index": index, "abi": got[0],
                                 "core": got[1], "response_hex": response.hex(),
                                 "expected_status": code, "expected_hex": wanted.hex()})
                    self.assertEqual(got, (0, code), f"primitive status row {index}")
                    self.assertEqual(response, wanted, f"complete primitive row {index}")
                    counters["primitive_rows"] += 1
                    counters["arithmetic_error_rows"] += int(code != 0)

            def test_02_activation_rows(self):
                source_rows = activation_tsv.splitlines()
                self.assertEqual(len(source_rows), 583)
                for index, line in enumerate(source_rows):
                    fields = line.split("\t")
                    self.assertEqual(len(fields), 2)
                    ah, text = fields
                    code, wanted = expected(text)
                    got, response = native_primitive(3, int(ah, 16), 0)
                    rows.append({"phase": "activation", "index": index, "abi": got[0],
                                 "core": got[1], "response_hex": response.hex(),
                                 "expected_status": code, "expected_hex": wanted.hex()})
                    self.assertEqual(got, (0, code), f"activation status row {index}")
                    self.assertEqual(response, wanted, f"complete activation row {index}")
                    counters["activation_rows"] += 1
                    counters["arithmetic_error_rows"] += int(code != 0)

            def test_03_complete_heads(self):
                import base64
                for index, spec in enumerate(head_cases):
                    wanted = base64.b64decode(spec["response_base64"].strip(), validate=True)
                    self.assertEqual(len(wanted), 12292)
                    self.assertEqual(identity(wanted), exact_pin(spec["response_pin"]))
                    request = head_request(spec)
                    got, response = native_head(parameters, request)
                    response_files.append(save_new(output_directory, "response-" + str(index) + ".bin", response))
                    rows.append({"phase": "head", "index": index, "name": spec["name"],
                                 "abi": got[0], "core": got[1], "request_pin": identity(request),
                                 "response_pin": identity(response), "expected_pin": exact_pin(spec["response_pin"])})
                    self.assertEqual(got, (0, 0), f"head status {index}")
                    self.assertEqual(response, wanted, f"all response bytes head {index}")
                    counters["head_cases"] += 1

            def test_04_normal_errors(self):
                zero = bytes(208896)
                request = struct.pack("<4si16I", b"HRF1", 0, *([0] * 16))
                variants = []
                def add(name, code, p=zero, r=request, n=12292):
                    variants.append((name, code, p, r, n))
                def replaced(raw, offset, word):
                    return raw[:offset] + struct.pack("<I", word) + raw[offset + 4:]
                add("parameter_shape", 5, p=zero[:-1])
                add("request_shape", 5, r=request[:-1])
                add("response_shape", 5, n=12291)
                add("request_magic", 6, r=b"\0" + request[1:])
                add("sigma_outside_contract", 6, r=replaced(request, 4, 2))
                add("input_nonfinite", 1, r=replaced(request, 8, 0x7f800000))
                add("input_above_cube", 4, r=replaced(request, 8, 0x3f800001))
                add("last_parameter_nonfinite", 1, p=replaced(zero, 208892, 0x7fc00001))
                add("last_parameter_range", 7, p=replaced(zero, 208892, 0x40800001))
                add("last_output_activation_rejected", 4, p=replaced(zero, 208892, 0x40000000))
                for name, code, praw, rraw, count in variants:
                    got, response = native_head(praw, rraw, count)
                    rows.append({"phase": "normal_error", "name": name, "abi": got[0],
                                 "core": got[1], "response_pin": identity(response)})
                    self.assertEqual(got, (0, code), name)
                    self.assertEqual(response, b"\xa5" * count, name + " entire response unchanged")
                    counters["core_error_cases"] += 1
                for name, input_size, output_size, opcode, code in (
                    ("primitive_request_shape", 11, 4, 0, 5),
                    ("primitive_response_shape", 12, 3, 0, 5),
                    ("primitive_bad_opcode", 12, 4, 4, 6)):
                    raw = struct.pack("<I", opcode) + bytes(input_size - 4)
                    inp, out = owned(raw), owned(b"\xa5" * output_size)
                    got = invoke(primitive, [ctypes.addressof(inp), len(inp), ctypes.addressof(out), len(out)])
                    rows.append({"phase": "normal_error", "name": name, "abi": got[0], "core": got[1]})
                    self.assertEqual(got, (0, code), name)
                    self.assertEqual(bytes(inp), raw)
                    self.assertEqual(bytes(out), b"\xa5" * output_size)
                    counters["core_error_cases"] += 1
            def test_05_foreign_abi(self):
                request_raw = struct.pack("<4si16I", b"HRF1", 0, *([0] * 16))
                rbuf, out = owned(request_raw), owned(b"\xa5" * 12292)
                oversized = owned(bytes(208897))
                got = invoke(head, [ctypes.addressof(oversized), len(oversized),
                                    ctypes.addressof(rbuf), len(rbuf), ctypes.addressof(out), len(out)])
                rows.append({"phase": "abi", "name": "extent", "abi": got[0], "core": got[1]})
                self.assertEqual(got, (1, 0))
                self.assertEqual(bytes(out), b"\xa5" * 12292)
                self.assertEqual(bytes(oversized), bytes(208897))
                counters["abi_cases"] += 1

                got = invoke(head, [None, 1, ctypes.addressof(rbuf), len(rbuf),
                                    ctypes.addressof(out), len(out)])
                rows.append({"phase": "abi", "name": "nonnull_extent_null_pointer", "abi": got[0], "core": got[1]})
                self.assertEqual(got, (2, 0))
                self.assertEqual(bytes(out), b"\xa5" * 12292)
                counters["abi_cases"] += 1

                shared = owned(bytes(208896))
                got = invoke(head, [ctypes.addressof(shared), len(shared),
                                    ctypes.addressof(rbuf), len(rbuf), ctypes.addressof(shared), 12292])
                rows.append({"phase": "abi", "name": "mutable_alias_refused", "abi": got[0], "core": got[1]})
                self.assertEqual(got, (4, 0))
                self.assertEqual(bytes(shared), bytes(208896))
                counters["abi_cases"] += 1

                got = invoke(head, [ctypes.addressof(shared), len(shared),
                                    ctypes.addressof(shared), 72, ctypes.addressof(out), len(out)])
                rows.append({"phase": "abi", "name": "readonly_alias_reaches_core_magic_check",
                             "abi": got[0], "core": got[1]})
                self.assertEqual(got, (0, 6))
                self.assertEqual(bytes(shared), bytes(208896))
                self.assertEqual(bytes(out), b"\xa5" * 12292)
                self.assertEqual(bytes(rbuf), request_raw)
                counters["abi_cases"] += 1

        names = ("test_01_primitive_rows", "test_02_activation_rows", "test_03_complete_heads",
                 "test_04_normal_errors", "test_05_foreign_abi")
        suite = unittest.TestSuite(NativeTests(name) for name in names)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        check_deadline()
        final_pin = identity(read_fd_complete(fd, MAX_NATIVE_FILE))
        require(final_pin == exact_pin(library_pin), "loaded descriptor bytes changed")
        require(support_identity() == observed_support, "native support source changed")
        report = {"schema": "hepta.hia.reference-head.native-calls.v1",
                  "successful": result.wasSuccessful(), "methods": list(names),
                  "tests_run": result.testsRun, "errors": len(result.errors),
                  "failures": len(result.failures), "skipped": len(result.skipped),
                  "library_pin": final_pin, "loaded_via_official_sealed_snapshot": True,
                  "official_support_sources": observed_support,
                  "parameter_pin": identity(parameters), "counters": counters,
                  "response_files": response_files, "rows": rows,
                  "restype": "ctypes.c_uint64", "both_status_words_checked": True,
                  "allocation_failure_native_tested": False,
                  "address_overflow_native_tested": False,
                  "post_format_retest": False}
        encoded = (json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        report_file = save_new(output_directory, "NATIVE_CALLS.json", encoded)
        require(result.testsRun == 5 and result.wasSuccessful() and not result.skipped
                and not result.errors and not result.failures, "five actual native methods")
        require(counters == {"native_calls": 3184, "primitive_rows": 2580,
                             "activation_rows": 583, "arithmetic_error_rows": 711,
                             "head_cases": 4, "core_error_cases": 13, "abi_cases": 4},
                "complete fixed actual call inventory")
        check_deadline()
        return {"report_file": report_file, "response_files": response_files,
                "library_pin": final_pin, "tests_run": 5, "counters": counters,
                "successful": True, "native_executed": True}
