"""Audit the already-built fixture using only the retained original link inputs."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import subprocess
import tarfile
import time
import traceback


BASE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-audit-20261208-456586")
WORK = BASE / "native-paired-minimal-fixture-v1"
BUILD = WORK / "dwarf-compression-v5-test-recapture"
OUT = WORK / "dwarf-compression-v5-test-paired-link"
CAPTURE_RECEIPT_SHA = "0b71de903458690e70c643172b0080135ea639b98542cbfa82366c3282feec09"
RESPONSE_SHA = "1f139f672f0a19edbdedb035c646ed9347f6a1708ee38e14769e1ed10830756a"


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while block := source.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def main(comparator_text, comparator_sha):
    OUT.mkdir(exist_ok=False)
    result = {"schema": "hepta.fixture-same-object-paired-test-link.v5", "status": "failed", "commands": [],
              "new_cargo_builds": 0, "native_test_bodies_executed": 0, "new_neural_requests": 0,
              "normal_generated_build_id_exact_20byte_exception": True, "timing_tests_authorized_by_this_receipt": False}
    try:
        groups = [line.split(":", 2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::")]
        assert len(groups) == 1
        group = Path("/sys/fs/cgroup") / groups[0].lstrip("/")
        result["cgroup"] = {name: (group / name).read_text().strip() for name in ("cpu.max", "memory.max")}
        assert result["cgroup"] == {"cpu.max": "200000 100000", "memory.max": "8589934592"}
        assert sha(BUILD / "RESULTS.json") == CAPTURE_RECEIPT_SHA
        prior = json.loads((BUILD / "RESULTS.json").read_bytes())
        assert prior["status"] == "normal_default_build_and_exact_link_capture_passed" and all(row["exit_code"] == 0 for row in prior["commands"])
        archive = Path(prior["reproduce_archive"]["path"])
        assert sha(archive) == prior["reproduce_archive"]["sha256"]
        assert sha(Path(prior["program"]["retained_path"])) == prior["program"]["sha256"]
        assert sha(Path(prior["program"]["path"])) == prior["program"]["sha256"]
        inputs = BUILD / "link-inputs"
        manifest = []
        names = set()
        with tarfile.open(archive, "r:") as tar:
            for member in tar:
                name = member.name
                path = Path(name)
                assert not path.is_absolute() and ".." not in path.parts and name not in names
                names.add(name)
                assert member.isfile() or member.isdir()
                if member.isdir():
                    continue
                destination = inputs / path
                assert destination.is_file() and not destination.is_symlink() and destination.stat().st_size == member.size
                source = tar.extractfile(member)
                assert source is not None
                digest = hashlib.sha256()
                while block := source.read(1024 * 1024):
                    digest.update(block)
                assert sha(destination) == digest.hexdigest()
                manifest.append({"path": name, "bytes": member.size, "sha256": digest.hexdigest()})
        expected_files = {row["path"] for row in manifest}
        assert {str(path.relative_to(inputs)) for path in inputs.rglob("*") if path.is_file()} == expected_files
        assert not any(path.is_symlink() for path in inputs.rglob("*"))
        (OUT / "LINK_INPUTS.json").write_text(json.dumps(manifest, indent=2) + "\n")
        result["link_inputs"] = {"members": len(manifest), "bytes": sum(row["bytes"] for row in manifest), "manifest_sha256": sha(OUT / "LINK_INPUTS.json"), "archive_sha256": sha(archive)}
        response = inputs / "fixture-link/response.txt"
        assert sha(response) == RESPONSE_SHA
        argv = shlex.split(response.read_text(), posix=True)
        compression_positions = [i for i, value in enumerate(argv) if value == "--compress-debug-sections"]
        assert len(compression_positions) == 1
        compression_index = compression_positions[0] + 1
        assert argv[compression_index] == "zlib"
        override_positions = [i for i, value in enumerate(argv) if value == "--compress-sections"]
        expected_overrides = [
            ".debug_aranges=none", ".debug_abbrev=zlib:9", ".debug_info=zlib:9",
            ".debug_ranges=zlib:9", ".debug_str=zlib:9", ".debug_line=zlib:9",
            ".debug_rnglists=zlib:9", ".debug_line_str=zlib:9", ".debug_macro=zlib:9",
        ]
        assert [argv[index + 1] for index in override_positions] == expected_overrides
        level9_positions = [index + 1 for index in override_positions[1:]]
        assert argv.count("--build-id=sha1") == 1
        assert not any(value.startswith("--compress-debug-sections=") for value in argv)
        output_positions = [i for i, value in enumerate(argv) if value == "-o"]
        assert len(output_positions) == 1
        output_index = output_positions[0] + 1
        assert "hepta_supervisor_paired_fixture" in argv[output_index] or "hepta-supervisor-paired-fixture" in argv[output_index]
        result["prior_capture_receipt"] = {"sha256": CAPTURE_RECEIPT_SHA, "original_status": prior["status"], "canonical_argv_parsed": True}
        result["response"] = {"path": str(response), "sha256": RESPONSE_SHA, "argc": len(argv), "original_argv": argv, "compression_value_index": compression_index, "output_value_index": output_index}
        linker = Path(prior["linker"]["path"])
        assert sha(linker) == prior["linker"]["sha256"]
        result["linker"] = prior["linker"]
        env = dict(os.environ)
        assert not env.get("LLD_REPRODUCE") and not env.get("LLD_VERSION")
        pairs = []
        for label, compression in (("compressed", "zlib"), ("uncompressed", "none")):
            destination = OUT / (label + "-fixture")
            arguments = list(argv)
            arguments[compression_index] = compression
            if label == "uncompressed":
                for index in level9_positions:
                    assert arguments[index].endswith("=zlib:9")
                    arguments[index] = arguments[index].rsplit("=", 1)[0] + "=none"
            arguments[output_index] = str(destination)
            changed = [i for i, (left, right) in enumerate(zip(argv, arguments, strict=True)) if left != right]
            expected_changed = [output_index] if label == "compressed" else sorted([compression_index, output_index, *level9_positions])
            assert changed == expected_changed
            full_argv = [str(linker), "-flavor", "gnu", *arguments]
            start = time.monotonic()
            with (OUT / f"{label}.stdout.log").open("wb") as stdout, (OUT / f"{label}.stderr.log").open("wb") as stderr:
                process = subprocess.run(full_argv, cwd=response.parent, env=env, stdout=stdout, stderr=stderr, timeout=300)
            row = {"label": label, "argv": full_argv, "cwd": str(response.parent), "exit_code": process.returncode,
                   "wall_seconds": time.monotonic() - start, "changed_response_positions": changed,
                   "stdout_sha256": sha(OUT / f"{label}.stdout.log"), "stderr_sha256": sha(OUT / f"{label}.stderr.log")}
            result["commands"].append(row)
            assert process.returncode == 0, f"{label} replay link failed"
            row["program"] = {"path": str(destination), "bytes": destination.stat().st_size, "sha256": sha(destination)}
            if label == "compressed":
                row["equals_cargo_entire_elf"] = row["program"]["sha256"] == prior["program"]["sha256"]
                assert row["equals_cargo_entire_elf"], "Compressed replay must reproduce Cargo's entire ELF before any counterfactual comparison"
            pairs.append(destination)
        assert hashlib.sha256(comparator_text.encode()).hexdigest() == comparator_sha
        comparator = OUT / "compare_dwarf_elf_v4.py"
        comparator.write_text(comparator_text)
        spec = importlib.util.spec_from_file_location("independent_elf_comparison_v4", comparator)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        comparison = module.compare(pairs[0], pairs[1])
        (OUT / "ELF_COMPARISON.json").write_text(json.dumps(comparison, indent=2) + "\n")
        result["comparison"] = {"path": str(OUT / "ELF_COMPARISON.json"), "sha256": sha(OUT / "ELF_COMPARISON.json"), "comparator_sha256": comparator_sha,
                                "status": comparison["status"], "differences": comparison["differences"]}
        for item in manifest:
            assert sha(inputs / item["path"]) == item["sha256"]
        assert sha(Path(prior["program"]["path"])) == prior["program"]["sha256"]
        for name, row in prior["source_files"].items():
            assert sha(WORK / "repo" / name) == row["sha256"]
        result.update(status="same_object_payload_and_documented_layout_gate_passed" if comparison["status"] == "passed_full_debug_and_payload_with_exact_documented_layout_exceptions" else "same_object_payload_and_documented_layout_gate_failed",
                      all_link_inputs_unchanged=True, cargo_fixture_unchanged=True, source_unchanged=True)
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    destination = OUT / "RESULTS.json"
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"receipt": str(destination), "sha256": sha(destination), "status": result["status"], "error": result.get("error"), "comparison": result.get("comparison"), "programs": [row.get("program") for row in result["commands"]]}), flush=True)
    return 0 if result["status"] == "same_object_payload_and_documented_layout_gate_passed" else 1
