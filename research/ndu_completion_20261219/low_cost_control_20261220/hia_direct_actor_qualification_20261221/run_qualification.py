"""One frozen hosted-direct qualification; no trained model is read."""
import argparse
import datetime
import hashlib
import json
import os
import platform
import signal
import subprocess
import sys
sys.dont_write_bytecode = True
import time
import traceback
from pathlib import Path
from kernel_spec import EXPORT, PROBE, EXTENT, LOW, HIGH, WEIGHTS, BIASES, program
from native_worker import PROBES

HEPTA_COMMIT = "a2bc7dd6d479ca667098b83bc4c9fcce87e92580"
LINKER_SHA = "d2766988b6a1b1d1518cdc09242e726d1f24e151e16410ada3092b11ffd9081b"
HEPTA_FILES = {
    "pyproject.toml": "97b48ef4d10f96bab48f1149d8f4093e4080c4bfb9cb361a9e4951bbbf54eb0e",
    "hepta/hia_core_api.py": "8ed677411a57203ae5bc6d65d68d5cb78bec72cb7c2f2bf7328e2e6db8c4d5a1",
    "hepta/hia_program.py": "45a0ede7d466d1459b38e40d7dd6366a70021f83b68bce16ec8e2afb48d2e13d",
    "hepta/hia_program_native.py": "5bac6e889e87b82a1b5169908357e4fe582b3bdd76e8cae0f6bde70db3211066",
    "hepta/hia_native_byte_abi.py": "65393efd9d0fee950b45e06976f07c917e77843ad6ba151e39f20c763e54be39",
    "hepta/hia_opcodes.py": "89b65445d62f2b2c1476a8b70bb7dddf432aedba9bc021793c66cdcb5e705a75",
}
INPUTS = ("kernel_spec.py", "native_worker.py", "run_qualification.py", "PROTOCOL.md")


