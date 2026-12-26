#!/usr/bin/env python3
"""Only tool versions/identities and existing environment; no compilation."""
from pathlib import Path
import runpy
import shutil
import tomllib
C = runpy.run_path(str(Path(__file__).with_name("common_b2.py")))
globals().update({key: value for key, value in C.items() if not key.startswith("__")})

def main():
    before = guards()
    prepared = load(EVIDENCE / "PREPARED_B2.json")
    require(prepared["status"] == "PREPARED_SOURCE_ONLY", "original source-only preparation")
    extra = unreviewed_environment_keys()
    if extra:
        save(EVIDENCE / "TOOL_ENVIRONMENT_OBSERVATION_B2.json", {
            "status": "BLOCKED_UNREVIEWED_ENVIRONMENT", "additional_override_keys_only": extra,
            "source_manifest_sha256": SOURCE_SHA, "runner_manifest_sha256": runner_guard(),
            "tool_commands_executed": 0, "cargo_builds": 0})
        raise RuntimeError("unreviewed environment key names retained; values not exposed")
    commands = {
        "rustc": ["/home/alex/.cargo/bin/rustc", "-Vv"],
        "cargo": [CARGO, "-V"],
        "nextest": [CARGO, "nextest", "--version"],
        "just": [JUST, "--version"],
        "selected_rustc": ["/home/alex/.cargo/bin/rustup", "which", "--toolchain", "1.96.0", "rustc"],
        "selected_cargo": ["/home/alex/.cargo/bin/rustup", "which", "--toolchain", "1.96.0", "cargo"],
    }
    versions = {}
    for name, command in commands.items():
        result = subprocess.run(command, cwd=ROOT / "codex-rs", env=ENV, capture_output=True)
        versions[name] = {"command": command, "returncode": result.returncode,
                          "stdout": result.stdout.decode(), "stderr": result.stderr.decode()}
        save(EVIDENCE / ("TOOL_COMMAND_" + name + ".json"), versions[name])
        require(result.returncode == 0, "tool observation: " + name)
    require(versions["rustc"]["stdout"].startswith("rustc 1.96.0 ")
            and versions["cargo"]["stdout"].startswith("cargo 1.96.0 "), "actual required toolchain")
    tools = {
        "rustup": Path("/home/alex/.cargo/bin/rustup").resolve(strict=True),
        "selected_rustc": Path(versions["selected_rustc"]["stdout"].strip()).resolve(strict=True),
        "selected_cargo": Path(versions["selected_cargo"]["stdout"].strip()).resolve(strict=True),
        "cargo_nextest": Path(shutil.which("cargo-nextest", path=ENV["PATH"])).resolve(strict=True),
        "just": Path(JUST).resolve(strict=True),
        "python3": Path("/usr/bin/python3").resolve(strict=True),
        "git": Path("/usr/bin/git").resolve(strict=True),
    }
    actual = {name: {"path": str(path), "identity": identity(read(path, 256 * 1024 * 1024))}
              for name, path in tools.items()}
    configs = []
    for path_string in cargo_config_paths():
        path = Path(path_string)
        raw = read(path)
        parsed = tomllib.loads(raw.decode())
        def keys(value, prefix=""):
            found = []
            for key, item in value.items():
                label = prefix + key
                found.append(label)
                if isinstance(item, dict):
                    found.extend(keys(item, label + "."))
            return found
        configs.append({"path": str(path), "identity": identity(raw),
                        "keys_only": sorted(keys(parsed)), "values_not_printed": True})
    result = {"status": "PASS", "source_manifest_sha256": SOURCE_SHA,
              "runner_manifest_sha256": runner_guard(), "frozen_environment": ENV_FIXED,
              "additional_override_keys_only": extra, "tools": versions, "binary_identities": actual,
              "cargo_config_files": configs, "source_before": before, "source_after": guards(),
              "new_profile_inputs": {"debug": "0", "incremental": False,
                                     "other_dev_defaults_not_overridden": True,
                                     "not_claimed_equal_to_797_or_old_R1": True},
              "cargo_builds": 0, "reader_calls": 0, "native_calls": 0, "dataset_rows": 0}
    save(EVIDENCE / "TOOL_ENVIRONMENT_OBSERVATION_B2.json", result)
    print(json.dumps({"path": str(EVIDENCE / "TOOL_ENVIRONMENT_OBSERVATION_B2.json"),
                      **identity(read(EVIDENCE / "TOOL_ENVIRONMENT_OBSERVATION_B2.json"))}), flush=True)

if __name__ == "__main__":
    main()
