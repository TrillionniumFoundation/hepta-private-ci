"""Owned-buffer adapter for the fixed HIA packed-u64 foreign ABI."""
import ctypes as C
import hashlib
import json
from pathlib import Path
import platform
import sys
from time import perf_counter_ns

from kernel_codegen import EXPORT, INPUT_BYTES, OUTPUT_BYTES, program
from native_identity import (HEPTA_COMMIT, LINKER_SHA, bound_json, identity, own_freeze,
                             profile_input, require, verify_files)


def owned_call(function, payload, *, input_length=768, output_length=24, variant="normal"):
    """Only fresh live allocations; no caller-supplied native address is accepted."""
    require(type(payload) is bytes and len(payload) == INPUT_BYTES, "Exactly 768 owned input bytes required")
    require(type(input_length) is int and 0 <= input_length <= INPUT_BYTES + 1
            and type(output_length) is int and 0 <= output_length <= INPUT_BYTES + 1, "Bounded qualification extent")
    require(variant in ("normal", "adjacent", "null_input", "null_output", "overlap0", "overlap8"), "Unknown owned-buffer fixture")
    require(variant == "normal" or (input_length == INPUT_BYTES and output_length == OUTPUT_BYTES),
            "Special owned-buffer fixtures have fixed extents")
    source = C.create_string_buffer(b"S" * 16 + payload + b"\0" * max(0, input_length - INPUT_BYTES) + b"s" * 16)
    destination = C.create_string_buffer(b"D" * 16 + b"\xa5" * max(OUTPUT_BYTES, output_length) + b"d" * 16)
    if variant == "adjacent":
        source = C.create_string_buffer(b"S" * 16 + payload + b"\xa5" * OUTPUT_BYTES + b"s" * 16)
    before_source, before_destination = source.raw, destination.raw
    source_pointer = None if variant == "null_input" else C.addressof(source) + 16
    destination_pointer = None if variant == "null_output" else C.addressof(destination) + 16
    if variant.startswith("overlap"):
        destination_pointer = C.addressof(source) + 16 + int(variant[len("overlap"):])
    if variant == "adjacent":
        destination_pointer = C.addressof(source) + 16 + INPUT_BYTES
    started = perf_counter_ns()
    returned = int(function(source_pointer, input_length, destination_pointer, output_length))
    native_ns = perf_counter_ns() - started
    after_source, after_destination = source.raw, destination.raw
    if variant == "adjacent":
        offset, output = 16 + INPUT_BYTES, after_source[16 + INPUT_BYTES:16 + INPUT_BYTES + OUTPUT_BYTES]
        outside = (after_source[:offset] == before_source[:offset]
                   and after_source[offset + OUTPUT_BYTES:] == before_source[offset + OUTPUT_BYTES:]
                   and after_destination == before_destination)
    else:
        output = after_destination[16:16 + OUTPUT_BYTES]
        outside = (after_source == before_source and after_destination[:16] == before_destination[:16]
                   and after_destination[16 + OUTPUT_BYTES:] == before_destination[16 + OUTPUT_BYTES:])
    record = dict(returned_u64=returned, abi_status=returned >> 32, core_status=returned & 0xffffffff,
                  input_length=input_length, output_length=output_length, variant=variant,
                  native_call_ns=native_ns, clock_scope="ctypes_call_and_return_conversion",
                  source_before_hex=before_source.hex(), source_after_hex=after_source.hex(),
                  destination_before_hex=before_destination.hex(), destination_after_hex=after_destination.hex(),
                  output_hex=output.hex(), outside_output_unchanged=outside,
                  failure_bytes_unchanged=after_source == before_source and after_destination == before_destination)
    return record, output


