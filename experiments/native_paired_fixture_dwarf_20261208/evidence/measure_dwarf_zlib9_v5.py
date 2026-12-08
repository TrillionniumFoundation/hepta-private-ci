"""One scoped level-9 candidate; no source change, Cargo build or test body."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import subprocess
import time
import traceback


WORK = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-audit-20261208-456586/native-paired-minimal-fixture-v1")
BUILD = WORK / "dwarf-compression-v4-test-build"
PRIOR = WORK / "dwarf-compression-v4-test-paired-link"
OUT = WORK / "dwarf-zlib9-candidate-v5"
NAMES = (".debug_abbrev", ".debug_info", ".debug_ranges", ".debug_str", ".debug_line", ".debug_rnglists", ".debug_line_str", ".debug_macro")


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def main(comparator_text, comparator_sha):
    OUT.mkdir(exist_ok=False)
    result = {"schema": "hepta.fixture-one-level9-measurement.v5", "status": "failed",
              "candidate_only": True, "source_changes": 0, "new_cargo_builds": 0,
              "new_native_test_bodies": 0, "new_neural_requests": 0,
              "measured_test_performance_gain_claimed": False, "commands": []}
    try:
        cgroup_path = [line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::")]
        assert len(cgroup_path) == 1
        cgroup = Path("/sys/fs/cgroup") / cgroup_path[0].lstrip("/")
        result["cgroup"] = {key: (cgroup / key).read_text().strip() for key in ("cpu.max", "memory.max")}
        assert result["cgroup"] == {"cpu.max": "200000 100000", "memory.max": "8589934592"}
        result["nice"] = os.getpriority(os.PRIO_PROCESS, 0)
        assert sha(BUILD / "RESULTS.json") == "839f5839e4d70825636c5c0e515e598ed6cfb3554061674452a5eb298dce0cd9"
        build = json.loads((BUILD / "RESULTS.json").read_bytes())
        assert sha(PRIOR / "RESULTS.json") == "f2251d6b0ee8356ceefba70a8bd0fe9ac3c0f3d7762caeb23f5bce12ac4d3590"
        assert sha(PRIOR / "ELF_COMPARISON.json") == "bf9a3762982600cb68ddc5a28920d0200316123efacccae63d4a33ce1785bc0b"
        before = json.loads((PRIOR / "ELF_COMPARISON.json").read_bytes())
        assert before["status"] == "passed_full_debug_and_payload_with_exact_documented_layout_exceptions"
        selected = [row for row in before["sections"] if row["compressed_header"]["flags"] & 2048]
        assert tuple(row["name"] for row in selected) == NAMES
        assert len(selected) == 8 and all(not row["allocated"] for row in selected)
        assert ".debug_aranges" not in NAMES and ".debug_gdb_scripts" not in NAMES
        assert sha(BUILD / "LINK_INPUTS.json") == "0906d27ac95a82d3f363c867ad94379f66cfff97a154449aa15042dfd3587ac7"
        inputs = json.loads((BUILD / "LINK_INPUTS.json").read_bytes())
        for row in inputs:
            assert sha(BUILD / "link-inputs" / row["path"]) == row["sha256"]
        program = Path(build["program"]["path"])
        assert sha(program) == build["program"]["sha256"] == "6965e2cd66af58feb8b277b2a994719c25ec233b2fc65f2fc424b9e12fbb5c4e"
        for name, entry in build["source_files"].items():
            assert sha(WORK / "repo" / name) == entry["sha256"]
        response = Path(build["response"]["absolute_path"])
        assert sha(response) == "39b5fd0d422dd5c9d8dc37122667395e76a6281162dc5bd55745a7de5aa277b9"
        argv = shlex.split(response.read_text())
        assert argv[argv.index("--compress-debug-sections") + 1] == "zlib"
        assert argv[argv.index("--compress-sections") + 1] == ".debug_aranges=none"
        assert argv.count("-o") == 1
        output_index = argv.index("-o") + 1
        candidate = OUT / "candidate-zlib9-fixture"
        arguments = list(argv)
        arguments[output_index] = str(candidate)
        overrides = ["--compress-sections=" + name + "=zlib:9" for name in NAMES]
        arguments.extend(overrides)
        linker = Path(build["linker"]["path"])
        assert sha(linker) == build["linker"]["sha256"]
        full_argv = [str(linker), "-flavor", "gnu", *arguments]
        env = dict(os.environ)
        assert not env.get("LLD_REPRODUCE") and not env.get("LLD_VERSION")
        result["original_argv"] = argv
        result["only_changed_original_position"] = output_index
        result["only_added_arguments"] = overrides
        result["explicit_nonallocated_debug_sections"] = list(NAMES)
        start = time.monotonic()
        with (OUT / "LINK.stdout.log").open("wb") as out, (OUT / "LINK.stderr.log").open("wb") as err:
            process = subprocess.run(full_argv, cwd=response.parent, env=env, stdout=out, stderr=err, timeout=600)
        result["commands"].append({"argv": full_argv, "cwd": str(response.parent), "exit_code": process.returncode, "wall_seconds": time.monotonic() - start})
        assert process.returncode == 0, "The single candidate link failed"
        baseline = PRIOR / "uncompressed-fixture"
        assert sha(baseline) == "74399824fd48957ed6911a68457f8f0641702828feec61f0062eaf7714bb4ad4"
        assert hashlib.sha256(comparator_text.encode()).hexdigest() == comparator_sha == "f4b08f862a157cfcb113f48f1906dee25538a01c6e3e095be1b1ad838c5593bd"
        comparator_path = OUT / "compare_dwarf_elf_v4.py"
        comparator_path.write_text(comparator_text)
        spec = importlib.util.spec_from_file_location("readonly_comparator", comparator_path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        comparison = module.compare(candidate, baseline)
        (OUT / "ELF_COMPARISON.json").write_text(json.dumps(comparison, indent=2) + "\n")
        result["comparison"] = {"status": comparison["status"], "sha256": sha(OUT / "ELF_COMPARISON.json"), "comparator_sha256": comparator_sha}
        result["candidate"] = {"path": str(candidate), "bytes": candidate.stat().st_size, "sha256": sha(candidate)}
        result["actual_v4_test_fixture"] = build["program"]
        result["saved_bytes_vs_v4"] = build["program"]["bytes"] - candidate.stat().st_size
        result["candidate_to_v4_byte_ratio"] = candidate.stat().st_size / build["program"]["bytes"]
        for row in inputs:
            assert sha(BUILD / "link-inputs" / row["path"]) == row["sha256"]
        for name, entry in build["source_files"].items():
            assert sha(WORK / "repo" / name) == entry["sha256"]
        assert sha(program) == build["program"]["sha256"]
        assert comparison["status"] == "passed_full_debug_and_payload_with_exact_documented_layout_exceptions"
        result.update(status="one_candidate_same_object_content_gate_passed", source_and_current_v4_fixture_unchanged=True)
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    destination = OUT / "RESULTS.json"
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"receipt": str(destination), "sha256": sha(destination), "status": result["status"],
                      "error": result.get("error"), "candidate": result.get("candidate"),
                      "saved_bytes_vs_v4": result.get("saved_bytes_vs_v4"), "ratio": result.get("candidate_to_v4_byte_ratio"),
                      "comparison": result.get("comparison")}), flush=True)
    return 0 if result["status"] == "one_candidate_same_object_content_gate_passed" else 1
