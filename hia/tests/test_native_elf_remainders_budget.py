"""Witness selected ELF construction/transforms under the unchanged official limits."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

from native_elf_naming_admission import admit, selected

HIA = Path(__file__).resolve().parents[1]
CAPACITY = 1 << 20
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
LIMITS = {
    "RLIMIT_CPU": (10, 10), "RLIMIT_AS": (256 << 20, 256 << 20),
    "RLIMIT_STACK": (8 << 20, 8 << 20), "RLIMIT_FSIZE": (16 << 20, 16 << 20),
    "RLIMIT_NOFILE": (32, 32), "RLIMIT_CORE": (0, 0),
}


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def effective(pid):
    return {name: resource.prlimit(pid, getattr(resource, name)) for name in LIMITS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    directory, report_path = args.artifacts.resolve(strict=True), args.report.resolve()
    require(not report_path.is_relative_to(HIA.parent) and not report_path.is_relative_to(directory),
            "budget evidence must be outside source and artifacts")
    evidence = report_path.with_suffix(".d")
    evidence.mkdir(parents=True, exist_ok=False)
    report = {"schema": "codex.hia.native-elf-remainders-budget-test.v1", "status": "running",
              "checks": 0, "cases": [], "skipped": 0, "whole_native_delivery_qualified": False}
    try:
        build = json.loads((directory / "build.json").read_bytes())
        require(selected(build), "budget witness requires selected native ELF naming")
        captured = admit(directory, build)
        selection = json.loads((directory / "native-elf-remainders/selection.json").read_bytes())
        observer = args.hepta_root.resolve(strict=True) / "tools/hia_selfhost_child.py"
        require(sha(observer.read_bytes()) == selection["observer_sha256"], "official observer differs")

        def invoke(kernel, label, source, capacity, workspace=0, witness=False):
            label = kernel + "-" + label
            image = directory / "native-elf-remainders" / kernel / "kernel.image.bin"
            require(sha(image.read_bytes()) == selection[kernel + "_image_sha256"], "kernel differs")
            source_path, output_path = evidence / (label + ".input.bin"), evidence / (label + ".output.bin")
            request_path = evidence / (label + ".request.json")
            source_path.write_bytes(source)
            request = {"format": "flat-x86-64", "image": str(image), "image_sha256": sha(image.read_bytes()),
                       "source": str(source_path), "source_sha256": sha(source), "capacity": capacity,
                       "workspace_size": workspace, "workspace_fill": 0, "output": str(output_path)}
            request_path.write_text(json.dumps(request, sort_keys=True) + "\n")
            command = [sys.executable, "-I", "-S", "-B", str(observer), str(request_path)]
            start, observed = time.monotonic(), None
            with (evidence / (label + ".stdout")).open("xb") as stdout, (evidence / (label + ".stderr")).open("xb") as stderr:
                child = subprocess.Popen(command, cwd=evidence, stdout=stdout, stderr=stderr)
                try:
                    while child.poll() is None and time.monotonic() - start < 20:
                        if witness and observed is None:
                            try:
                                actual = effective(child.pid)
                                if actual == LIMITS:
                                    observed = actual
                            except ProcessLookupError:
                                pass
                        else:
                            time.sleep(0.001)
                    if child.poll() is None:
                        child.kill()
                        child.wait()
                        raise RuntimeError("owned official observer exceeded original wall budget")
                    code = child.wait()
                finally:
                    if child.poll() is None:
                        child.kill()
                        child.wait()
            require(not witness or observed == LIMITS, "no live exact effective resource limits witness")
            result = json.loads((evidence / (label + ".stdout")).read_bytes()) if code == 0 else None
            output = output_path.read_bytes() if output_path.exists() else None
            require(source_path.read_bytes() == source, "observer changed source")
            report["cases"].append({"name": label, "command": command, "pid": child.pid, "returncode": code,
                                    "request_sha256": sha(request_path.read_bytes()), "result": result,
                                    "output_sha256": sha(output) if output is not None else None,
                                    "elapsed_seconds": time.monotonic() - start,
                                    "observed_effective_limits": observed})
            return code, result, output

        oracle = evidence / "oracle"
        oracle.mkdir()
        fd_input = directory / "fd_transfer.adapter.raw.o"
        launcher_input = oracle / "budget.o"
        assembly = HIA / "native_producer_budget.S"
        command = ["as", "--64", str(assembly), "-o", str(launcher_input)]
        subprocess.run(command, check=True, capture_output=True, timeout=20)
        report["oracle_commands"] = [command]
        fd_oracle = oracle / "fd-original.o"
        command = ["/usr/bin/as", "--64", str(HIA / "fd_transfer_syscalls.S"), "-o", str(fd_oracle)]
        subprocess.run(command, check=True, capture_output=True, timeout=20)
        report["oracle_commands"].append(command)
        require(fd_input.read_bytes() == fd_oracle.read_bytes(),
                "actual native FD object differs from the fresh GNU oracle")
        fd_sync_oracle = oracle / "fd-sync-original.o"
        command = ["/usr/bin/as", "--64", str(HIA / "fd_sync_syscalls.S"), "-o", str(fd_sync_oracle)]
        subprocess.run(command, check=True, capture_output=True, timeout=20)
        report["oracle_commands"].append(command)
        require((directory / "fd_sync.adapter.raw.o").read_bytes() == fd_sync_oracle.read_bytes()
                and (directory / "fd_sync.adapter.o").read_bytes() == fd_sync_oracle.read_bytes(),
                "actual native FD sync objects differ from the fresh GNU oracle")
        fd_request = oracle / "fd-profile.bin"
        fd_request.write_bytes(b"\x01" + bytes(15))
        budget_request = oracle / "budget-profile.bin"
        budget_request.write_bytes(b"\x01" + bytes(15))
        for kernel, source_path, options, expected_size in (
            ("budget_object", budget_request, None, 960),
            ("fd_object", fd_request, None, 1168),
            ("fd_sync_object", fd_request, None, 944),
            ("fd_rename", fd_input, ["--redefine-sym=hia_fd_transfer_v1=codex_hia_fd_transfer",
             "--redefine-sym=hia_fd_transfer_policy_v1=codex_hia_fd_transfer_policy_v1"], 1176),
            ("launcher_text", launcher_input, ["-O", "binary", "--only-section=.text"], 244),
        ):
            target = ({"budget_object": launcher_input, "fd_object": fd_oracle,
                       "fd_sync_object": fd_sync_oracle}[kernel]
                      if options is None else oracle / (kernel + ".expected"))
            if options is not None:
                command = ["/usr/bin/objcopy", *options, str(source_path), str(target)]
                subprocess.run(command, check=True, capture_output=True, timeout=20)
                report["oracle_commands"].append(command)
            source, expected = source_path.read_bytes(), target.read_bytes()
            require(len(expected) == expected_size, "independent GNU oracle output extent differs")
            for label, data, capacity, workspace, result_size, witness in (
                ("production-capacity", source, expected_size + 23, 0, expected_size, False),
                ("maximum-capacity", source, CAPACITY, 0, expected_size, True),
                ("short-output", source, expected_size - 1, 0, SHORT, False),
                ("invalid-metadata", b"\0" + source[1:], expected_size + 23, 0, INVALID, False),
                ("nonempty-workspace", source, expected_size + 23, 1, INVALID, False),
            ):
                code, result, output = invoke(kernel, label, data, capacity, workspace, witness)
                require(code == 0 and result["status"] == "returned" and result["abi_status"] == 0 and
                        type(result["core_u32"]) is int and result["core_u32"] == result["result_u64"] == result_size and
                        result["source_unchanged"] is True and result["limits"]["core_dumpable"] is False,
                        "official observer native result differs: " + kernel + "/" + label)
                prefix = expected if result_size == expected_size else b""
                require(output == prefix + b"\xa5" * (capacity - len(prefix)), "result bytes/guard differ")
                report["checks"] += 1
            for label, data, capacity in (
                ("original-input-budget", source + bytes(CAPACITY + 1 - len(source)), expected_size + 23),
                ("original-output-budget", source, CAPACITY + 1),
            ):
                code, result, output = invoke(kernel, label, data, capacity)
                require(code != 0 and result is None and output is None, "official observer admitted expanded budget")
                report["checks"] += 1

        report["oracle_sha256"] = sha(Path("/usr/bin/objcopy").read_bytes())
        report["assembler_sha256"] = sha(Path("/usr/bin/as").read_bytes())
        if build["build_mode"] == "native-selfhost-source-bundle-v1":
            producer = directory / "native-producer"
            require((producer / "budget.o").read_bytes() == launcher_input.read_bytes(),
                    "fresh GNU launcher oracle differs from the actual native startup object")
            batch_roots = [producer]
            if "native_producer_batch_schema" in build:
                from native_source_batches import NATIVE_SCHEMA, admit as admit_batches
                from native_source_batches import batch_directory, expected_names
                receipt_raw = (producer / "producer-receipt.json").read_bytes()
                require(sha(receipt_raw) == build["native_producer_receipt_sha256"],
                        "complete source batch receipt differs")
                receipt = json.loads(receipt_raw)
                require(receipt["schema"] == build["native_producer_batch_schema"] == NATIVE_SCHEMA,
                        "selected complete source batch schema differs")
                admitted = admit_batches(producer, receipt, compiler_sha256=build["compiler_sha256"],
                                         source_root=HIA, names=expected_names(build))
                captured.update(admitted["inputs"])
                batch_roots = [producer / batch_directory(index) for index in range(receipt["batch_count"])]
            replay_started = time.monotonic()
            replay_deadline = replay_started + 20
            initial_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
            initial_cpu = initial_usage.ru_utime + initial_usage.ru_stime
            report["producer_replays"] = []
            for batch_index, producer in enumerate(batch_roots):
                usage = resource.getrusage(resource.RUSAGE_CHILDREN)
                consumed = usage.ru_utime + usage.ru_stime - initial_cpu
                require(0 <= consumed <= LIMITS["RLIMIT_CPU"][0] and time.monotonic() < replay_deadline,
                        "complete producer replay exceeded its original cumulative budget")
                image = (producer / "execution.elf").read_bytes()
                wire = (producer / "sources.hiapack").read_bytes()
                expected = (producer / "result.hiapack").read_bytes()
                fd = os.memfd_create("codex-hia-launcher-budget-witness", os.MFD_ALLOW_SEALING)
                try:
                    with os.fdopen(os.dup(fd), "wb") as stream:
                        stream.write(image)
                    os.fchmod(fd, 0o500)
                    fcntl.fcntl(fd, fcntl.F_ADD_SEALS, 15)
                    require(fcntl.fcntl(fd, fcntl.F_GET_SEALS) == 15 and os.pread(fd, len(image) + 1, 0) == image,
                            "budget witness executable custody differs")
                    command = ["/proc/self/fd/" + str(fd), "build"]
                    start, observed = time.monotonic(), None
                    child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                             stderr=subprocess.PIPE, cwd=evidence, env={"PATH": ""}, pass_fds=(fd,))
                    try:
                        while child.poll() is None and time.monotonic() - start < 2 and time.monotonic() < replay_deadline:
                            try:
                                actual = effective(child.pid)
                                if actual == LIMITS:
                                    observed = actual
                                    break
                            except ProcessLookupError:
                                pass
                        require(observed == LIMITS, "no live launcher effective resource limits witness")
                        stdout, stderr = child.communicate(wire, timeout=max(0.001, replay_deadline - time.monotonic()))
                        require(child.returncode == 0 and not stderr and stdout == expected,
                                "actual sealed producer replay differs under original launcher limits")
                    finally:
                        if child.poll() is None:
                            child.kill()
                            child.communicate()
                    result_name = ("producer-result.hiapack" if len(batch_roots) == 1 else
                                   f"producer-batch-{batch_index:06d}-result.hiapack")
                    (evidence / result_name).write_bytes(stdout)
                    replay = {
                        "command": command, "pid": child.pid, "returncode": child.returncode,
                        "elapsed_seconds": time.monotonic() - start, "environment": {"PATH": ""},
                        "seals": 15, "execution_image_sha256": sha(image), "source_package_sha256": sha(wire),
                        "result_sha256": sha(stdout), "observed_effective_limits": observed,
                        "nondumpability_evidence": "admitted source-bound launcher and prior actual prctl trace",
                    }
                    report["producer_replays"].append(replay)
                    report["checks"] += 1
                finally:
                    os.close(fd)
                usage = resource.getrusage(resource.RUSAGE_CHILDREN)
                consumed = usage.ru_utime + usage.ru_stime - initial_cpu
                require(0 <= consumed <= LIMITS["RLIMIT_CPU"][0] and time.monotonic() <= replay_deadline,
                        "complete producer replay exceeded its original cumulative budget")
            if len(batch_roots) == 1:
                report["producer_replay"] = report["producer_replays"][0]
            else:
                report["producer_batch_replay"] = {
                    "schema": receipt["schema"], "batch_count": len(batch_roots),
                    "module_count": receipt["module_count"],
                    "cumulative_cpu_seconds": consumed,
                    "cumulative_wall_seconds": time.monotonic() - replay_started,
                    "cpu_limit_seconds": LIMITS["RLIMIT_CPU"][0], "wall_limit_seconds": 20,
                }
        for path, digest in captured.items():
            require(sha(path.read_bytes()) == digest, "admitted native ELF custody changed")
        require(sha(observer.read_bytes()) == selection["observer_sha256"], "official observer changed")
        report.update(status="passed", observer_calls=len(report["cases"]),
                      returned_native_calls=sum(row["returncode"] == 0 for row in report["cases"]),
                      observed_limit_source="parent resource.prlimit of the actual live owned child",
                      nondumpability_evidence="unchanged official observer receipt and source hash",
                      observer_sha256=selection["observer_sha256"],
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
