"""Use the repaired service's existing lease output evidence without replacing a runner."""
from hashlib import sha256
import time
from host_backend import FUNCTION, frozen, require
from owner_metadata_v2 import wire
from checkpoint_snapshot import json_value

INSTALLATION = {
    "backend_sha256": "b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98",
    "catalog_sha256": "e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9",
    "worker_sha256": "2d62e9ff6903b1a35b7189c47c8f17eca9cee3dff9887a1a1a001de7209b3b1e",
}
CORE = "ad153491aab647dd864dac38609ea444f5cb4c46854fbdcb263cbae2910277e5"
ELF = "1fee966958990f0331a89307382ebf0a42d81eaf092e0e8c89c9d10bc8a4cc6b"
OLD_CONTEXT = "459d783ec379538d401893b8f1d968ef2756436d8418409f3de110743d2596ae"


def decimal_generation(value):
    return (type(value) is str and 1 <= len(value) <= 20 and value.isascii()
            and value.isdecimal() and str(int(value)) == value and int(value) < 1 << 64)


def error_record(error):
    return {"type": type(error).__name__, "message": str(error),
            "code": getattr(error, "code", None),
            "process_output_receipt": getattr(error, "process_output_receipt", None)}


class IsolatedLeaseBackend:
    """One held scalar lease; the fixed service owns validation, child and stream retention."""

    def __init__(self, service, lease, context):
        self.service, self.lease, self.context = service, frozen(lease), frozen(context)
        self.events = []
        self.cap_ms = self.inspect()

    def inspect(self):
        from hepta.hia_agent_service import HIAAgentService
        s = self.service
        require(type(s) is HIAAgentService and s.identities == INSTALLATION
                and s.catalog_sha256 == INSTALLATION["catalog_sha256"], "E_MODEL_COPY_INSTALLATION")
        require(not s._checked_execution() and not s._scalar_delivery()
                and s._slot_ledger is None, "E_MODEL_COPY_ORDINARY_REFERENCE_PROFILE")
        require(decimal_generation(self.lease.get("generation")), "E_MODEL_COPY_GENERATION_STRING")
        lease = s._lease(frozen(self.lease))
        require(wire(lease) == wire(self.lease), "E_MODEL_COPY_HELD_LEASE")
        data, metadata, program = s._native(lease["artifact"], self.context)
        require(sha256(data).hexdigest() == ELF and len(data) == 13728
                and program.sha256 == CORE and metadata["output_kind"] == "shared"
                and metadata["signatures"].get(FUNCTION)
                == {"params": ["u64"] * 3, "returns": ["u64"]}, "E_MODEL_COPY_EXACT_WORD_PROGRAM")
        context = s._context(metadata["context"])
        require(metadata["context"] == self.context and self.context["sha256"] != OLD_CONTEXT
                and context["budget"]["max_total_wall_ms"] == 2300000
                and context["budget"]["max_native_wall_ms"] == 10000
                and context["budget"]["max_memory_bytes"] == "268435456", "E_MODEL_COPY_FRESH_CONTEXT")
        s._budget(context)
        return 10000

    def read(self, reference):
        data = self.service.store.get(frozen(reference))[0]
        require(sha256(data).hexdigest() == reference["sha256"], "E_MODEL_COPY_ARTIFACT")
        return data

    def put(self, data, kind, metadata):
        return self.service.store.put(data, kind, frozen(metadata))

    def _output(self, ref, args, event):
        record, _ = self.service.store.get_json(ref, kind="process-output-receipt")
        event["output_receipt"], event["output_record"] = frozen(ref), frozen(record)
        require(record["schema"] == "hepta.hia.agent.process-output.v1"
                and record["binding"] == {"tool": "invoke_lease", "lease": self.lease,
                    "function": FUNCTION, "arguments_sha256": sha256(wire(args)).hexdigest()}
                and record["ordinal"] == 0, "E_MODEL_COPY_OUTPUT_BINDING")
        raw = {}
        for name, limit in (("stdout", 2097152), ("stderr", 65536)):
            row = record["streams"][name]
            if row["artifact"] is not None:
                raw[name] = self.read(row["artifact"])
                require(len(raw[name]) == row["retained_bytes"] <= limit
                        and sha256(raw[name]).hexdigest() == row["retained_sha256"],
                        "E_MODEL_COPY_RETAINED_STREAM")
        return record, raw

    def invoke_word(self, expected, observed, replacement, *, observe):
        require(all(type(v) is int and 0 <= v < 1 << 64
                    for v in (expected, observed, replacement)), "E_MODEL_COPY_U64")
        require(len(self.events) < 192 and self.inspect() == self.cap_ms, "E_MODEL_COPY_CALL_CAP")
        args = [expected, observed, replacement]
        event = {"ordinal": len(self.events), "arguments": args, "result": None,
                 "first_error": None, "evidence_error": None, "returned": False,
                 "native_measured_calls": None, "native_measured_ns": None}
        self.events.append(event)
        started, failure, result, ref = time.monotonic_ns(), None, None, None
        try:
            result = self.service.invoke_lease(frozen(self.lease), FUNCTION, args)
            event["result"] = frozen(result)
            ref = result.get("process_output", {}).get("receipt")
        except BaseException as error:
            failure = error
            event["first_error"] = error_record(error)
            ref = getattr(error, "process_output_receipt", None)
        try:
            record, raw = self._output(ref, args, event) if ref is not None else (None, {})
            if failure is None:
                require(record is not None and result["process_output"]["complete"] is True
                        and result["process_output"]["ordinal"] == 0
                        and record["operation_complete"] is True and record["retention_errors"] == [],
                        "E_MODEL_COPY_COMPLETE_OUTPUT")
                observation = record["observation"]
                require(observation["mode"] == "native" and observation["artifact_sha256"] == ELF
                        and observation["scope"] == {"phase": "native", "subject": "lease"}
                        and observation["returncode"] == 0 and observation["timed_out"] is False
                        and observation["pipes_drained"] is True
                        and observation["group_absence_observed"] is True
                        and observation["first_error"] is None, "E_MODEL_COPY_NATIVE_TERMINAL")
                for name in ("stdout", "stderr"):
                    row = record["streams"][name]
                    require(row["complete"] is True and row["observed_scope"] == "complete_stream"
                            and row["observed_bytes"] == row["retained_bytes"] == len(raw[name])
                            and row["observed_sha256"] == sha256(raw[name]).hexdigest(),
                            "E_MODEL_COPY_FULL_STREAM")
                require(0 < len(raw["stdout"]) <= 65536 and raw["stderr"] == b"",
                        "E_MODEL_COPY_BOUNDED_SUCCESS_REPORT")
                report = json_value(raw["stdout"])
                require(report["schema"] == "hepta.hia.agent.native-observation.v1"
                        and report["artifact_sha256"] == ELF and report["complete"] is True
                        and report["planned_cases"] == report["completed_cases"] == report["measured_calls"] == 1
                        and report["warmup"] == 0 and report["repetitions"] == 1
                        and len(report["observations"]) == 1, "E_MODEL_COPY_ONE_NATIVE_CALL")
                child = report["observations"][0]
                require(child["status"] == "returned" and child["mismatch"] is False
                        and child["values"] == result.get("values"), "E_MODEL_COPY_CHILD_VALUES")
                require(decimal_generation(report["total_native_ns"]), "E_MODEL_COPY_NATIVE_TIME")
                require(result.get("termination_confirmed") is True
                        and wire(result.get("artifact")) == wire(self.lease["artifact"])
                        and decimal_generation(result.get("generation"))
                        and result["generation"] == self.lease["generation"], "E_MODEL_COPY_RETURN_LEASE")
                require(result.get("status") == "returned" and type(result.get("values")) is list
                        and len(result["values"]) == 1 and type(result["values"][0]) is int
                        and 0 <= result["values"][0] < 1 << 64, "E_MODEL_COPY_RETURN_U64")
                self.inspect()
                event.update(returned=True, native_measured_calls=1,
                             native_measured_ns=report["total_native_ns"], native_report=report)
        except BaseException as error:
            event["evidence_error"] = error_record(error)
            if failure is None:
                failure = error
                event["first_error"] = error_record(error)
            else:
                failure.add_note("output evidence: " + type(error).__name__)
        event["host_call_wall_ns"] = time.monotonic_ns() - started
        receipt = frozen(event)
        try:
            require(len(wire(receipt)) <= 65536, "E_MODEL_COPY_RECEIPT_BOUND")
            observe(receipt)
        except BaseException as error:
            if failure is not None:
                failure.add_note("observation persistence: " + type(error).__name__)
                raise failure from error
            raise
        if failure is not None:
            raise failure
        return result["values"][0], receipt
