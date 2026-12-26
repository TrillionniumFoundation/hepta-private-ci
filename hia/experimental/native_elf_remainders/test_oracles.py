"""Independent GNU oracle generator and isolated native remainder qualification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
OBJCOPY_SHA256 = "e3e1108f4e3bfed8a93aa49773fa5f73ef2caceb0df2e2ea50e12946d8450c87"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kernel-dir", type=Path, required=True, action="append")
    p.add_argument("--oracle-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    objcopy = Path("/usr/bin/objcopy").resolve(strict=True)
    if sha(objcopy.read_bytes()) != OBJCOPY_SHA256:
        p.error("the frozen GNU objcopy oracle changed")
    oracle_raw = (args.oracle_dir / "oracle.json").read_bytes()
    oracle = json.loads(oracle_raw)
    profiles = {}
    for profile in oracle["rows"]:
        label = profile["label"]
        source = (args.oracle_dir / (label + ".input.o")).read_bytes()
        frozen = (args.oracle_dir / (label + ".reference")).read_bytes()
        if sha(source) != profile["source_sha256"] or sha(frozen) != profile["reference_sha256"]:
            raise ValueError("frozen original input/output hash mismatch")
        name = "fd_rename" if label == "fd-adapter" else "launcher_text"
        d = output / name
        d.mkdir()
        (d / "original.o").write_bytes(source)
        rows = []
        offsets = [None] + [offset for offset in range(64, 371 if name == "fd_rename" else 308)
                            if not (name == "fd_rename" and 202 <= offset < 207)]
        for offset in offsets:
            case = "original" if offset is None else "text-" + str(offset - 64)
            raw = bytearray(source)
            if offset is not None:
                raw[offset] ^= 0x81
            src = d / (case + ".input.o")
            dst = d / (case + ".expected")
            src.write_bytes(raw)
            command = ([str(objcopy), "--redefine-sym=hia_fd_transfer_v1=codex_hia_fd_transfer",
                        "--redefine-sym=hia_fd_transfer_policy_v1=codex_hia_fd_transfer_policy_v1"]
                       if name == "fd_rename" else [str(objcopy), "-O", "binary", "-j", ".text"])
            command += [str(src), str(dst)]
            r = subprocess.run(command, check=True, capture_output=True, timeout=20)
            expected = dst.read_bytes()
            if offset is None and expected != frozen:
                raise AssertionError("fresh GNU oracle differs from frozen build")
            rows.append({"case": case, "input": src.name, "expected": dst.name,
                         "input_sha256": sha(raw), "expected_sha256": sha(expected),
                         "command": command, "exit_code": r.returncode})
        profiles[name] = {"input_bytes": len(source), "output_bytes": len(frozen), "cases": rows}
    fixture = {"schema": "codex.hia.elf-remainders-gnu-oracles.v1",
               "oracle_sha256": sha(oracle_raw), "objcopy_path": str(objcopy),
               "objcopy_sha256": sha(objcopy.read_bytes()), "profiles": profiles}
    (output / "oracles.json").write_text(json.dumps(fixture, indent=2, sort_keys=True) + "\n")
    steps = []
    for index, kernel_dir in enumerate(args.kernel_dir):
        for name in profiles:
            report = output / ("native-" + str(index) + "-" + name + ".json")
            command = [sys.executable, "-B", str(HERE / "test_native.py"),
                       "--kernel", str(kernel_dir.resolve() / (name + ".so")),
                       "--name", name, "--fixtures", str(output), "--report", str(report)]
            env = dict(os.environ)
            env["PATH"] = ""
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            started = time.monotonic()
            with report.with_suffix(".stdout").open("wb") as stdout, report.with_suffix(".stderr").open("wb") as stderr:
                result = subprocess.run(command, env=env, stdout=stdout, stderr=stderr, timeout=20)
            row = {"argv": command, "exit_code": result.returncode,
                   "elapsed_seconds": time.monotonic() - started, "empty_path": True}
            steps.append(row)
            if result.returncode:
                raise RuntimeError("isolated qualification failed: " + str(report))
            actual = json.loads(report.read_text())
            if actual["status"] != "passed" or not actual["native_calls"]:
                raise RuntimeError("qualification did not complete native calls")
    if sha(objcopy.read_bytes()) != OBJCOPY_SHA256 or (args.oracle_dir / "oracle.json").read_bytes() != oracle_raw:
        raise ValueError("oracle source or executable changed")
    summary = {"schema": "codex.hia.elf-remainders-qualification.v1", "status": "passed",
               "profiles": {name: len(row["cases"]) for name, row in profiles.items()},
               "oracle_commands": sum(len(row["cases"]) for row in profiles.values()), "steps": steps,
               "native_calls": sum(json.loads(Path(row["argv"][-1]).read_text())["native_calls"] for row in steps)}
    (output / "qualification.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
