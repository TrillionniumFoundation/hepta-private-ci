"""Compare complete frozen/current sparse APIs and exact state/receipt identities."""

import json
import os
from pathlib import Path
import shutil
import subprocess

from neuron_sparse_original import FIXTURES, ROOT, frozen_sources, require, sha

TYPE_MODULES = ("bounded", "digest", "identity", "cell_split", "topology")
TYPE_FIXTURES = {"bounded": "types_bounded.rs.txt", "digest": "types_digest.rs.txt",
                 "identity": "types_identity.rs.txt", "cell_split": "types_cell_split.rs.txt",
                 "topology": "topology.rs.txt"}
NEURON_ROOT = ('#![forbid(unsafe_code)]\nmod cell_split;\npub use cell_split::*;\npub mod sparse;\n')
PROBE_APPEND = '\n#[path = "consumer_probe.rs"]\npub mod qualification_probe;\n'


def bind(inputs, *paths):
    inputs.update({str(path): sha(path) for path in paths})


def type_root(original):
    exports = [line for line in original.splitlines()
               if any(line.startswith("pub use " + name + "::") for name in TYPE_MODULES)]
    require(exports, "original Neuron primitive exports are absent")
    return ('#![forbid(unsafe_code)]\n' +
            "".join("mod " + name + ";\n" for name in TYPE_MODULES) +
            "\n".join(exports) + "\n")


def command(argv, work, stem):
    result = subprocess.run(argv, capture_output=True, timeout=240)
    (work / (stem + ".stdout")).write_bytes(result.stdout)
    (work / (stem + ".stderr")).write_bytes(result.stderr)
    require(result.returncode == 0, "Neuron consumer compilation failed: " + stem)
    return {"argv": argv, "exit_code": result.returncode,
            "stdout": str(work / (stem + ".stdout")),
            "stderr": str(work / (stem + ".stderr"))}


def prepare_original(original, sources):
    (original / "src").mkdir(parents=True, exist_ok=False)
    shutil.copy2(FIXTURES / "consumer_main.rs", original / "src/main.rs")
    shutil.copy2(FIXTURES / "oracle.Cargo.toml", original / "Cargo.toml")
    types = original / "frozen-types"
    (types / "src").mkdir(parents=True)
    shutil.copy2(FIXTURES / "oracle-types.Cargo.toml", types / "Cargo.toml")
    (types / "src/lib.rs").write_text(type_root(sources["types_lib.rs.txt"]))
    for name in TYPE_MODULES:
        (types / "src" / (name + ".rs")).write_text(sources[TYPE_FIXTURES[name]])
    neuron = original / "frozen-neuron"
    (neuron / "src").mkdir(parents=True)
    shutil.copy2(FIXTURES / "oracle-neuron.Cargo.toml", neuron / "Cargo.toml")
    (neuron / "src/lib.rs").write_text(NEURON_ROOT)
    (neuron / "src/cell_split.rs").write_text(sources["neuron_cell_split.rs.txt"])
    (neuron / "src/sparse.rs").write_text(sources["sparse.rs.txt"] + PROBE_APPEND)
    shutil.copy2(FIXTURES / "consumer_probe.rs", neuron / "src/consumer_probe.rs")


