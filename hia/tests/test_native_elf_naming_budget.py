"""Witness the unchanged pinned ELF naming observer limits in its own live process."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import time

from native_elf_naming_admission import admit, selected

ROOT = Path(__file__).resolve().parents[1]
CAPACITY = 1 << 20
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
EXPECTED = {
    "Max cpu time": (10, 10), "Max address space": (256 << 20, 256 << 20),
    "Max stack size": (8 << 20, 8 << 20), "Max file size": (16 << 20, 16 << 20),
    "Max open files": (32, 32), "Max core file size": (0, 0),
}


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def limits(raw):
    rows = {}
    for line in raw.splitlines()[1:]:
        parts = re.split(r"\s{2,}", line.strip())
        if len(parts) >= 3 and parts[0] in EXPECTED and parts[1].isdigit() and parts[2].isdigit():
            rows[parts[0]] = (int(parts[1]), int(parts[2]))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    directory = args.artifacts.resolve(strict=True)
    report_path = args.report.resolve()
    require(not report_path.is_relative_to(ROOT.parent) and not report_path.is_relative_to(directory),
            "budget evidence must be outside source and artifact directories")
    evidence = report_path.with_suffix(".d")
    evidence.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.native-elf-naming-observer-budget-test.v1",
              "status": "running", "checks": 0, "cases": [], "skipped": 0,
              "whole_native_delivery_qualified": False}
    try:
        build = json.loads((directory / "build.json").read_bytes())
        require(selected(build), "budget witness requires the selected native ELF naming build")
        captured = admit(directory, build)
        selection = json.loads((directory / "native-elf-naming/selection.json").read_bytes())
        observer = args.hepta_root.resolve(strict=True) / "tools/hia_selfhost_child.py"
        require(sha(observer.read_bytes()) == selection["observer_sha256"], "official observer bytes differ")
        image = directory / "native-elf-naming/kernel.so"
        require(sha(image.read_bytes()) == selection["kernel_library_sha256"], "selected kernel differs")
        sys.path.insert(0, str(ROOT / "experimental/native_elf_naming"))
        from fixtures import source_object
        from naming import packet as encode_packet
        symbol = b"codex_hia_a00000"
        obj = source_object(b"\x90" * (CAPACITY - 625) + b"\xc3", 1)
        packet = encode_packet(obj, symbol, 1)
        require(len(packet) == CAPACITY, "maximum naming packet fixture extent differs")

        def invoke(label, source, capacity, workspace=0, witness=False):
            source_path, output_path = evidence / (label + ".input.bin"), evidence / (label + ".output.bin")
            request_path = evidence / (label + ".request.json")
            source_path.write_bytes(source)
            request = {"format": "linked-selfhost", "image": str(image), "image_sha256": sha(image.read_bytes()),
                       "source": str(source_path), "source_sha256": sha(source), "capacity": capacity,
                       "workspace_size": workspace, "workspace_fill": 0, "output": str(output_path)}
            request_path.write_text(json.dumps(request, sort_keys=True) + "\n")
            command = [sys.executable, "-I", "-S", "-B", str(observer), str(request_path)]
            start = time.monotonic()
            observed = None
            with (evidence / (label + ".stdout")).open("xb") as stdout, (evidence / (label + ".stderr")).open("xb") as stderr:
                child = subprocess.Popen(command, cwd=evidence, stdout=stdout, stderr=stderr)
                try:
                    while child.poll() is None and time.monotonic() - start < 20:
                        if witness and observed is None:
                            try:
                                raw = Path(f"/proc/{child.pid}/limits").read_text()
                                if limits(raw) == EXPECTED:
                                    observed = raw
                            except (FileNotFoundError, ProcessLookupError):
                                pass
                        time.sleep(0.001)
                    if child.poll() is None:
                        child.kill()
                        child.wait()
                        raise RuntimeError("owned official observer exceeded its original wall budget")
                    returncode = child.wait()
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.wait()
            if witness:
                require(observed is not None, "no live exact effective resource limits observation")
                (evidence / "observed-proc-limits.txt").write_text(observed)
            data = (evidence / (label + ".stdout")).read_bytes()
            result = json.loads(data) if returncode == 0 else None
            output = output_path.read_bytes() if output_path.exists() else None
            report["cases"].append({"name": label, "command": command, "pid": child.pid,
                                    "returncode": returncode, "elapsed_seconds": time.monotonic() - start,
                                    "request_sha256": sha(request_path.read_bytes()),
                                    "input_sha256": sha(source), "result": result,
                                    "output_sha256": sha(output) if output is not None else None,
                                    "observed_effective_limits": observed is not None})
            require(source_path.read_bytes() == source, "observer changed captured source")
            return returncode, result, output

        code, result, output = invoke("maximum-production-capacity", packet, CAPACITY, witness=True)
        require(code == 0 and result["status"] == "returned" and result["abi_status"] == 0 and
                type(result["core_u32"]) is int and 8 <= result["core_u32"] <= CAPACITY and
                result["result_u64"] == result["core_u32"] and result["source_unchanged"] is True,
                "original observer did not return the valid maximum packet")
        count = result["core_u32"]
        require(output[count:] == b"\xa5" * (CAPACITY - count), "native ELF naming changed its output guard")
        oracle = evidence / "oracle"; oracle.mkdir()
        def reference(label, raw, name, scalar):
            source, target = oracle / (label + ".o"), oracle / (label + ".named.o")
            source.write_bytes(raw)
            command = ["/usr/bin/objcopy", *(["--remove-section=.rela.text"] if scalar else []),
                       "--redefine-sym=f0=" + name, str(source), str(target)]
            subprocess.run(command, check=True, capture_output=True, timeout=20)
            report.setdefault("oracle_commands", []).append(command)
            return target.read_bytes()
        require(output[:count] == reference("maximum", obj, symbol.decode("ascii"), False),
                "maximum naming bytes differ from GNU objcopy oracle")
        report["checks"] += 2
        report["oracle_sha256"] = sha(Path("/usr/bin/objcopy").read_bytes())
        report["observed_effective_limits"] = EXPECTED
        scalar = next(name for name in build["toolchain"]["modules"]
                      if build["toolchain"].get("entry_profiles", {}).get(name) == "u64-pair-to-u64-v1")
        raw = (directory / (scalar + ".o")).read_bytes()
        name = "codex_hia_" + scalar
        scalar_packet = encode_packet(raw, name.encode("ascii"), 2)
        expected_scalar = reference("scalar", raw, name, True)
        code, result, output = invoke("actual-scalar-normalization", scalar_packet, len(scalar_packet))
        require(code == 0 and result["status"] == "returned" and result["abi_status"] == 0 and
                type(result["core_u32"]) is int and result["core_u32"] == result["result_u64"] == len(expected_scalar) and
                output == expected_scalar + b"\xa5" * (len(scalar_packet) - len(expected_scalar)) and
                result["source_unchanged"] is True, "actual scalar normalization differs")
        require(expected_scalar == (directory / (scalar + ".namespaced.o")).read_bytes(),
                "scalar production bytes differ from independent GNU oracle")
        report["checks"] += 2
        for label, data, capacity, workspace, expected in [
            ("invalid-version", b"\0" * 8 + packet[8:], CAPACITY, 0, INVALID),
            ("short-output", packet, count - 1, 0, SHORT),
            ("nonempty-workspace", packet, CAPACITY, 1, INVALID),
        ]:
            code, result, output = invoke(label, data, capacity, workspace)
            require(code == 0 and result["status"] == "returned" and result["abi_status"] == 0 and
                    result["core_u32"] == result["result_u64"] == expected and
                    result["source_unchanged"] is True and output == b"\xa5" * capacity,
                    "native rejection changed bytes or error status: " + label)
            report["checks"] += 1
        for label, data, capacity in [
            ("original-output-budget", packet, CAPACITY + 1),
            ("original-input-budget", packet + b"\0" * (CAPACITY + 1 - len(packet)), CAPACITY),
        ]:
            code, result, output = invoke(label, data, capacity)
            require(code != 0 and result is None and output is None, "official observer admitted an expanded budget")
            report["checks"] += 1
        for path, digest in captured.items():
            require(sha(path.read_bytes()) == digest, "admitted ELF naming custody changed")
        require(sha(observer.read_bytes()) == selection["observer_sha256"], "official observer changed")
        report.update(status="passed", observer_calls=len(report["cases"]),
                      returned_native_calls=sum(row["returncode"] == 0 for row in report["cases"]),
                      observer_sha256=selection["observer_sha256"],
                      kernel_library_sha256=selection["kernel_library_sha256"],
                      build_report_sha256=sha((directory / "build.json").read_bytes()),
                      source_sha256=sha(Path(__file__).read_bytes()))
    except BaseException as error:
        report.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": report["status"], "checks": report["checks"], "report": str(report_path)}))


if __name__ == "__main__":
    main()
