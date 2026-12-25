"""Load only a closed new build; call only with live, bounded owned allocations."""
import ctypes as C
import json
import os
from pathlib import Path
import sys
import time

from vector_identity import (HERE, HEPTA_COMMIT, HEPTA_TREE, RUNTIME, bound_json,
    closed_bundle, forwarded, identity, require)


class NativeVector:
    def __init__(self, args, target, source_identity):
        started = time.perf_counter_ns()
        root, run = args.build.resolve(), args.run_root.resolve()
        stage = run / "stages" / ("build_" + target["id"])
        completion_path = run / "completions" / ("build_" + target["id"] + ".json")
        require(root == stage / "inner" and args.build_completion.resolve() == completion_path,
                "Build or completion is outside this run's declared stage")
        caller = bound_json(completion_path, args.build_completion_sha256)
        command = [sys.executable, "-B", str(HERE / "stage_vector.py"), *forwarded(args),
            "--role", "build", "--target", target["id"], "--output", str(stage), "--run-root", str(run)]
        require(caller["schema"] == "hepta.raw-f64-actor-native.stage-caller.v1"
                and caller["role"] == "build" and caller["target_id"] == target["id"]
                and caller["source_freeze_sha256"] == args.freeze_sha256
                and caller["passed"] is True and caller["actual_exit_code"] == 0 and caller["timed_out"] is False
                and caller["command"] == command and caller["stage_directory"] == str(stage)
                and caller["child_directory"] == str(root), "Build wrapper has no actual successful caller wait")
        self.log_paths = {name: run / "logs" / ("build_" + target["id"] + "." + name + ".log")
                          for name in ("stdout", "stderr")}
        require(all(identity(path) == caller[name] for name, path in self.log_paths.items()), "Build wrapper log identity")
        stage_files = closed_bundle(stage, caller["stage_manifest"]["sha256"])
        require(identity(stage / "MANIFEST.json") == caller["stage_manifest"]
                and identity(stage / "RESULT.json") == caller["stage_result"], "Stage receipt binding")
        outer = json.loads((stage / "RESULT.json").read_bytes())
        cleanup = outer["descendant_cleanup"]
        require(outer["schema"] == "hepta.raw-f64-actor-native.owned-stage.v1"
                and outer["role"] == "build" and outer["target_id"] == target["id"]
                and outer["source_freeze_sha256"] == args.freeze_sha256 and outer["command"] == command[2:]
                and outer["passed"] is True and outer["output_complete"] is True
                and outer["exit_code"] == outer["child_exit_code"] == 0 and outer["timed_out"] is False
                and cleanup["complete"] is True and cleanup["final_waitid"] == "ECHILD" and cleanup["observed"] == []
                and outer["identity_before"] == outer["identity_after"] == source_identity,
                "Build owner did not finish with this source closure")
        files = closed_bundle(root, caller["child_manifest"]["sha256"])
        require(identity(root / "MANIFEST.json") == caller["child_manifest"] == outer["child_manifest"]
                and identity(root / "RESULT.json") == caller["child_result"] == outer["child_result"],
                "Build child receipt binding")
        built = json.loads((root / "RESULT.json").read_bytes())
        child_command = [sys.executable, "-B", str(HERE / "build_vector.py"), *forwarded(args),
            "--target", target["id"], "--output", str(root), "--run-root", str(run)]
        require(outer["child_command"] == child_command and built["command"] == child_command[2:]
                and built["schema"] == "hepta.raw-f64-actor-native.build.v1" and built["passed"] is True
                and built["exit_code"] == 0 and built["target"] == target and built["build_api_calls"] == 2
                and built["generated_code_executed"] is False and built["fixture_generation_executed"] is False
                and built["source_freeze_sha256"] == args.freeze_sha256
                and built["identity_before"] == built["identity_after"] == source_identity,
                "Build target, command, source or completion mismatch")
        compiler = built["compiler_before"]
        require(compiler == built["compiler_after"] and compiler["head"] == HEPTA_COMMIT
                and compiler["tree"] == HEPTA_TREE and not compiler["git_status"]
                and built["runtime"]["declared"] == RUNTIME
                and built["linker_before"] == built["linker_after"] ==
                {key: RUNTIME["linker"][key] for key in ("bytes", "sha256")}, "Build compiler/runtime identity")
        require(identity(root / "SOURCE_FREEZE.json")["sha256"] == args.freeze_sha256, "Build freeze copy")
        for key, filename in (("core", "vector.core.json"), ("object", "vector.o"), ("shared", "vector.so")):
            require(identity(root / filename) == built["artifacts"][key], "Build artifact differs")
        for kind in ("object", "shared"):
            receipt = json.loads((root / (kind + ".receipt.json")).read_bytes())
            require(receipt["ok"] is True and receipt["claims"]["direct_machine_code"] is True
                    and receipt["claims"]["self_hosted"] is False and set(receipt["exports"]) == {target["export"]}
                    and receipt["object_sha256"] == built["artifacts"]["object"]["sha256"]
                    and receipt["artifact_sha256"] == built["artifacts"][kind]["sha256"], "Native artifact receipt")
        if target["kind"] == "actor":
            require(identity(root / "profile.json") == target["profile_identity"], "Embedded full profile differs")
        self.library = C.CDLL(str(root / "vector.so"), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        self.function = getattr(self.library, target["export"])
        self.function.argtypes = [C.c_void_p, C.c_uint64, C.c_void_p, C.c_uint64]
        self.function.restype = C.c_uint64
        self.root, self.stage, self.completion_path, self.caller = root, stage, completion_path, caller
        self.files, self.stage_files, self.completion_sha256 = files, stage_files, args.build_completion_sha256
        self.binding = dict(build_manifest=caller["child_manifest"], stage_manifest=caller["stage_manifest"],
            actual_caller_receipt=identity(completion_path), artifacts=built["artifacts"],
            validated_load_wall_ns=time.perf_counter_ns() - started)

    def verify_unchanged(self):
        require(closed_bundle(self.stage, self.caller["stage_manifest"]["sha256"]) == self.stage_files
                and closed_bundle(self.root, self.caller["child_manifest"]["sha256"]) == self.files
                and identity(self.completion_path)["sha256"] == self.completion_sha256
                and all(identity(path) == self.caller[name] for name, path in self.log_paths.items()),
                "Closed build or its actual caller receipt changed during worker")


class OwnedVectors:
    def __init__(self, case, output_bytes):
        require(output_bytes in (24, 768), "Declared output extent")
        self.source_len, self.output_len = case.get("source_len", 768), case.get("output_len", output_bytes)
        source_null, output_null = case.get("source_null", False), case.get("output_null", False)
        require(all(type(v) is int and 0 <= v <= 769 for v in (self.source_len, self.output_len))
                and type(source_null) is bool and type(output_null) is bool, "Owned lengths/null flags")
        layout = case.get("layout", "separate")
        positions = {"separate": (0, 32, 1, 32, 2), "unaligned": (0, 33, 1, 35, 2),
            "adjacent_forward": (0, 32, 0, 800, 1), "adjacent_reverse": (0, 32 + output_bytes, 0, 32, 1),
            "same": (0, 32, 0, 32, 1), "overlap_forward": (0, 32, 0, 33, 1),
            "overlap_reverse": (0, 33, 0, 32, 1)}
        require(layout in positions, "Unknown owned layout")
        si, so, oi, oo, count = positions[layout]
        require(so + max(self.source_len, 768) <= 2048 and oo + max(self.output_len, output_bytes) <= 2048,
                "Claimed and observed ranges must remain inside live allocations")
        require(len(case["bits"]) == 96 and all(type(v) is int and 0 <= v < 1 << 64 for v in case["bits"]),
                "Only complete raw u64 input vectors")
        self.buffers = [(C.c_ubyte * 2048)() for _ in range(count)]
        for buffer in self.buffers:
            C.memset(C.addressof(buffer), 165, 2048)
        data = b"".join(v.to_bytes(8, "little") for v in case["bits"])
        C.memmove(C.byref(self.buffers[si], so), data, len(data))
        self.before = [bytes(buffer) for buffer in self.buffers]
        self.source_pointer = None if source_null else C.addressof(self.buffers[si]) + so
        self.output_pointer = None if output_null else C.addressof(self.buffers[oi]) + oo
        self.output_index, self.output_offset, self.output_bytes = oi, oo, output_bytes
        self.description = dict(layout=layout, allocation_bytes=2048, allocation_count=count,
            source_allocation=si, source_offset=so, output_allocation=oi, output_offset=oo,
            source_len=self.source_len, output_len=self.output_len, nominal_output_bytes=output_bytes,
            source_null=source_null, output_null=output_null, before_hex=[v.hex() for v in self.before])

    def call(self, function):
        start = time.perf_counter_ns()
        returned = int(function(self.source_pointer, self.source_len, self.output_pointer, self.output_len))
        elapsed = time.perf_counter_ns() - start
        after = [bytes(buffer) for buffer in self.buffers]
        return dict(returned_u64=returned, abi_status=returned >> 32, core_status=returned & 0xFFFFFFFF,
            ffi_wall_ns=elapsed, after_hex=[v.hex() for v in after],
            output_hex=after[self.output_index][self.output_offset:self.output_offset + self.output_bytes].hex())

    def verify(self, observation, reference):
        require(observation["returned_u64"] == reference["returned_u64"]
                and 0 <= observation["returned_u64"] < 1 << 64, "Full u64 native status differs")
        expected = [bytearray(v) for v in self.before]
        if reference["returned_u64"] == 0:
            value = bytes.fromhex(reference["output_hex"])
            require(len(value) == self.output_bytes, "Reference output width")
            expected[self.output_index][self.output_offset:self.output_offset + self.output_bytes] = value
        require(observation["after_hex"] == [bytes(v).hex() for v in expected],
                "Output, input, padding or refusal bytes differ anywhere in an owned allocation")
