"""Exercise this kernel through the unchanged pinned official bounded observer."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from build_kernel import REVISION
from naming import INVALID, Kernel, LIMIT, SHORT, sha, unique

OBSERVER_SHA256 = "1d298396e97b6d362bcd51121eff1d2f411305133fadb1c974477b2dd9052c29"
EXPECTED = {
    "Max cpu time": (10, 10), "Max address space": (256 << 20, 256 << 20),
    "Max stack size": (8 << 20, 8 << 20), "Max file size": (16 << 20, 16 << 20),
    "Max open files": (32, 32), "Max core file size": (0, 0),
}

def live_limits(raw):
    rows = {}
    for line in raw.splitlines()[1:]:
        parts = re.split(r"\s{2,}", line.strip())
        if len(parts) >= 3 and parts[0] in EXPECTED and parts[1].isdigit() and parts[2].isdigit():
            rows[parts[0]] = (int(parts[1]), int(parts[2]))
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-build", type=Path, required=True)
    parser.add_argument("--kernel-build-sha256", required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--validation-sha256", required=True)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    kernel = Kernel(args.kernel_build, args.kernel_build_sha256)
    raw = args.validation.read_bytes()
    assert sha(raw) == args.validation_sha256
    prior = json.loads(raw, object_pairs_hook=unique)
    assert prior["status"] == "passed" and prior["kernel_build_sha256"] == args.kernel_build_sha256
    assert prior["library_sha256"] == kernel.record["library_sha256"]
    hepta = args.hepta_root.resolve(strict=True)
    assert subprocess.check_output(["git", "-C", str(hepta), "rev-parse", "HEAD"], text=True).strip() == REVISION
    assert not subprocess.check_output(["git", "-C", str(hepta), "status", "--porcelain"], text=True)
    observer = hepta / "tools/hia_selfhost_child.py"
    assert sha(observer.read_bytes()) == OBSERVER_SHA256
    output = args.output.resolve()
    assert not output.is_relative_to(Path(__file__).resolve().parents[3])
    assert not output.is_relative_to(kernel.directory)
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.experimental-elf-naming-observer.v1", "status": "running",
              "kernel_build_sha256": args.kernel_build_sha256, "validation_sha256": args.validation_sha256,
              "observer_sha256": OBSERVER_SHA256, "source_sha256": kernel.record["source_sha256"],
              "library_sha256": kernel.record["library_sha256"], "cases": [], "checks": 0,
              "production_integrated": False, "whole_host_exit": False}


    def invoke(label, source, capacity, workspace=0, witness=False):
        source_path, target_path = output / (label + ".input.bin"), output / (label + ".output.bin")
        request_path = output / (label + ".request.json")
        source_path.write_bytes(source)
        request = {"format": "linked-selfhost", "image": str(kernel.library),
                   "image_sha256": kernel.record["library_sha256"],
                   "source": str(source_path), "source_sha256": sha(source), "capacity": capacity,
                   "workspace_size": workspace, "workspace_fill": 0, "output": str(target_path)}
        request_path.write_text(json.dumps(request, sort_keys=True) + "\n")
        command = [sys.executable, "-I", "-S", "-B", str(observer), str(request_path)]
        started, observed = time.monotonic(), None
        with (output / (label + ".stdout")).open("xb") as stdout, (output / (label + ".stderr")).open("xb") as stderr:
            child = subprocess.Popen(command, cwd=output, stdout=stdout, stderr=stderr)
            try:
                while child.poll() is None and time.monotonic() - started < 20:
                    if witness and observed is None:
                        try:
                            text = Path(f"/proc/{child.pid}/limits").read_text()
                            if live_limits(text) == EXPECTED:
                                observed = text
                        except (FileNotFoundError, ProcessLookupError):
                            pass
                    time.sleep(0.001)
                if child.poll() is None:
                    child.kill()
                    child.wait()
                    raise RuntimeError("owned observer exceeded original 20 second wall limit")
                code = child.wait()
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
        if witness:
            assert observed is not None, "no live exact process-limit observation"
            (output / "observed-proc-limits.txt").write_text(observed)
        result = json.loads((output / (label + ".stdout")).read_bytes()) if code == 0 else None
        data = target_path.read_bytes() if target_path.exists() else None
        report["cases"].append({"name": label, "command": command, "pid": child.pid,
                                "returncode": code, "result": result,
                                "elapsed_seconds": time.monotonic() - started,
                                "request_sha256": sha(request_path.read_bytes()),
                                "input_sha256": sha(source), "capacity": capacity, "workspace": workspace,
                                "output_sha256": sha(data) if data is not None else None,
                                "observed_effective_limits": observed is not None})
        assert source_path.read_bytes() == source
        return code, result, data

    def returned(code, result, data, expected, capacity):
        assert code == 0 and result["status"] == "returned" and result["abi_status"] == 0
        wanted = len(expected) if isinstance(expected, bytes) else expected
        assert type(result["core_u32"]) is int and result["core_u32"] == wanted
        assert result["result_u64"] == wanted and result["source_unchanged"] is True
        if isinstance(expected, bytes):
            assert data == expected + b"\xA5" * (capacity - len(expected))
        else:
            assert data == b"\xA5" * capacity

    try:


        evidence = args.validation.resolve().parent
        source = (evidence / "maximum-packet.bin").read_bytes()
        expected = (evidence / "maximum-expected.o").read_bytes()
        assert len(source) == LIMIT
        assert sha(source) == prior["maximum_packet"]["input_sha256"]
        assert sha(expected) == prior["maximum_packet"]["output_sha256"]
        returned(*invoke("maximum", source, LIMIT, witness=True), expected, LIMIT)
        report["live_effective_limits"] = EXPECTED
        selected = next(row for row in prior["originals"] if row["profile"] == 2)
        label = "original-" + selected["label"]
        call = next(row for row in prior["calls"] if row["label"] == label)
        oracle = next(row for row in prior["oracle_commands"] if row["label"] == label)
        scalar = (evidence / call["evidence"] / "input.bin").read_bytes()
        scalar_expected = (evidence / oracle["evidence"] / "expected.o").read_bytes()
        assert sha(scalar) == call["input_sha256"] and sha(scalar_expected) == selected["output_sha256"]
        returned(*invoke("scalar", scalar, len(scalar_expected)), scalar_expected, len(scalar_expected))
        for label, wire, capacity, workspace, wanted in [
            ("invalid-version", b"\0" * 8 + source[8:], LIMIT, 0, INVALID),
            ("short-output", source, len(expected) - 1, 0, SHORT),
            ("nonempty-workspace", source, LIMIT, 1, INVALID),
        ]:
            returned(*invoke(label, wire, capacity, workspace), wanted, capacity)
        for label, wire, capacity in [
            ("input-over-limit", source + b"\0", LIMIT),
            ("output-over-limit", source, LIMIT + 1),
        ]:
            code, result, data = invoke(label, wire, capacity)
            assert code != 0 and result is None and data is None
        assert sha(observer.read_bytes()) == OBSERVER_SHA256
        assert sha(kernel.library.read_bytes()) == kernel.record["library_sha256"]
        report.update(status="passed", checks=len(report["cases"]), skipped=0)
        assert report["checks"] == 7
    except BaseException as error:
        report.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        report["validator_sha256"] = sha(Path(__file__).read_bytes())
        (output / "observer-validation.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": report["status"], "checks": report["checks"],
                      "report_sha256": sha((output / "observer-validation.json").read_bytes())}), flush=True)

if __name__ == "__main__":
    main()
