"""Exercise the real worker envelope and existing scalar-call Agent custodians.

This is a Hepta worker qualification, not a claim that a Runtime MCP adapter
has selected or passed this profile. Every process original is retained.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""}:
    sys.path.insert(0, str(ROOT))

from hepta.hia_agent_contract import installation_manifest
from hepta.hia_agent_service import HIAAgentService
from hepta.hia_agent_store import AgentRejected, digest, wire
from hepta.hia_scalar_call_execution_scope import PROFILE, scalar_call_execution_scope
from tools.hia_agent_native_qualification import ToolClient, Session
from tools.qualify_hia_capability_trace import checkout_identity

SOURCE_FILES = tuple(sorted({
    *(str(path.relative_to(ROOT)) for path in (ROOT / "hepta").rglob("*.py") if "_data" not in path.parts),
    "tools/qualify_hia_agent_scalar_call_execution.py", "tools/hia_agent_native_qualification.py",
    "tools/qualify_hia_capability_trace.py", "tools/hia_core_source_identity.py",
    "docs/HIA_AGENT_SCALAR_CALL_EXECUTION_V1.md", "docs/HIA_AGENT_NATIVE_TOOL_CATALOG.json",
    "examples/hia_safe_core/scalar_calls_repeated.core.hepta",
    "examples/hia_safe_core/scalar_calls_depth4.core.hepta",
}))


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def require(value, message):
    if not value:
        raise ValueError(message)


class WorkerTransport:
    def __init__(self, output, state, identities):
        self.output, self.state, self.identities = output, state, identities
        self.count = 0
        self.profile_sha256 = digest({"execution_profile": PROFILE, "installation": identities})

    def __call__(self, tool, arguments):
        self.count += 1
        directory = self.output / (f"worker-{self.count:04d}-" + tool)
        directory.mkdir()
        request = {"schema": "hia-agent-worker-request-v1", "tool": tool, "arguments": arguments,
            "profile_sha256": self.profile_sha256, "catalog_sha256": self.identities["catalog_sha256"]}
        request["request_sha256"] = sha256(wire(request)).hexdigest()
        raw = wire(request)
        (directory / "stdin.json").write_bytes(raw)
        command = [sys.executable, "-B", "-E", "-s", "-m", "hepta.hia_agent_worker",
            "--scalar-call-execution-profile", PROFILE, "--state-root", str(self.state), "--request-json-stdin"]
        for field in ("worker", "backend", "catalog"):
            command += ["--expected-" + field + "-sha256", self.identities[field + "_sha256"]]
        started = time.monotonic_ns()
        timeout = None
        try:
            process = subprocess.run(command, input=raw, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     cwd=ROOT, timeout=60)
            stdout, stderr, returncode = process.stdout, process.stderr, process.returncode
        except subprocess.TimeoutExpired as error:
            timeout = error
            stdout, stderr, returncode = error.stdout or b"", error.stderr or b"", None
        (directory / "stdout.bin").write_bytes(stdout)
        (directory / "stderr.bin").write_bytes(stderr)
        write(directory / "process.json", {"command": command, "returncode": returncode,
            "timeout_seconds": 60, "timed_out": timeout is not None,
            "wall_ns": str(time.monotonic_ns() - started),
            "stdout_sha256": sha256(stdout).hexdigest(), "stderr_sha256": sha256(stderr).hexdigest()})
        if timeout is not None:
            raise timeout
        require(returncode == 0 and stderr == b"", "worker did not produce a clean terminal report")
        report = json.loads(stdout)
        require(report.get("schema") == "hia-agent-worker-report-v1" and report.get("complete") is True
            and all(report.get(key) == request[key] for key in ("tool", "request_sha256", "profile_sha256", "catalog_sha256"))
            and all(report.get(key) == self.identities[key] for key in ("worker_sha256", "backend_sha256")),
            "worker terminal report does not bind the actual request and installation")
        return report["response"]


def run_case(output, case, *, transport="worker", expected_head=None):
    from hepta.hia_program import execute_program, verify_program
    names = {"repeated": "scalar_calls_repeated.core.hepta", "depth4": "scalar_calls_depth4.core.hepta"}
    source = ROOT / "examples/hia_safe_core" / names[case]
    document = json.loads(source.read_text())
    if case == "repeated":
        document["functions"].reverse()
    program = verify_program(document)
    entry = document["exports"][0]
    arguments = [0, 35, 255] if case == "depth4" else [0, 35, (1 << 32) - 1]
    cases = [{"function": entry, "arguments": [n],
              "expected": {"status": "returned", "values": execute_program(program, entry, [n])["values"]}}
             for n in arguments]
    state = output / "state"
    with scalar_call_execution_scope(PROFILE):
        checkout = checkout_identity(expected_head, required_sources=SOURCE_FILES)
        identities = installation_manifest()
        service = HIAAgentService(state)
        client = ToolClient(WorkerTransport(output, state, identities) if transport == "worker" else service.call)
        session = Session(client, prefix="scalar-call-" + case)
        result = {"schema": "hepta.hia.agent.scalar-call-execution-qualification.v1", "case": case,
            "transport": transport, "runtime_mcp_qualified": False, "installation": identities,
            "source_sha256": sha256(source.read_bytes()).hexdigest(), "source_checkout": checkout, "complete": False}
        try:
            session.freeze({"schema": "hepta.hia.agent.workload.v1", "cases": cases,
                "warmup_iterations": 0, "repetitions": 1}, objective={
                    "schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
                    "required_claims": ["core_admission", "lowering_refinement"],
                    "allow_unchanged": True, "min_improvement_ratio": 0.0})
            candidate = session.import_program(document)
            admitted = session.verify(candidate)
            build_args = session.arguments(candidate=candidate, backend_profile=session.backend,
                output_kind="shared", codegen={"kind": "canonical", "lowering_profile": session.profiles["lowering"]},
                verification_receipts=[admitted["verification_receipt"]])
            build_response = client.call("hia_emit", build_args)
            built = build_response["result"]
            require(client.call("hia_emit", build_args) == build_response, "emit replay differs")
            proof_args = session.arguments(candidate=candidate, base_program=None,
                validation_profile=session.profiles["validation_scalar_calls"], claims=["lowering_refinement"],
                subject={"kind": "native_artifact", "backend_profile": session.backend,
                         "native_artifact": built["native_artifact"], "build_receipt": built["build_receipt"]})
            proof_response = client.call("hia_verify", proof_args)
            require(proof_response["result"]["checks"][0]["status"] == "proved", "actual call proof incomplete")
            require(client.call("hia_verify", proof_args) == proof_response, "proof replay differs")
            receipts = [admitted["verification_receipt"], proof_response["result"]["verification_receipt"]]
            eval_args = session.arguments(baseline_artifact=built["native_artifact"], candidate_artifact=built["native_artifact"],
                                          build_receipt=built["build_receipt"], verification_receipts=receipts)
            evaluated_response = client.call("hia_evaluate", eval_args)
            evaluated = evaluated_response["result"]
            measurements = session.read_json(evaluated["measurements"])
            write(output / "measurements.json", measurements)
            result["evaluation"] = evaluated
            require(evaluated["planned_workload_complete"] is True and evaluated["outcome"] == "unchanged",
                    "ordinary scalar-call evaluation did not complete its frozen workload")
            require(client.call("hia_evaluate", eval_args) == evaluated_response, "evaluation replay differs")
            normal = [measurements["native_runs"][label]["normal"] for label in ("baseline", "candidate")]
            require(len({row["report"]["worker_pid"] for row in normal}) == 2
                    and all(len(row["execution_queries"]) == 15 for row in normal),
                    "both images require distinct owned children and fifteen original queries")
            adopt_args = session.arguments(target_slot="scalar-call-" + case,
                expected_current={"generation": "0", "epoch": "0"}, candidate_artifact=built["native_artifact"],
                evaluation_receipt=evaluated["evaluation_receipt"], verification_receipts=receipts)
            adopted_response = client.call("hia_adopt", adopt_args)
            require(client.call("hia_adopt", adopt_args) == adopted_response, "adoption replay differs")
            lease = service.acquire_slot("scalar-call-" + case)
            service.close()
            service = HIAAgentService(state)
            # Existing durable lease survives the owner reopening. It never
            # inherits a previous child's proof as permission to skip a check.
            actual = service.invoke_lease(lease, entry, [35])
            write(output / "lease.json", actual)
            require(actual["status"] == "returned" and actual["values"] == cases[1]["expected"]["values"],
                    "recovered lease did not execute the expected scalar call")
            retained, _ = service.store.get_json(actual["execution_receipt"], kind="lease-execution-receipt")
            write(output / "lease-execution.json", retained)
            require(retained["outcome"]["report"]["worker_pid"] not in {row["report"]["worker_pid"] for row in normal}
                    and len(retained["outcome"]["execution_queries"]) == 15,
                    "future lease must have its own child and fresh original queries")
            service.release_slot(lease)
            try:
                service.invoke_lease(lease, entry, [35])
            except AgentRejected as error:
                require(error.code == "E_HIA_LEASE", "released lease refused for another reason")
                result["released_lease_rejected"] = error.code
            else:
                raise ValueError("released lease remained callable")
            require(installation_manifest() == identities, "installation changed during qualification")
            require(checkout_identity(expected_head, required_sources=SOURCE_FILES) == checkout,
                    "source checkout changed during qualification")
            result.update(complete=True, actual_owned_children=3, retained_query_sets=9,
                repeated_emit_proof_evaluate_adopt_replayed=True, durable_lease_reopened=True,
                lease=actual, original_native_cap_ms=10000, original_memory_cap_bytes=536870912,
                runtime_mcp_qualified=False)
        finally:
            write(output / "report.json", result)
            write(output / "tool-records.json", client.records)
            service.close()
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case", choices=("repeated", "depth4"), default="repeated")
    parser.add_argument("--transport", choices=("worker", "direct"), default="worker")
    parser.add_argument("--expected-head")
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=False)
    result = run_case(args.output.resolve(), args.case, transport=args.transport, expected_head=args.expected_head)
    print(json.dumps({key: result[key] for key in ("case", "transport", "complete", "runtime_mcp_qualified")}))


if __name__ == "__main__":
    main()