class NativeDot:
    """Qualification adapter. Path use additionally requires a real-kernel report."""

    def __init__(self, build_directory, build_manifest_sha256, *, mode,
                 integer_report=None, integer_manifest_sha256=None):
        started = perf_counter_ns()
        self.root = Path(build_directory).resolve()
        require(mode in ("integer_qualification", "path_qualification"), "No deployment claim before full path qualification")
        require(sys.version_info[:3] == (3, 12, 16) and sys.platform == "linux"
                and platform.machine().lower() in ("x86_64", "amd64")
                and sys.byteorder == "little" and C.sizeof(C.c_void_p) == C.sizeof(C.c_long) == 8,
                "Fixed Linux x86_64 LP64 ABI required")
        self.files = bound_json(self.root / "MANIFEST.json", build_manifest_sha256)
        verify_files(self.root, self.files)
        result = json.loads((self.root / "RESULT.json").read_bytes())
        require(result["schema"] == "hepta.quantized-native.build.v1" and result["passed"] is True
                and result["exit_code"] == 0 and result["generated_code_executed"] is False, "Native build did not close successfully")
        require(result["hepta_before"] == result["hepta_after"] and result["hepta_before"]["head"] == HEPTA_COMMIT
                and result["linker_before"] == result["linker_after"]
                and result["linker_before"]["sha256"] == LINKER_SHA, "Compiler or linker custody drift")
        own_freeze(self.root / "native_SOURCE_FREEZE.json", result["inputs_before"]["native_SOURCE_FREEZE.json"]["sha256"])
        require(result["source_before"] == result["source_after"]
                and result["inputs_before"] == result["inputs_after"], "Build source or input drift")
        for name, expected in result["inputs_before"].items():
            require(identity(self.root / name) == expected, "Copied build input differs")
        outer = bound_json(self.root / "abi_outer_RESULT.json", result["abi_gate"]["outer_sha256"])
        require(outer["schema"] == "hepta.ndu.qualification-outer.v2" and outer["output_complete"] is True
                and outer["passed"] is True and outer["exit_code"] == outer["driver_exit_code"] == 0
                and outer["timed_out"] is False and outer["descendant_cleanup"]["complete"] is True
                and outer["descendant_cleanup"]["final_waitid"] == "ECHILD"
                and outer["descendant_cleanup"]["observed"] == [], "Failed overall ABI cannot admit this artifact")
        self.profile = profile_input(self.root / "profile.json", self.root / "profiles_MANIFEST.json",
            result["inputs_before"]["profiles_MANIFEST.json"]["sha256"], self.root / "quantized_SOURCE_FREEZE.json", "identity")
        profile_sha = identity(self.root / "profile.json")["sha256"]
        require(profile_sha == result["profile_sha256"], "Profile/build mismatch")
        require(json.loads((self.root / "actor.core.json").read_bytes()) == program(self.profile, profile_sha), "Core does not encode this complete profile")
        library_id, core_id = identity(self.root / "actor.so"), identity(self.root / "actor.core.json")
        require(library_id == result["artifacts"]["shared"] and core_id == result["artifacts"]["core"], "Artifact/build mismatch")
        self.integer_report_root, self.integer_files = None, None
        if mode == "path_qualification":
            require(integer_report is not None and integer_manifest_sha256 is not None, "Integer qualification is required before model paths")
            report_root = Path(integer_report).resolve().parent
            report_files = bound_json(report_root / "MANIFEST.json", integer_manifest_sha256)
            verify_files(report_root, report_files)
            report = json.loads(Path(integer_report).read_bytes())
            require(identity(integer_report) == report_files[Path(integer_report).name]
                    and report["schema"] == "hepta.quantized-native.integer-qualification.v1"
                    and report["passed"] is True and report["exit_code"] == 0
                    and report["build_manifest_sha256"] == build_manifest_sha256
                    and report["profile_sha256"] == profile_sha
                    and report["calls_completed"] == report["calls_verified"] == 228
                    and report["normal_calls"] == 198 and report["refused_calls"] == 30
                    and report["end_identity_unchanged"] is True,
                    "Real profile/kernel qualification is not passed")
            self.integer_report_root, self.integer_files = report_root, report_files
        self.library = C.CDLL(str(self.root / "actor.so"))
        self.function = getattr(self.library, EXPORT)
        self.function.argtypes = [C.c_void_p, C.c_uint64, C.c_void_p, C.c_uint64]
        self.function.restype = C.c_uint64
        self.mode, self.last_call, self.build_manifest_sha256 = mode, None, build_manifest_sha256
        self.native_freeze_sha256 = result["inputs_before"]["native_SOURCE_FREEZE.json"]["sha256"]
        self.prepared_sha256 = result["inputs_before"]["profiles_MANIFEST.json"]["sha256"]
        self.backend_identity = dict(profile_sha256=profile_sha, native_artifact_sha256=library_id["sha256"],
            kernel_source_sha256=core_id["sha256"], abi_qualification_sha256=result["abi_gate"]["outer_sha256"],
            integer_qualification_manifest_sha256=integer_manifest_sha256, native_mode=mode)
        self.check_unchanged()
        self.setup_wall_ns = perf_counter_ns() - started

    def check_unchanged(self):
        require(identity(self.root / "MANIFEST.json")["sha256"] == self.build_manifest_sha256, "Build manifest changed")
        verify_files(self.root, self.files)
        own_freeze(self.root / "native_SOURCE_FREEZE.json", self.native_freeze_sha256)
        profile_input(self.root / "profile.json", self.root / "profiles_MANIFEST.json", self.prepared_sha256,
                      self.root / "quantized_SOURCE_FREEZE.json", "identity")
        if self.integer_report_root is not None:
            require(identity(self.integer_report_root / "MANIFEST.json")["sha256"]
                    == self.backend_identity["integer_qualification_manifest_sha256"], "Integer report manifest changed")
            verify_files(self.integer_report_root, self.integer_files)

    def __call__(self, payload):
        self.last_call = dict(phase="native_call_started", input_sha256=hashlib.sha256(payload).hexdigest())
        self.last_call, output = owned_call(self.function, payload)
        if self.last_call["returned_u64"]:
            require(self.last_call["failure_bytes_unchanged"], "Native rejection changed owned bytes")
            raise RuntimeError("Native refusal: ABI=" + str(self.last_call["abi_status"])
                               + " Core=" + str(self.last_call["core_status"]))
        require(self.last_call["outside_output_unchanged"], "Native success changed bytes outside the 24-byte output")
        return 0, output