def build_consumers(work, directory, report):
    manifest, sources, inputs = frozen_sources()
    bind(inputs, Path(__file__).resolve(), FIXTURES / "consumer_main.rs",
         FIXTURES / "consumer_probe.rs", FIXTURES / "oracle.Cargo.toml",
         FIXTURES / "oracle-neuron.Cargo.toml", FIXTURES / "oracle-types.Cargo.toml",
         FIXTURES / "oracle.Cargo.lock")
    original = work / "original-consumer"
    prepare_original(original, sources)
    shutil.copy2(FIXTURES / "oracle.Cargo.lock", original / "Cargo.lock")
    target = original / "target"
    commands = [command([os.environ.get("CARGO", "cargo"), "build", "--locked",
                         "--manifest-path", str(original / "Cargo.toml"),
                         "--target-dir", str(target)], work, "original-build")]
    old_binary = target / "debug/hia-neuron-sparse-original"
    dependencies = target / "debug/deps"
    libraries = {}
    for name in ("sha2", "serde_json"):
        candidates = list(dependencies.glob("lib" + name + "-*.rlib"))
        require(len(candidates) == 1, "ambiguous Neuron dependency: " + name)
        libraries[name] = candidates[0]
        bind(inputs, candidates[0])
    rustc = os.environ.get("RUSTC", "rustc")
    current = work / "current-consumer"
    (current / "types").mkdir(parents=True)
    (current / "neuron").mkdir()
    type_source = ROOT / "codex-rs/hepta-types/src"
    neuron_source = ROOT / "codex-rs/hepta-neuron/src"
    utils = ROOT / "codex-rs/utils/hia-native/src"
    current_paths = [type_source / (name + ".rs") for name in (*TYPE_MODULES, "lib")]
    current_paths += [neuron_source / (name + ".rs")
                      for name in ("sparse", "sparse_native", "cell_split")]
    current_paths += [utils / (name + ".rs") for name in ("lib", "borrowed", "neuron_sparse")]
    current_paths += [directory / "libcodex_hia_neuron_sparse.a"]
    bind(inputs, *current_paths)
    for name in TYPE_MODULES:
        shutil.copy2(type_source / (name + ".rs"), current / "types" / (name + ".rs"))
    (current / "types/lib.rs").write_text(type_root((type_source / "lib.rs").read_text()))
    (current / "neuron/lib.rs").write_text(NEURON_ROOT)
    for name in ("cell_split", "sparse_native"):
        shutil.copy2(neuron_source / (name + ".rs"), current / "neuron" / (name + ".rs"))
    (current / "neuron/sparse.rs").write_text((neuron_source / "sparse.rs").read_text() + PROBE_APPEND)
    shutil.copy2(FIXTURES / "consumer_probe.rs", current / "neuron/consumer_probe.rs")
    shutil.copy2(FIXTURES / "consumer_main.rs", current / "main.rs")
    bridge = current / "libcodex_utils_hia_native.rlib"
    commands.append(command(
        [rustc, "--edition=2024", "--crate-name", "codex_utils_hia_native",
         "--crate-type", "rlib", "--cfg", 'feature="hia-native"',
         "--cfg", 'feature="neuron-sparse"', str(utils / "lib.rs"), "-o", str(bridge)],
        work, "bridge-build"))
    current_types = current / "libcodex_hepta_types.rlib"
    commands.append(command(
        [rustc, "--edition=2024", "-C", "overflow-checks=yes",
         "--crate-name", "codex_hepta_types", "--crate-type", "rlib",
         str(current / "types/lib.rs"), "-L", "dependency=" + str(dependencies),
         "--extern", "sha2=" + str(libraries["sha2"]), "-o", str(current_types)],
        work, "current-types-build"))
    current_neuron = current / "libcodex_hepta_neuron.rlib"
    commands.append(command(
        [rustc, "--edition=2024", "-C", "overflow-checks=yes",
         "--crate-name", "codex_hepta_neuron", "--crate-type", "rlib",
         "--cfg", 'feature="hia-native"', str(current / "neuron/lib.rs"),
         "-L", "dependency=" + str(dependencies), "-L", "dependency=" + str(current),
         "--extern", "codex_hepta_types=" + str(current_types),
         "--extern", "codex_utils_hia_native=" + str(bridge),
         "--extern", "serde_json=" + str(libraries["serde_json"]), "-o", str(current_neuron)],
        work, "current-neuron-build"))
    binary = current / "consumer"
    commands.append(command(
        [rustc, "--edition=2024", "-C", "overflow-checks=yes", str(current / "main.rs"),
         "-L", "dependency=" + str(dependencies), "-L", "dependency=" + str(current),
         "-L", "native=" + str(directory),
         "--extern", "codex_hepta_neuron=" + str(current_neuron),
         "--extern", "serde_json=" + str(libraries["serde_json"]),
         "-l", "static=codex_hia_neuron_sparse", "-o", str(binary)],
        work, "current-build"))
    bind(inputs, old_binary, binary, bridge, current_types, current_neuron, current / "main.rs")
    for folder in (original / "src", original / "frozen-types/src",
                   original / "frozen-neuron/src", current / "types", current / "neuron"):
        bind(inputs, *(path for path in folder.rglob("*") if path.is_file()))
    report["consumer_oracle"] = {
        "source_authority": manifest, "commands": commands, "inputs": dict(inputs),
        "original_binary_sha256": sha(old_binary), "current_binary_sha256": sha(binary),
        "whole_crate_qualified": False,
        "scope": "Complete original/current sparse_tick, SparseConfig and SparseCheckpoint implementations plus real cell-state projection module; exact frontier errors, successor/receipt values, real SHA-256 digests and observable derived/split state compare. Five complete original/current primitive modules run with pinned sha2; their independent optional native kernels are not activated in this isolated harness. Current Neuron uses the actual safe native FFI/adapter. Only crate export roots and identical child probes are assembled. Full Cargo feature closure, journal and product tests remain separate.",
    }
    return old_binary, binary, inputs


def compare_consumers(work, directory, report):
    from neuron_sparse_consumer_cases import consumer_cases
    case_path = Path(__file__).resolve().with_name("neuron_sparse_consumer_cases.py")
    case_sha = sha(case_path)
    work.mkdir(parents=True, exist_ok=False)
    old, current, inputs = build_consumers(work, directory, report)
    inputs[str(case_path)] = case_sha
    cases = consumer_cases()
    payload = json.dumps(cases, ensure_ascii=False).encode()
    (work / "cases.json").write_bytes(payload)
    outputs = []
    for label, binary in (("original", old), ("current", current)):
        run = subprocess.run([str(binary)], input=payload, capture_output=True, timeout=180)
        (work / (label + ".stdout")).write_bytes(run.stdout)
        (work / (label + ".stderr")).write_bytes(run.stderr)
        require(run.returncode == 0, "Neuron consumer execution failed: " + label)
        outputs.append(json.loads(run.stdout))
    require(len(outputs[0]) == len(cases) == len(outputs[1]), "Neuron case inventory differs")
    for index, (case, expected, actual) in enumerate(zip(cases, *outputs, strict=True)):
        require(expected == actual, f"Neuron consumer case {index} ({case['name']}) differs")
        if case["expected_error"] is not None:
            require(expected["steps"][-1].get("error") == case["expected_error"],
                    "Neuron error precedence fixture was not exercised: " + case["name"])
    errors = sorted({step["error"] for value in outputs[0]
                     for step in value["steps"] if "error" in step})
    reachable_errors = {"InvalidConfig", "InvalidInput", "InvalidCheckpoint", "ScopeDrift",
                        "ConfigDrift", "Sequence", "Clock"}
    require(set(errors) == reachable_errors, "original Neuron error inventory is incomplete")
    report["consumer_cases"] = len(cases)
    report["consumer_successful_steps"] = sum("checkpoint" in step for value in outputs[0]
                                             for step in value["steps"])
    report["consumer_error_variants"] = errors
    report["consumer_original_output_sha256"] = sha(work / "original.stdout")
    report["consumer_current_output_sha256"] = sha(work / "current.stdout")
    report["consumer_oracle"]["inputs"] = dict(inputs)
    require(all(sha(path) == digest for path, digest in inputs.items()),
            "Neuron source, generated harness, dependency or executable changed")
    return inputs
