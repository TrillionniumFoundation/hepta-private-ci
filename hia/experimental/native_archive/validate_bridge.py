"""Observe the production bridge under an empty PATH and test its admission."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from archive_stage import sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-build", type=Path, required=True)
    parser.add_argument("--kernel-build-sha256", required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    script = Path(__file__).with_name("archive_stage.py")
    observations = []
    reference = args.reference.resolve(strict=True)

    def exercise(label, profile, objects, *, kernel=None, digest=None, expected=None, occupied=False):
        folder = args.output / label
        folder.mkdir()
        archive, receipt, trace = folder / "result.a", folder / "receipt.json", folder / "exec.strace"
        before = b"existing destination must remain unchanged"
        if occupied:
            archive.write_bytes(before)
        command = ["/usr/bin/strace", "-f", "-qq", "-e", "trace=execve,execveat", "-o", str(trace),
                   "/usr/bin/python3", "-B", str(script), "--kernel-build", str(kernel or args.kernel_build),
                   "--kernel-build-sha256", digest or args.kernel_build_sha256, "--profile", profile,
                   "--output", str(archive), "--receipt", str(receipt)]
        for path in objects:
            command += ["--object", str(path)]
        process = subprocess.run(command, cwd=folder, env={"PATH": ""}, capture_output=True, timeout=30)
        log = trace.read_text()
        execs = [line for line in log.splitlines() if re.search(r"\bexecve(?:at)?\(", line)]
        assert len(execs) == 1 and 'execve("/usr/bin/python3",' in execs[0], (label, execs)
        if expected is not None:
            assert process.returncode == 0 and not process.stderr, (label, process.stderr)
            assert archive.read_bytes() == expected
            row = json.loads(receipt.read_bytes())
            assert row["archive_sha256"] == sha(expected) and row["ar_invoked"] is False
            assert row["whole_native_delivery_qualified"] is False
        else:
            assert process.returncode != 0 and not receipt.exists(), label
            assert archive.read_bytes() == before if occupied else not archive.exists(), label
        observations.append({
            "case": label, "command": command, "returncode": process.returncode,
            "exec_count": len(execs), "only_exec": "/usr/bin/python3", "environment": {"PATH": ""},
            "trace_sha256": sha(trace.read_bytes()), "stdout": process.stdout.decode(errors="replace"),
            "stderr": process.stderr.decode(errors="replace"), "passed": True,
            "destination_unchanged_on_rejection": expected is None,
        })

    pure = reference / "token_budget.namespaced.o"
    adapter, policy = reference / "fd_transfer.adapter.o", reference / "fd_transfer.namespaced.o"
    exercise("pure", "pure", [pure], expected=(reference / "libcodex_hia_token_budget.a").read_bytes())
    exercise("fd", "fd", [adapter, policy], expected=(reference / "libcodex_hia_fd_transfer.a").read_bytes())
    if "fd_sync" in json.loads((reference / "build.json").read_bytes())["platform_components"]:
        sync_adapter, sync_policy = reference / "fd_sync.adapter.o", reference / "fd_sync.namespaced.o"
        exercise("fd-sync", "fd", [sync_adapter, sync_policy],
                 expected=(reference / "libcodex_hia_fd_sync.a").read_bytes())
        exercise("fd-sync-mixed-policy", "fd", [adapter, sync_policy])
        exercise("fd-sync-mixed-adapter", "fd", [sync_adapter, policy])
    bad_policy = args.output / "bad-policy.o"
    bad_policy.write_bytes(policy.read_bytes()[:-1])
    exercise("late-second-object-rejected", "fd", [adapter, bad_policy])
    exercise("existing-output", "pure", [pure], occupied=True)
    exercise("wrong-selected-receipt", "pure", [pure], digest="0" * 64)
    for label, mutation in [
        ("tampered-library", "library"),
        ("wrong-source-binding", "source_sha256"),
        ("old-schema-rejected", "schema"),
    ]:
        folder = args.output / (label + "-kernel")
        folder.mkdir()
        kernel = folder / "kernel-build.json"
        raw = args.kernel_build.read_bytes()
        data = json.loads(raw)
        library = (args.kernel_build.parent / "native_archive.so").read_bytes()
        if mutation == "library":
            changed = bytearray(library)
            changed[-1] ^= 1
            library = bytes(changed)
        else:
            data[mutation] = "0" * 64 if mutation == "source_sha256" else "codex.hia.native-build.v1"
            raw = (json.dumps(data, sort_keys=True) + "\n").encode()
        kernel.write_bytes(raw)
        (folder / "native_archive.so").write_bytes(library)
        exercise(label, "pure", [pure], kernel=kernel, digest=sha(raw))
    result = {
        "schema": "codex.hia.experimental-archive-bridge-validation.v1",
        "status": "passed", "kernel_build_sha256": args.kernel_build_sha256,
        "test_source_sha256": sha(Path(__file__).read_bytes()),
        "bridge_sha256": sha(script.read_bytes()), "strace_sha256": sha(Path("/usr/bin/strace").read_bytes()),
        "observations": observations,
        "scope": "archive_stage remains Python/ctypes/file IO; no ar or other child executable after Python starts",
    }
    (args.output / "bridge-validation.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": "passed", "commands": len(observations), "no_child_execs": True}))


if __name__ == "__main__":
    main()
