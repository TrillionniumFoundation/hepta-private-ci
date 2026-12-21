"""Fresh ctypes calls to the pinned HIA library; no host state replacement."""

import argparse
import ctypes
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import struct
import subprocess
import tempfile
import time
import traceback
import zipfile

BASE = Path(__file__).resolve().parent
STUDY = BASE.parent
REPO = STUDY.parents[2]
ORIGIN = REPO / "research/seven_cell_audit_20261220_continuation/hia_temporal_drive_learning_native"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def require(condition, label):
    if not condition:
        raise RuntimeError(label)


def pack_state(state):
    return b"".join(struct.pack("<ii", *pair) for pair in state)


def verify_origin(protocol):
    archive_path = ORIGIN / "evidence_v1/shared_drive_native_complete.zip"
    archive_data = archive_path.read_bytes()
    require(sha(archive_data) == protocol["archive_sha256"], "archive identity")
    with zipfile.ZipFile(archive_path) as archive:
        build_data = archive.read("build/BUILD_RESULT.json")
        build = json.loads(build_data)
        require(sha(build_data) == protocol["build_result_sha256"], "build identity")
        require(build_data == (ORIGIN / "evidence_v1/BUILD_RESULT.json").read_bytes(), "repository build receipt differs")
        require(build["status"] == "PASS" and build["compiler_revision"] == protocol["compiler_revision"], "build status/revision")
        source_manifest = json.loads((ORIGIN / "evidence_v1/SOURCE_MANIFEST.json").read_text())
        require(source_manifest["build_result_sha256"] == sha(build_data), "source manifest build identity")
        require(source_manifest["files"] == build["source_files"], "source manifest content")
        for name, expected in build["source_files"].items():
            require(sha((ORIGIN / name).read_bytes()) == expected, "local source identity: " + name)
            require(sha(archive.read("build/source_snapshot/" + name)) == expected, "archived snapshot identity: " + name)
        module = build["modules"]["temporal_be_q24"]
        require(module["source_sha256"] == protocol["source_sha256"], "module source identity")
        require(sha(archive.read("build/temporal_be_q24.hepta")) == protocol["source_sha256"], "archived source identity")
        require(sha(archive.read("build/temporal_be_q24.input.bin")) == module["compiler_receipt"]["input_sha256"], "compiler input identity")
        require(sha(archive.read("build/temporal_be_q24.o")) == module["object"]["object_sha256"], "object identity")
        library_data = archive.read("build/libtemporal_be_q24.so")
        require(sha(library_data) == protocol["library_sha256"] == module["library_sha256"], "library identity")
        require(library_data[:6] == b"\x7fELF\x02\x01", "ELF64 little-endian")
        elf_type, elf_machine = struct.unpack_from("<HH", library_data, 16)
        require((elf_type, elf_machine) == (3, 62), "ELF x86_64 shared library")
    return library_data, {
        "archive": str(archive_path.relative_to(REPO)), "archive_sha256": sha(archive_data),
        "build_result_sha256": sha(build_data), "source_files_verified": len(build["source_files"]),
        "source_sha256": protocol["source_sha256"], "library_sha256": sha(library_data),
        "library_bytes": len(library_data), "compiler_revision": build["compiler_revision"],
        "elf_class": "ELF64", "elf_machine": "EM_X86_64", "elf_type": "ET_DYN",
        "compiler_or_linker_invocations": 0,
    }