def identity(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def own_sources():
    return {name: identity(Path(__file__).with_name(name)) for name in (*INPUTS, "SOURCE_FREEZE.json")}


def source_snapshot(root):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()
    state = {"head": git("rev-parse", "HEAD"), "tree": git("rev-parse", "HEAD^{tree}"),
             "git_status": git("status", "--porcelain", "--untracked-files=all"),
             "files": {name: identity(root / name) for name in HEPTA_FILES}}
    return state


def native_call(command, output, tag, expected_code):
    started = time.monotonic()
    with (output / (tag + ".stdout.log")).open("xb") as stdout, (output / (tag + ".stderr.log")).open("xb") as stderr:
        try:
            result = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=20, start_new_session=True)
            code, timed_out = result.returncode, False
        except subprocess.TimeoutExpired:
            code, timed_out = None, True
    receipt = {"command": command, "exit_code": code, "expected_exit_code": expected_code,
               "timed_out": timed_out, "elapsed_seconds": time.monotonic() - started,
               "streams": {n: identity(output / (tag + "." + n + ".log")) for n in ("stdout", "stderr")}}
    dump(output / (tag + ".receipt.json"), receipt)
    assert not timed_out and code == expected_code, receipt
    return receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--linker", type=Path, default=Path("/usr/bin/x86_64-linux-gnu-ld.bfd"))
    args = parser.parse_args()
    source, output, linker = args.hepta_source.resolve(), args.output.resolve(), args.linker.resolve()
    if output == source or source in output.parents:
        raise ValueError("qualification output must be outside the fixed source checkout")
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    record = {"schema": "hepta.ndu.integer-actor-qualification.v1", "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "command": sys.argv, "automatic_retry": False, "trained_model_read": False,
              "hosted_direct_backend": True, "selfhost_compilation": False}
    code = 1
    try:
        if sys.flags.optimize:
            raise RuntimeError("qualification requires enabled Python assertions")
        record["source_before"] = own_sources()
        freeze = json.loads(Path(__file__).with_name("SOURCE_FREEZE.json").read_text())
        assert freeze["files"] == {name: record["source_before"][name] for name in INPUTS}
        for name in (*INPUTS, "SOURCE_FREEZE.json"):
            (output / name).write_bytes(Path(__file__).with_name(name).read_bytes())
        assert sys.version_info[:3] == (3, 12, 16)
        assert sys.platform == "linux" and platform.machine().lower() in {"x86_64", "amd64"} and sys.byteorder == "little"
        assert not [key for key in os.environ if key.startswith("HEPTA_HIA_")], "unexpected helper selection; unchanged and refused"
        record["python"] = {"version": sys.version, "executable": str(Path(sys.executable).resolve()),
                            "identity": identity(Path(sys.executable).resolve())}
        record["linker"] = {"path": str(linker), **identity(linker)}
        assert record["linker"]["sha256"] == LINKER_SHA
        version = subprocess.run([str(linker), "--version"], capture_output=True, text=True, timeout=5)
        record["linker"].update(version_stdout=version.stdout, version_stderr=version.stderr, version_exit_code=version.returncode)
        assert version.returncode == 0 and "GNU ld" in version.stdout and "2.44" in version.stdout
        record["hepta_before"] = source_snapshot(source)
        assert record["hepta_before"]["head"] == HEPTA_COMMIT and not record["hepta_before"]["git_status"]
        assert all(record["hepta_before"]["files"][name]["sha256"] == digest for name, digest in HEPTA_FILES.items())
        record["absolute_accumulator_bounds"] = [abs(b) + sum(abs(w) * max(abs(LOW), abs(HIGH)) for w in row)
                                                 for row, b in zip(WEIGHTS, BIASES)]
        dump(output / "START.json", record)
        sys.path.insert(0, str(source))
        from hepta import hia_core_api
        assert Path(hia_core_api.__file__).resolve() == source / "hepta/hia_core_api.py"
        document = program()
        dump(output / "program.core.json", document)
        receipts = []
        for kind, suffix in (("object", "o"), ("shared", "so")):
            commands = []
            stage_start = time.monotonic()
            try:
                build = hia_core_api.build_core(document, output / ("actor." + suffix), backend="native",
                    kind=kind, linker=str(linker), foreign_buffer_exports=((EXPORT, EXTENT),), command_log=commands)
            finally:
                dump(output / (kind + ".commands.json"), commands)
                dump(output / (kind + ".elapsed.json"), {"seconds": time.monotonic() - stage_start})
            dump(output / (kind + ".receipt.json"), build)
            assert build["ok"] and build["claims"]["direct_machine_code"] and not build["claims"]["self_hosted"]
            assert set(build["exports"]) == {EXPORT, PROBE}
            assert not any("llvm" in name.lower() for name in sys.modules)
            receipts.append(build)
        object_id, library_id = identity(output / "actor.o"), identity(output / "actor.so")
        assert all(receipt["object_sha256"] == object_id["sha256"] for receipt in receipts)
        assert receipts[0]["artifact_sha256"] == object_id["sha256"]
        assert receipts[1]["artifact_sha256"] == library_id["sha256"]
        record["artifacts"] = {"object": object_id, "shared": library_id}
        worker = Path(__file__).with_name("native_worker.py").resolve()
        command = [sys.executable, "-B", str(worker), "--library", str(output / "actor.so"),
                   "--sha256", library_id["sha256"]]
        record["matrix"] = native_call(command + ["--cases", str(output / "cases.jsonl")], output, "matrix", 0)
        cases = [json.loads(line) for line in (output / "cases.jsonl").read_text().splitlines()]
        assert len(cases) == 425 and sum(case["expected_status"] == 0 for case in cases) == 399
        record["probes"] = [native_call(command + ["--probe", str(i)], output, f"probe_{i:02d}",
                                        0 if i < 8 else -signal.SIGABRT) for i in range(len(PROBES))]
        assert len(PROBES) == 12
        record["counts"] = {"builds": 2, "worker_processes": 13, "byte_calls": 425,
                            "successful_byte_calls": 399, "refused_byte_calls": 26,
                            "normal_scalar_calls": 8, "expected_overflow_aborts": 4, "native_calls": 437}
        assert identity(output / "actor.o") == object_id and identity(output / "actor.so") == library_id
        code = 0
    except Exception:
        record["failure"] = traceback.format_exc()
        print(record["failure"], file=sys.stderr, flush=True)
    for label, read in (("source_after", own_sources), ("hepta_after", lambda: source_snapshot(source)),
                        ("linker_after", lambda: identity(linker))):
        try:
            record[label] = read()
        except Exception:
            record[label] = {"read_failure": traceback.format_exc()}
            code = 1
    try:
        assert record["source_after"] == record["source_before"]
        assert record["hepta_after"] == record["hepta_before"]
        assert record["linker_after"]["sha256"] == LINKER_SHA
    except Exception:
        record["final_identity_failure"] = traceback.format_exc()
        print(record["final_identity_failure"], file=sys.stderr, flush=True)
        code = 1
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic() - started,
                  ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(output / "RESULT.json", record)
    print(json.dumps({"passed": code == 0, "exit_code": code, "counts": record.get("counts")}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
