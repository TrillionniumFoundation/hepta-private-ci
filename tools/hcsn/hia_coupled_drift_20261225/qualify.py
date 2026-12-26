"""Execute the unchanged RN64 HIA program on frozen fitted drift and refusal cases."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


def need(condition, message):
    if not condition:
        raise ValueError(message)


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol_bytes = (HERE/"PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    output = args.output.resolve()
    output.mkdir(mode=0o700, exist_ok=False)
    started, cpu_started = time.perf_counter(), time.process_time()
    result = {"schema": "hcsn.hia_coupled_drift.actual_native.v1", "passed": False,
              "phase": "preflight", "failures": [], "model_training_updates": 0,
              "full_filter_evaluations_in_qualification": 0,
              "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
              "original_qualification_is_separate": True}
    service = journal = None

    def write(name, content):
        raw = content if isinstance(content, bytes) else (json.dumps(content, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
        need(len(raw) <= 16*1024*1024, "bounded qualification artifact required")
        with (output/name).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

    def compiler_identity():
        pins = json.loads((HERE/"COMPILER_SOURCE_PINS.json").read_text())
        actual = {str(p.relative_to(args.compiler)) for p in args.compiler.rglob("*") if p.is_file()}
        need(actual == set(pins["files"]), "exact compiler/source support file closure required")
        for name, record in pins["files"].items():
            need(file_hash(args.compiler/name) == record["sha256"], "compiler source changed: "+name)
        return pins["package_sha256"]

    def deadline(*_):
        raise TimeoutError("declared native qualification deadline")

    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(protocol["main_alarm_seconds"])
    try:
        need(not any(key.startswith("HEPTA_HIA_") for key in os.environ), "unexpected ambient HIA selector")
        need(sorted(os.sched_getaffinity(0)) == protocol["cpu_affinity"], "declared CPU affinity required")
        for name, expected in protocol["source_sha256"].items():
            need(file_hash(HERE/name) == expected, "qualification source changed: "+name)
        result["compiler_package_sha256"] = compiler_identity()
        result["compiler_runtime_manifest_sha256"] = file_hash(HERE/"COMPILER_SOURCE_PINS.json")
        linker = Path(protocol["linker"]["path"])
        need(file_hash(linker) == protocol["linker"]["sha256"], "declared linker bytes required")
        vectors = json.loads((HERE/"EXPORTED_VECTORS.json").read_text())
        cases = vectors["cases"]
        need(len(cases) == protocol["total_cases"], "frozen complete case axis required")
        workload = {"schema": "hepta.hia.agent.workload.v2",
                    "foreign_buffer_exports": [{"function": "f64_dot53_rne", "max_buffer_bytes": 1024}],
                    "cases": [{key: case[key] for key in ("function", "arguments", "expected")} for case in cases],
                    "warmup_iterations": 0, "repetitions": 1}
        workload_identity = write("WORKLOAD.json", workload)
        sys.path.insert(0, str(args.compiler))
        from hepta.hia_agent_service import HIAAgentService
        from tools.hia_agent_native_qualification import Session, ToolClient
        service = HIAAgentService(output/"service", artifact_roots=(str(output),))
        need(all(getattr(service, field) is None for field in
                 ("producer", "scalar_call_execution", "hosted_scalar", "typed_workspace", "complete_pipeline_source")),
             "the qualified direct native producer is required")
        journal = (output/"JOURNAL.jsonl").open("xb")

        def record(entry):
            journal.write((json.dumps(entry, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode())
            journal.flush()
            os.fsync(journal.fileno())

        class WorkloadSession(Session):
            def artifact(self, content):
                if content is not workload:
                    return super().artifact(content)
                return self.client.result("hia_artifact", self.arguments(context=False,
                    artifact_profile=self.profiles["artifact"], source={"kind": "path",
                    "path": str(output/"WORKLOAD.json"), "expected_sha256": workload_identity["sha256"],
                    "max_bytes": workload_identity["bytes"]}))["artifact"]

        client = ToolClient(service.call, validate=True, journal=record)
        session = WorkloadSession(client, prefix="hcsn-eff61133-coupled-drift-v2")
        session.freeze(workload, budget=protocol["context_budget"])
        result["phase"] = "compile"
        candidate = session.import_program((HERE/"upstream"/"PRIMITIVES.hia").read_text(), format="hia-asm.v1")
        verified = session.verify(candidate)
        write("CORE_VERIFICATION.json", verified)
        built = session.emit(candidate, receipts=[verified["verification_receipt"]])
        write("BUILD.json", built)
        write("BUILD_RECEIPT.json", session.read_json(built["build_receipt"]))
        encoded = session.encoding(candidate, built)
        write("ENCODING.json", encoded)
        need(all(row["status"] == "proved" for row in encoded["checks"]), "native encoding check incomplete")
        result["phase"] = "actual_core_and_native"
        evaluated = session.evaluate(built, built, receipts=[verified["verification_receipt"], encoded["verification_receipt"]])
        write("EVALUATION.json", evaluated)
        need(evaluated["termination_confirmed"] and evaluated["report_complete"]
             and evaluated["planned_workload_complete"] and evaluated["outcome"] == "unchanged",
             "complete bounded execution required")
        raw = session.read(evaluated["measurements"])
        result["measurements"] = write("MEASUREMENTS.json", raw)
        observations = json.loads(raw)["observations"]
        need(len(observations) == len(cases), "one actual observation row per frozen case required")
        counts = {"Core": 0, "native": 0}
        for index, (observed, expected) in enumerate(zip(observations, cases)):
            need(observed["index"] == index and observed["function"] == expected["function"]
                 and observed["arguments"] == expected["arguments"], "case identity changed")
            for key in ("baseline_vm", "candidate_vm", "baseline_native", "candidate_native"):
                projection = {field: observed[key][field] for field in expected["expected"]}
                need(projection == expected["expected"], "drift or refusal mismatch: "+expected["id"]+"/"+key)
                counts["native" if key.endswith("native") else "Core"] += 1
        result.update({"counts": counts, "fitted_drift_cases": vectors["valid_cases"],
                       "refusal_cases": vectors["refusal_cases"], "all_observations_match": True,
                       "native_image": write("PRIMITIVES.so", session.read(built["native_artifact"])),
                       "full_cost_ledger": write("FULL_COST_LEDGER.json", session.read(evaluated["full_cost_ledger"]))})
        need(compiler_identity() == result["compiler_package_sha256"], "compiler changed during execution")
        need((HERE/"PROTOCOL.json").read_bytes() == protocol_bytes, "protocol changed during execution")
        need("numpy" not in sys.modules and "torch" not in sys.modules, "qualification must execute without numeric frameworks")
        result.update({"passed": True, "phase": "complete"})
    except BaseException as exc:
        result["failures"].append({"phase": result["phase"], "type": type(exc).__name__,
                                    "message": str(exc), "traceback": traceback.format_exc()})
    finally:
        signal.alarm(0)
        cleanup = time.perf_counter()
        for handle in (service, journal):
            if handle is not None:
                try:
                    handle.close()
                except BaseException as exc:
                    result["passed"] = False
                    result["failures"].append({"phase": "cleanup", "type": type(exc).__name__, "message": str(exc)})
        result.update({"cleanup_seconds": time.perf_counter()-cleanup, "elapsed_seconds": time.perf_counter()-started,
                       "coordinator_cpu_seconds": time.process_time()-cpu_started,
                       "environment": {"python": sys.version, "executable": sys.executable, "platform": platform.platform(),
                           "affinity": sorted(os.sched_getaffinity(0)), "jsonschema": importlib.metadata.version("jsonschema")}})
        write("RESULT.json", result)
        print(json.dumps({key: result[key] for key in ("passed", "phase", "failures", "elapsed_seconds")}, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