def run(output, scratch_root):
    protocol = json.loads((BASE / "NATIVE_PROTOCOL.json").read_text())
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "qualified platform")
    require(ctypes.sizeof(ctypes.c_void_p) == 8 and ctypes.sizeof(ctypes.c_size_t) == 8, "six-word ABI width")
    probe_bytes = (STUDY / "evidence_v1/native_probe_inputs_and_integer_oracle.json").read_bytes()
    require(sha(probe_bytes) == protocol["probe_sha256"], "frozen probe identity")
    probe = json.loads(probe_bytes)
    library_data, origin = verify_origin(protocol)
    output.mkdir()
    dump(output / "ORIGIN_VERIFICATION.json", origin)
    dump(output / "RUN_INPUT.json", {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "protocol_sha256": sha((BASE / "NATIVE_PROTOCOL.json").read_bytes()),
        "runner_sha256": sha(Path(__file__).read_bytes()), "probe_sha256": sha(probe_bytes),
        "platform": platform.platform(), "build_policy": protocol["build_policy"],
    })
    calls, native_ns, finals = 0, 0, {}
    with tempfile.TemporaryDirectory(prefix="hepta-temporal-native-", dir=scratch_root) as scratch:
        library_path = Path(scratch) / "libtemporal_be_q24.so"
        library_path.write_bytes(library_data)
        metadata = subprocess.run(["readelf", "--file-header", "--dyn-syms", str(library_path)], check=True, capture_output=True, text=True)
        (output / "ELF_METADATA.txt").write_text(metadata.stdout)
        require(" f0" in metadata.stdout, "f0 dynamic symbol")
        handle = ctypes.CDLL(str(library_path))
        fn = handle.f0
        fn.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        fn.restype = ctypes.c_uint64
        with (output / "NATIVE_TRACE.jsonl").open("x") as trace:
            for arm_name, arm in probe["arms"].items():
                actual_state = pack_state([[0, 0] for _ in range(4)])
                previous_output_sha = sha(actual_state)
                chain = sha(arm_name.encode() + actual_state)
                for record in arm["steps"]:
                    require(actual_state == pack_state(record["state_in_q24"]), "actual predecessor matches frozen oracle")
                    source = actual_state
                    workspace = struct.pack("<QQ", record["T"], 4) + b"".join(struct.pack("<Hhhh", *parameters) for parameters in record["parameters"])
                    payloads = (source, b"\xcc" * 32, workspace)
                    guards = [(bytes([0x91 + i]) * 16, bytes([0xe1 + i]) * 16) for i in range(3)]
                    buffers = [ctypes.create_string_buffer(front + body + back, len(body) + 32) for body, (front, back) in zip(payloads, guards)]
                    ranges = [(ctypes.addressof(buf), ctypes.addressof(buf) + len(buf)) for buf in buffers]
                    require(all(ranges[i][1] <= ranges[j][0] or ranges[j][1] <= ranges[i][0] for i in range(3) for j in range(i)), "disjoint live buffers")
                    arguments = [word for buf, body in zip(buffers, payloads) for word in (ctypes.addressof(buf) + 16, len(body))]
                    calls += 1
                    common = {"call": calls, "arm": arm_name, "step": record["step"], "T": record["T"], "previous_output_sha256": previous_output_sha, "input_state_sha256": sha(source), "previous_chain_sha256": chain}
                    trace.write(json.dumps({**common, "event": "before", "payloads_hex": [body.hex() for body in payloads], "guards_hex": [[front.hex(), back.hex()] for front, back in guards], "buffer_ranges": ranges}, sort_keys=True) + "\n")
                    trace.flush()
                    started = time.perf_counter_ns()
                    status = int(fn(*arguments))
                    elapsed = time.perf_counter_ns() - started
                    native_ns += elapsed
                    memory = [bytes(buf) for buf in buffers]
                    after = tuple(raw[16:16 + len(body)] for raw, body in zip(memory, payloads))
                    borders = [(raw[:16], raw[16 + len(body):]) for raw, body in zip(memory, payloads)]
                    chain_next = sha(bytes.fromhex(chain) + source + workspace + after[1])
                    expected_output = pack_state(record["expected_state_out_q24"])
                    trace.write(json.dumps({**common, "event": "after", "payloads_hex": [body.hex() for body in after], "guards_hex": [[front.hex(), back.hex()] for front, back in borders], "status_u64": status, "native_elapsed_ns": elapsed, "output_state_sha256": sha(after[1]), "next_chain_sha256": chain_next, "oracle_match": after[1] == expected_output}, sort_keys=True) + "\n")
                    trace.flush()
                    require(status == 32, "ABI returned zero-extended expected byte count")
                    require(borders == guards, "all guards unchanged")
                    require(after[0] == source and after[2] == workspace, "source/workspace unchanged")
                    require(after[1] == expected_output, "actual native output differs from oracle")
                    actual_state, previous_output_sha, chain = after[1], sha(after[1]), chain_next
                finals[arm_name] = {"calls": len(arm["steps"]), "final_state_q24": [list(struct.unpack_from("<ii", actual_state, i * 8)) for i in range(4)], "chain_sha256": chain}
        require(sha(library_path.read_bytes()) == protocol["library_sha256"], "library unchanged after calls")
    require(not library_path.exists(), "temporary library removed")
    require(calls == protocol["expected_native_calls"], "all expected calls performed")
    verify_origin(protocol)
    result = {
        "status": "PASS", "completed_utc": datetime.now(timezone.utc).isoformat(),
        "execution": "actual ctypes calls to reused pinned HIA shared library",
        "native_calls": calls, "block_updates": calls * 4, "coordinate_outputs": calls * 8,
        "all_oracle_matches": True, "all_guards_unchanged": True,
        "all_source_and_workspace_bytes_unchanged": True, "actual_native_state_chained": True,
        "native_elapsed_ns_total": native_ns, "new_builds": 0,
        "temporary_library_removed": True, "duplicate_binary_in_deliverable": False,
        "library_sha256": protocol["library_sha256"], "final_states": finals,
        "limitations": ["valid frozen inputs only", "Linux x86_64 only", "finite driven probe", "does not make host matched-q controls native", "does not prove task generalization"],
    }
    dump(output / "RESULT.json", result)
    dump(output / "MANIFEST.json", {"sha256": {p.name: sha(p.read_bytes()) for p in sorted(output.iterdir()) if p.is_file()}})
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--scratch-root", required=True, type=Path)
    parser.add_argument("--output", default="evidence_v1")
    args = parser.parse_args()
    out = (BASE / args.output).resolve()
    require(out.parent == BASE and not out.exists(), "new direct child evidence directory required")
    try:
        run(out, args.scratch_root.resolve())
    except Exception:
        if out.exists():
            dump(out / "FAILED.json", {"traceback": traceback.format_exc()})
        raise
