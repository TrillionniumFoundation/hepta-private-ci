"""Compile exact fixed-head Rust sources before/after one cfg patch; metadata only."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import time
import tomllib
import traceback


HEAD = "e20ab931d1ebe5c4facf218a1e08df998b90c58c"
CRATE = Path("codex-rs/utils/hia-native")
BLOBS = {
    "Cargo.toml": "162b2d0c7247bceb3aa6f0fc9a63dc5833e13ef7",
    "src/lib.rs": "7df959da3ba75289a257f1dc1e53c63887239e49",
    "src/borrowed.rs": "2f93b71eaea6ed258360c0963553820531b8998a",
    "src/neuron_temporal_credit.rs": "2b9f713d6c673651079ce4268007f85d7f0ce4bf",
}
PATCH_SHA = "2b1bcca8aa23a087ea6811c14eedae48f9509181a1b5471dc86e37d4f633a7c4"
AFTER_SHA = "c6824409c5b996d60815828291d3d20eafbb5eb884c9982f27eda7c261de24de"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--patch", type=Path, required=True)
    parser.add_argument("--rustc", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    source = args.source_root.resolve()
    output = args.output_dir.resolve()
    require(not output.exists(), "output must be new")
    protected = [source, args.patch.resolve(), Path(__file__).resolve()]
    require(not any(output == p or output in p.parents or p in output.parents
                    for p in protected), "output overlaps retained inputs")
    output.mkdir(parents=True)
    report = {
        "schema": "hia-isolated-feature-rustc-metadata-v1", "status": "FAIL",
        "repository_head": HEAD, "full_cargo_build": False,
        "hia_native_link": False, "hia_native_execution": False,
        "production_qualification": False, "original_branch_changes": False,
        "commands": [],
    }

    def run(name, argv, cwd):
        start = time.perf_counter_ns()
        result = subprocess.run(argv, cwd=cwd, capture_output=True, timeout=60)
        (output / (name + ".stdout")).write_bytes(result.stdout)
        (output / (name + ".stderr")).write_bytes(result.stderr)
        report["commands"].append({
            "name": name, "argv": [str(a) for a in argv], "cwd": str(cwd),
            "exit_code": result.returncode,
            "wall_ns": time.perf_counter_ns() - start,
            "stdout_sha256": sha(result.stdout), "stderr_sha256": sha(result.stderr),
        })
        return result

    try:
        captured = {}
        for name, expected in BLOBS.items():
            data = (source / name).read_bytes()
            actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            require(actual == expected, "fixed source blob differs: " + name)
            captured[name] = data
        manifest = tomllib.loads(captured["Cargo.toml"].decode())
        require(manifest["features"]["neuron-temporal-credit"] == ["hia-native"],
                "unexpected isolated feature closure")
        patch = args.patch.read_bytes()
        require(sha(patch) == PATCH_SHA, "patch bytes differ")
        (output / "proposed.patch").write_bytes(patch)
        report["input_pins"] = {
            name: {"git_blob": BLOBS[name], "sha256": sha(data), "bytes": len(data)}
            for name, data in captured.items()
        }
        report["patch_sha256"] = sha(patch)
        report["script_sha256"] = sha(Path(__file__).read_bytes())
        for stage in ("before", "after"):
            for name, data in captured.items():
                target = output / stage / CRATE / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        git = shutil.which("git")
        require(git is not None, "git apply unavailable")
        for verb in ("check", "apply"):
            argv = [git, "apply"]
            if verb == "check":
                argv.append("--check")
            argv.append(str(output / "proposed.patch"))
            applied = run("patch-" + verb, argv, output / "after")
            require(applied.returncode == 0, "patch " + verb + " failed")
        after_lib = output / "after" / CRATE / "src/lib.rs"
        require(sha(after_lib.read_bytes()) == AFTER_SHA, "proposed lib bytes differ")
        for name in captured:
            if name != "src/lib.rs":
                require((output / "after" / CRATE / name).read_bytes() == captured[name],
                        "patch changed another input")
        version = run("rustc-version", [str(args.rustc), "--version", "--verbose"], output)
        require(version.returncode == 0, "rustc version failed")
        require(b"host: x86_64-unknown-linux-gnu" in version.stdout, "unexpected host")
        report["rustc_version"] = version.stdout.decode()
        for stage in ("before", "after"):
            argv = [str(args.rustc), "--crate-name", "codex_utils_hia_native",
                    "--crate-type", "lib", "--edition=2024", "--emit=metadata",
                    "--target=x86_64-unknown-linux-gnu", "--error-format=json",
                    "--cfg", 'feature="hia-native"',
                    "--cfg", 'feature="neuron-temporal-credit"',
                    str(output / stage / CRATE / "src/lib.rs"),
                    "-o", str(output / (stage + ".rmeta"))]
            result = run(stage, argv, output)
            diagnostics = [json.loads(line) for line in result.stderr.splitlines()]
            errors = [r for r in diagnostics if r.get("level") == "error"]
            report[stage] = {"exit_code": result.returncode,
                             "error_codes": [r.get("code") for r in errors]}
            if stage == "before":
                require(result.returncode != 0 and any(
                    r.get("code", {}).get("code") == "E0432"
                    and "crate::borrowed" in r.get("message", "")
                    for r in errors if r.get("code") is not None),
                    "original did not reproduce the scoped unresolved import")
            else:
                require(result.returncode == 0 and not errors, "patched metadata compilation failed")
                report["after"]["metadata_sha256"] = sha((output / "after.rmeta").read_bytes())
        require(all((source / name).read_bytes() == data for name, data in captured.items()),
                "retained inputs changed")
        report["status"] = "PASS_CFG_METADATA_ONLY"
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        (output / "RESULT.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        print(json.dumps({"status": report["status"], "report": str(output / "RESULT.json")}))


if __name__ == "__main__":
    main()
