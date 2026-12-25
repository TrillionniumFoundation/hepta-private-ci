"""The actual public service path; request records precede every call."""
from hashlib import sha256
import json
import time

from scripts.hepta_cells.hia_moment_h0_consumer import read_artifact
from scripts.hepta_cells.hia_moment_horizon_consumer import (
    CORE, LIBRARY, OBJECT, HorizonSlotBinding,
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = value if type(value) is bytes else (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(data)


class RecordedService:
    def __init__(self, service, output):
        self.service, self.output, self.sequence = service, output, 0
        self.counts = {"acquire_attempts": 0, "acquire_returns": 0, "invoke_attempts": 0,
                       "invoke_confirmed_returns": 0, "release_attempts": 0, "release_returns": 0}

    def dispatch(self, method, *args):
        self.sequence += 1
        prefix = self.output / "calls" / f"{self.sequence:05d}-{method}"
        save(prefix.with_suffix(".request.json"), {"method": method, "args": args,
             "before_monotonic_ns": time.monotonic_ns(), "automatic_retry": False})
        count = {"acquire_slot": "acquire", "invoke_lease": "invoke", "release_slot": "release"}.get(method)
        if count:
            self.counts[count + "_attempts"] += 1
        start = time.monotonic_ns()
        try:
            result = getattr(self.service, method)(*args)
        except BaseException as error:
            save(prefix.with_suffix(".error.json"), {"type": type(error).__name__, "error": str(error),
                 "code": getattr(error, "code", None), "phase": getattr(error, "phase", None),
                 "wall_ns": time.monotonic_ns()-start, "outcome_not_inferred_from_exception": True})
            raise
        save(prefix.with_suffix(".response.json"), {"result": result, "wall_ns": time.monotonic_ns()-start})
        if count == "invoke":
            if type(result) is dict and result.get("termination_confirmed") is True:
                self.counts["invoke_confirmed_returns"] += 1
        elif count:
            self.counts[count + "_returns"] += 1
        return result

    def call(self, tool, arguments):
        return self.dispatch("call", tool, arguments)

    def acquire_slot(self, slot):
        return self.dispatch("acquire_slot", slot)

    def invoke_lease(self, lease, function, arguments):
        return self.dispatch("invoke_lease", lease, function, arguments)

    def release_slot(self, lease):
        return self.dispatch("release_slot", lease)

    def inspect_slot(self, slot):
        return self.dispatch("inspect_slot", slot)


def workload_case(frame):
    initial = [bytes.fromhex(frame[name]) for name in ("source_hex", "initial_output_hex", "workspace_hex")]
    final = [initial[0], bytes.fromhex(frame["expected_output_hex"]), initial[2]]
    return {"function": "f0", "arguments": [{"bytes_hex": data.hex()} for data in initial],
            "expected": {"status": "returned", "values": [int(frame["expected_packed_code_decimal"])],
                "buffers": [{"argument": i, "kind": kind, "byte_length": len(data),
                             "sha256": sha256(data).hexdigest()}
                            for i, (kind, data) in enumerate(zip(("readbuf", "mutbuf", "mutbuf"), final))]}}


class Workflow:
    def __init__(self, service, output, protocol):
        self.service, self.output, self.protocol = service, output, protocol
        self.catalog, self.counter, self.artifacts = protocol["catalog_sha256"], 0, {}
        described = self.tool("hia_describe", section="manifest")
        require(described["catalog_sha256"] == self.catalog, "catalog identity changed")
        self.manifest = json.loads(self.retain(described["manifest"]))
        require(self.manifest["consumer_api"] == "HIAAgentService.acquire_slot/invoke_lease/release_slot",
                "public lease consumer is unavailable")
        self.profiles = self.manifest["profiles"]
        for ref in self.manifest["profile_manifests"].values():
            self.retain(ref)

    def tool(self, name, **args):
        if name != "hia_describe":
            args["catalog_sha256"] = self.catalog
        if name not in ("hia_describe", "hia_read"):
            self.counter += 1
            args["request_key"] = f"moment-horizon-consumer-v1/{self.counter:04d}/{name}"
        reply = self.service.call(name, args)
        self.retain_refs(reply)  # Preserve returned diagnostic artifacts before rejecting.
        require(reply.get("status") == "completed", name + " rejected; original reply retained")
        return reply["result"]

    def retain_refs(self, value):
        if type(value) is dict:
            if set(value) == {"id", "sha256", "uri"}:
                self.retain(value)
            else:
                for child in value.values():
                    self.retain_refs(child)
        elif type(value) is list:
            for child in value:
                self.retain_refs(child)

    def retain(self, ref):
        if ref["id"] not in self.artifacts:
            data = read_artifact(self.service, self.catalog, ref)
            path = self.output / "artifacts" / (ref["sha256"] + ".bin")
            if path.exists():
                require(path.read_bytes() == data, "retained bytes changed")
            else:
                save(path, data)
            self.artifacts[ref["id"]] = {"reference": ref, "byte_length": len(data),
                                        "file": str(path.relative_to(self.output))}
        return (self.output / self.artifacts[ref["id"]]["file"]).read_bytes()

    def capture(self, name, data):
        path = self.output / "inputs" / (name + ".bin")
        save(path, data)
        return self.tool("hia_artifact", artifact_profile=self.profiles["artifact"], source={
            "kind": "path", "path": str(path), "expected_sha256": sha256(data).hexdigest(),
            "max_bytes": max(1, len(data))})["artifact"]

    def activate(self, frames, source, canonical):
        require(sha256(canonical).hexdigest() == CORE, "qualified canonical Core changed")
        encode = lambda x: json.dumps(x, sort_keys=True, separators=(",", ":")).encode()
        baseline = self.capture("core", canonical)
        raw = self.capture("assembly", source)
        workload = self.capture("workload", encode({"schema": "hepta.hia.agent.workload.v2",
            "foreign_buffer_exports": [{"function": "f0", "max_buffer_bytes": 512}],
            "warmup_iterations": 0, "repetitions": 1, "cases": [workload_case(f) for f in frames]}))
        objective = self.capture("objective", encode(self.protocol["objective"]))
        cost = self.capture("cost-policy", encode(self.protocol["cost_policy"]))
        profiles = self.profiles
        context = self.tool("hia_context", compiler_profile=profiles["compiler"], target_profile=profiles["target"],
            baseline_program=baseline, workload=workload, objective=objective,
            budget={**self.protocol["context_budget"], "cost_policy": cost})["context"]
        candidate = self.tool("hia_candidate", context=context,
            change={"kind": "import", "format": "hia-asm.v1", "source": raw})["candidate"]
        require(self.retain(candidate) == canonical, "identity candidate changed Core")
        built = []
        for program in (baseline, candidate):
            proof = self.tool("hia_verify", context=context, candidate=program, base_program=baseline,
                validation_profile=profiles["validation"], subject={"kind": "core"},
                claims=["core_admission", "behavior_equivalence"])
            require(all(row["status"] == "proved" for row in proof["checks"]), "Core identity not proved")
            emitted = self.tool("hia_emit", context=context, candidate=program, backend_profile=profiles["backend"],
                output_kind="shared", codegen={"kind": "canonical", "lowering_profile": profiles["lowering"]},
                verification_receipts=[proof["verification_receipt"]])
            require(emitted["codegen_backend"] == "hia-direct" and emitted["llvm_codegen_used"] is False
                    and emitted["external_assembler_used"] is False, "emission route changed")
            receipt = json.loads(self.retain(emitted["build_receipt"]))
            require(sha256(self.retain(emitted["native_artifact"])).hexdigest() == LIBRARY
                    and sha256(self.retain(receipt["object_artifact"])).hexdigest() == OBJECT,
                    "new public image/object differs; old numerical evidence cannot transfer")
            encoded = self.tool("hia_verify", context=context, candidate=program, base_program=baseline,
                validation_profile=profiles["validation"], claims=["encoding_check"],
                subject={"kind": "native_artifact", "backend_profile": profiles["backend"],
                         "native_artifact": emitted["native_artifact"], "build_receipt": emitted["build_receipt"]})
            require(all(row["status"] == "proved" for row in encoded["checks"]), "encoding check failed")
            built.append((emitted, [proof["verification_receipt"], encoded["verification_receipt"]]))
        baseline_emit, (emitted, receipts) = built[0][0], built[1]
        evaluation = self.tool("hia_evaluate", context=context, baseline_artifact=baseline_emit["native_artifact"],
            candidate_artifact=emitted["native_artifact"], build_receipt=emitted["build_receipt"], verification_receipts=receipts)
        require(evaluation["outcome"] == "unchanged" and evaluation["planned_workload_complete"] is True
                and evaluation["termination_confirmed"] is True, "identity evaluation incomplete")
        adopted = self.tool("hia_adopt", context=context, target_slot=self.protocol["slot"],
            expected_current={"generation": "0", "epoch": "0"}, candidate_artifact=emitted["native_artifact"],
            evaluation_receipt=evaluation["evaluation_receipt"], verification_receipts=receipts)
        require(adopted["current"] == {"generation": "1", "epoch": "1"}, "unexpected slot generation")
        binding = HorizonSlotBinding(self.catalog, json.dumps(self.manifest["profile_manifests"]["backend"]),
            json.dumps(self.manifest["installation"]), json.dumps(emitted["native_artifact"]),
            json.dumps(emitted["build_receipt"]), json.dumps(context), adopted["target_slot"], "1")
        measured = json.loads(self.retain(evaluation["measurements"]))
        save(self.output / "ACTIVATION.json", {"evaluation": evaluation, "adoption": adopted,
             "optimization_claim": False, "numerical_evidence_transfer_requires_exact_image": True})
        return binding, measured
