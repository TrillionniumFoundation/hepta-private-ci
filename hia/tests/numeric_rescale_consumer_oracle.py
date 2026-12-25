"""Compare complete frozen/current numeric APIs and exact canonical receipts."""

import json
import os
from pathlib import Path
import shutil
import subprocess

from numeric_rescale_original import FIXTURES, ROOT, frozen_sources, require, sha

MODULES = ("bounded", "canonical_digest", "digest", "fixed", "identity",
           "numeric_conversion", "numeric_profile", "registry")
NATIVE_MODULES = ("identity_native", "hia_native_fixed", "numeric_conversion_native")
LINK_MODULES = ("types_fixed", "types_identity", "numeric_rescale")


def bind(inputs, *paths):
    inputs.update({str(path): sha(path) for path in paths})


def crate_root(original):
    # Preserve the original exports of every complete selected module. The
    # harness excludes unrelated types modules; no primitive type is invented.
    exports = [line for line in original.splitlines()
               if any(line.startswith("pub use " + name + "::") for name in MODULES)]
    require(exports, "original numeric crate exports are absent")
    return ('#![forbid(unsafe_code)]\n' +
            "".join("mod " + name + ";\n" for name in MODULES) +
            '#[cfg(feature = "hia-native")]\nmod hia_native_fixed;\n' +
            "\n".join(exports) + "\n")


def command(argv, work, stem):
    result = subprocess.run(argv, capture_output=True, timeout=240)
    (work / (stem + ".stdout")).write_bytes(result.stdout)
    (work / (stem + ".stderr")).write_bytes(result.stderr)
    require(result.returncode == 0, "numeric consumer compilation failed: " + stem)
    return {"argv": argv, "exit_code": result.returncode,
            "stdout": str(work / (stem + ".stdout")),
            "stderr": str(work / (stem + ".stderr"))}


def build_consumers(work, directory, report):
    manifest, sources, inputs = frozen_sources()
    bind(inputs, Path(__file__).resolve(), FIXTURES / "consumer_main.rs",
         FIXTURES / "oracle.Cargo.toml", FIXTURES / "oracle-types.Cargo.toml",
         FIXTURES / "oracle.Cargo.lock")
    original = work / "original-consumer"
    (original / "src").mkdir(parents=True, exist_ok=False)
    shutil.copy2(FIXTURES / "consumer_main.rs", original / "src/main.rs")
    shutil.copy2(FIXTURES / "oracle.Cargo.toml", original / "Cargo.toml")
    shutil.copy2(FIXTURES / "oracle.Cargo.lock", original / "Cargo.lock")
    types = original / "frozen-types"
    (types / "src").mkdir(parents=True)
    shutil.copy2(FIXTURES / "oracle-types.Cargo.toml", types / "Cargo.toml")
    (types / "src/lib.rs").write_text(crate_root(sources["lib.rs.txt"]))
    for name in MODULES:
        (types / "src" / (name + ".rs")).write_text(sources[name + ".rs.txt"])
    target = original / "target"
    commands = [command([os.environ.get("CARGO", "cargo"), "build", "--locked",
                         "--manifest-path", str(original / "Cargo.toml"),
                         "--target-dir", str(target)], work, "original-build")]
    old_binary = target / "debug/hia-numeric-rescale-original"
    dependencies = target / "debug/deps"
    libraries = {}
    for name in ("sha2", "serde_json"):
        candidates = list(dependencies.glob("lib" + name + "-*.rlib"))
        require(len(candidates) == 1, "ambiguous numeric dependency: " + name)
        libraries[name] = candidates[0]
        bind(inputs, candidates[0])
    rustc = os.environ.get("RUSTC", "rustc")
    current = work / "current-consumer"
    (current / "src").mkdir(parents=True)
    source = ROOT / "codex-rs/hepta-types/src"
    utils = ROOT / "codex-rs/utils/hia-native/src"
    current_paths = [source / (name + ".rs") for name in (*MODULES, *NATIVE_MODULES, "lib")]
    current_paths += [utils / (name + ".rs")
                      for name in ("lib", "borrowed", "fixed", "identity", "numeric_rescale")]
    current_paths += [directory / ("libcodex_hia_" + name + ".a") for name in LINK_MODULES]
    bind(inputs, *current_paths)
    for name in (*MODULES, *NATIVE_MODULES):
        shutil.copy2(source / (name + ".rs"), current / "src" / (name + ".rs"))
    (current / "src/lib.rs").write_text(crate_root((source / "lib.rs").read_text()))
    shutil.copy2(FIXTURES / "consumer_main.rs", current / "main.rs")
    bridge = current / "libcodex_utils_hia_native.rlib"
    argv = [rustc, "--edition=2024", "--crate-name", "codex_utils_hia_native",
            "--crate-type", "rlib", "--cfg", 'feature="hia-native"']
    for feature in ("types-fixed", "types-identity", "numeric-rescale"):
        argv.extend(["--cfg", 'feature="' + feature + '"'])
    argv.extend([str(utils / "lib.rs"), "-o", str(bridge)])
    commands.append(command(argv, work, "bridge-build"))
    current_types = current / "libcodex_hepta_types.rlib"
    commands.append(command(
        [rustc, "--edition=2024", "-C", "overflow-checks=yes",
         "--crate-name", "codex_hepta_types", "--crate-type", "rlib",
         "--cfg", 'feature="hia-native"', str(current / "src/lib.rs"),
         "-L", "dependency=" + str(dependencies),
         "--extern", "sha2=" + str(libraries["sha2"]),
         "--extern", "codex_utils_hia_native=" + str(bridge),
         "-o", str(current_types)], work, "current-types-build"))
    binary = current / "consumer"
    argv = [rustc, "--edition=2024", "-C", "overflow-checks=yes", str(current / "main.rs"),
            "-L", "dependency=" + str(dependencies), "-L", "dependency=" + str(current),
            "-L", "native=" + str(directory),
            "--extern", "codex_hepta_types=" + str(current_types),
            "--extern", "serde_json=" + str(libraries["serde_json"]), "-o", str(binary)]
    for name in LINK_MODULES:
        argv.extend(["-l", "static=codex_hia_" + name])
    commands.append(command(argv, work, "current-build"))
    bind(inputs, old_binary, binary, bridge, current_types, current / "main.rs")
    for folder in (original / "src", types / "src", current / "src"):
        bind(inputs, *(path for path in folder.rglob("*") if path.is_file()))
    report["consumer_oracle"] = {
        "source_authority": manifest, "commands": commands, "inputs": dict(inputs),
        "original_binary_sha256": sha(old_binary), "current_binary_sha256": sha(binary),
        "whole_crate_qualified": False,
        "scope": "Complete frozen/current rescale_signal and rescale_signal_registered, profile/schema/registry checks, real canonical encoding and exact digests. Eight complete primitive modules execute with pinned sha2. Current code uses the actual safe FFI, numeric adapter and existing native identity/fixed adapters. Only the crate export list and test harness are assembled; full crate and product gates remain separate.",
    }
    return old_binary, binary, inputs


