"""Finite real-service qualification on an isolated state; never product adoption."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import consumer as c

CORE = "735b77d8b9fb143c9866c34520674eedab8b6e2f6fd17bc23ad8c9f4f77d976b"
REVISION = "5d680b82367d77337b17fabf0f61dec6d2edb057"
MIN, MAX, ONE = -(1 << 63), (1 << 63) - 1, 1 << 32
CASES = [[ONE, ONE, ONE, ONE, MIN, MAX], [MIN, ONE, ONE, ONE, MIN, MAX],
         [MAX, ONE, ONE, ONE, MIN, MAX], [-1, 1, ONE, ONE, MIN, MAX],
         [3, ONE // 2, ONE + ONE // 2, ONE, MIN, MAX],
         [2 * ONE, ONE, ONE, ONE, -ONE, ONE],
         [MAX, MAX, 0, 0, MIN, MAX], [MIN, -ONE, ONE, ONE, MIN, MAX]]


def oracle(args):
    value, modulator, eta, scale, low, high = args
    for factor in (modulator, eta, scale):
        product = value * factor
        value = (abs(product) // ONE) * (-1 if product < 0 else 1)
        if not MIN <= value <= MAX:
            return {"status": "trapped"}
    return {"status": "returned", "values": [min(high, max(low, value))]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installation-root", required=True, type=Path)
    parser.add_argument("--core", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    root, out = args.installation_root.resolve(), args.out.absolute()
    out.mkdir(mode=0o700, exist_ok=False)
    report = {"schema": "hepta.q32.private-consumer-qualification.v1", "passed": False,
              "scope": "isolated finite real-service activation and consumption; no production integration or learning claim"}
    started, service = time.monotonic_ns(), None
    try:
        actual = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        c.require(actual == REVISION, "isolated source revision differs")
        clean_before = subprocess.check_output(["git", "-C", str(root), "status", "--porcelain=v1", "--untracked-files=all"], text=True)
        c.require(clean_before == "", "isolated source checkout is not clean")
        raw = args.core.read_bytes()
        c.require(c.digest(raw) == CORE, "Core bytes differ")
        sys.path.insert(0, str(root))
        from hepta.hia_agent_contract import installation_manifest
        from hepta.hia_agent_service import HIAAgentService
        from hepta.hia_agent_store import AgentRejected
        from tools.hia_agent_native_qualification import Session, ToolClient
        identities = installation_manifest()
        report.update(revision=actual, installation=identities, core_sha256=CORE, python=sys.version,
                      consumer_sha256=c.digest(Path(c.__file__).read_bytes()))
        for name in ("state", "journal"):
            (out / name).mkdir(mode=0o700)
        service = HIAAgentService(out / "state")
        def journal(record):
            with (out / "SERVICE_EVENTS.jsonl").open("ab") as stream:
                stream.write(c.wire(record) + b"\n")
                stream.flush()
                os.fsync(stream.fileno())
        client = ToolClient(service.call, validate=False, journal=journal)
        session = Session(client, prefix="hepta-cell-q32/3aaa/activation-v1")
        workload = {"schema": "hepta.hia.agent.workload.v1", "warmup_iterations": 0, "repetitions": 1,
                    "cases": [{"function": c.FUNCTION, "arguments": case, "expected": oracle(case)} for case in CASES]}
        (out / "WORKLOAD.json").write_bytes(c.wire(workload) + b"\n")
        session.freeze(workload, budget={"max_candidates": 2, "max_total_wall_ms": 90000,
                                        "max_native_wall_ms": 20000})
        candidate = session.import_program(raw.decode())
        core_check = session.verify(candidate)
        build = session.emit(candidate, receipts=[core_check["verification_receipt"]])
        report["build"] = build
        c.require(build["native_artifact"]["sha256"] == c.IMAGE, "new build is not the previously qualified image")
        encoded = session.encoding(candidate, build)
        receipts = [core_check["verification_receipt"], encoded["verification_receipt"]]
        evaluated = session.evaluate(build, build, receipts=receipts)
        report["evaluation"] = evaluated
        c.require(evaluated["planned_workload_complete"], "finite service workload did not complete")
        slot = "hepta-cell-q32/3aaa/isolated-consumer-v1"
        adopted = client.result("hia_adopt", session.arguments(target_slot=slot,
            expected_current={"generation": "0", "epoch": "0"}, candidate_artifact=build["native_artifact"],
            evaluation_receipt=evaluated["evaluation_receipt"], verification_receipts=receipts))
        report["activation"] = adopted
        config = {"schema": c.CONFIG, "enabled": True, "installation_root": str(root),
            "consumer_sha256": c.digest(Path(c.__file__).read_bytes()),
            "state_root": str(out / "state"), "journal_root": str(out / "journal"), "installation": identities,
            "slot": slot, "generation": adopted["current"]["generation"], "artifact": build["native_artifact"],
            "build_receipt": build["build_receipt"], "abi": c.ABI, "max_calls": 8, "max_wall_ms": 20000}
        config_raw = c.wire(config) + b"\n"
        config_path = out / "OPERATOR_CONFIG.json"
        config_path.write_bytes(config_raw)
        config_path.chmod(0o600)
        request = {"schema": c.REQUEST, "request_id": "q32-consumer/3aaa/first",
                   "profile_transport_sha256": c.digest(c.wire(workload)),
                   "calls": [[str(value) for value in case] for case in CASES]}
        request_raw = c.wire(request)
        (out / "REQUEST.json").write_bytes(request_raw + b"\n")
        command = [sys.executable, "-I", "-B", str(Path(c.__file__).resolve()),
                   "--admin-config", str(config_path), "--expected-config-sha256", c.digest(config_raw)]
        executions = []
        for label, body in (("first", request_raw), ("replay", request_raw),
                            ("conflict", c.wire(dict(request, profile_transport_sha256="0" * 64)))):
            run = subprocess.run(command, input=body, capture_output=True, timeout=40)
            executions.append({"label": label, "exit_code": run.returncode,
                               "stdout": run.stdout.decode(), "stderr": run.stderr.decode()})
            (out / "CONSUMER_EXECUTIONS.json").write_bytes(c.wire(executions) + b"\n")
        c.require([row["exit_code"] for row in executions] == [0, 0, 2], "consumer or replay control failed")
        c.require(executions[0]["stdout"] == executions[1]["stdout"], "replay changed retained observation")
        observed = c.decode(executions[0]["stdout"])
        c.require(observed["planned_calls_complete"] and observed["outcome"] == "observed", "consumer did not complete")
        for row, case in zip(observed["calls"], CASES, strict=True):
            expected = oracle(case)
            c.require(row["status"] == expected["status"], "native status differs from exact oracle")
            if row["status"] == "returned":
                c.require(row["value"] == str(expected["values"][0]), "native i64 differs from exact oracle")
        try:
            service.invoke_lease(observed["lease"], c.FUNCTION, CASES[0])
        except AgentRejected as error:
            c.require(error.code == "E_HIA_LEASE", "released lease rejected for a different reason")
            report["released_lease_rejected"] = error.code
        else:
            raise c.Rejected("released lease remained executable")
        (out / "budget-journal").mkdir(mode=0o700)
        budget_config = dict(config, max_wall_ms=1, journal_root=str(out / "budget-journal"))
        budget_raw = c.wire(budget_config) + b"\n"
        budget_path = out / "BUDGET_CONFIG.json"
        budget_path.write_bytes(budget_raw)
        budget_path.chmod(0o600)
        budget_run = subprocess.run(command[:-4] + ["--admin-config", str(budget_path),
            "--expected-config-sha256", c.digest(budget_raw)], input=request_raw,
            capture_output=True, timeout=40)
        c.require(budget_run.returncode == 0, "budget observation transport failed")
        budget_result = c.decode(budget_run.stdout)
        c.require(budget_result["outcome"] == "budget_exceeded" and budget_result["release"]["released"]
                  and int(budget_result["wall_ns"]) >= 1_000_000, "elapsed budget was misreported")
        report["budget_control"] = budget_result
        c.require(installation_manifest() == identities, "source installation changed during qualification")
        clean_after = subprocess.check_output(["git", "-C", str(root), "status", "--porcelain=v1", "--untracked-files=all"], text=True)
        c.require(clean_after == clean_before, "isolated source checkout changed")
        report.update(passed=True, observation=observed, consumer_returned=6, consumer_trapped=2,
                      source_status_before=clean_before, source_status_after=clean_after,
                      same_program_activation=True, product_owner_adoption=False, learning=False)
    except BaseException as error:
        report.update(error_type=type(error).__name__, error=str(error))
        raise
    finally:
        if service is not None:
            service.close()
        report["wall_ns"] = str(time.monotonic_ns() - started)
        (out / "RESULT.json").write_bytes(c.wire(report) + b"\n")
        print(json.dumps({"passed": report["passed"], "output": str(out), "error": report.get("error")}))


if __name__ == "__main__":
    main()