def compare_consumers(work, directory, report):
    from numeric_rescale_consumer_cases import consumer_cases
    case_path = Path(__file__).resolve().with_name("numeric_rescale_consumer_cases.py")
    case_sha = sha(case_path)
    work.mkdir(parents=True, exist_ok=False)
    old, current, inputs = build_consumers(work, directory, report)
    inputs[str(case_path)] = case_sha
    cases = consumer_cases()
    payload = json.dumps(cases, ensure_ascii=False).encode()
    (work / "cases.json").write_bytes(payload)
    outputs = []
    for label, binary in (("original", old), ("current", current)):
        run = subprocess.run([str(binary)], input=payload, capture_output=True, timeout=120)
        (work / (label + ".stdout")).write_bytes(run.stdout)
        (work / (label + ".stderr")).write_bytes(run.stderr)
        require(run.returncode == 0, "numeric consumer execution failed: " + label)
        outputs.append(json.loads(run.stdout))
    require(len(outputs[0]) == len(cases) == len(outputs[1]), "numeric case inventory differs")
    for index, (case, expected, actual) in enumerate(zip(cases, *outputs, strict=True)):
        require(expected == actual, f"numeric consumer case {index} ({case['name']}) differs: "
                f"{expected!r} != {actual!r}")
    errors = sorted({value["error"] for value in outputs[0] if "error" in value})
    reachable_errors = {"UnregisteredProfile", "MissingNormalization", "UnknownNormalization",
                        "NormalizationMismatch", "UnitMismatch", "Shape", "InvalidRange",
                        "OutOfRange", "Overflow"}
    require(set(errors) == reachable_errors, "reachable numeric error inventory is incomplete")
    report["consumer_cases"] = len(cases)
    report["consumer_error_variants"] = errors
    report["consumer_original_output_sha256"] = sha(work / "original.stdout")
    report["consumer_current_output_sha256"] = sha(work / "current.stdout")
    report["consumer_oracle"]["inputs"] = dict(inputs)
    require(all(sha(path) == digest for path, digest in inputs.items()),
            "numeric source, generated harness, dependency or executable changed")
    return inputs
