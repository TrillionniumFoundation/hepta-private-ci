"""Public HIA service workflow with create-only requests, replies and artifacts."""

from hashlib import sha256
import json
import time

from scripts.hepta_cells.hia_moment_h0_consumer import H0SlotBinding, read_artifact
from case_inputs import require, workload_case


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = value if type(value) is bytes else (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(data)


class RecordedService:
    """Record actual public calls; never retry an uncertain operation."""

    def __init__(self, service, output):
        self.service, self.output, self.sequence = service, output, 0

    def dispatch(self, method, *args):
        self.sequence += 1
        prefix = self.output / "calls" / f"{self.sequence:05d}-{method}"
        save(prefix.with_suffix(".request.json"), {"method": method, "args": args})
        started = time.monotonic_ns()
        try:
            result = getattr(self.service, method)(*args)
        except Exception as error:
            save(prefix.with_suffix(".error.json"), {"type": type(error).__name__, "error": str(error),
                 "wall_ns": time.monotonic_ns() - started, "automatic_retry": False})
            raise
        save(prefix.with_suffix(".response.json"), {"result": result, "wall_ns": time.monotonic_ns() - started})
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


class Workflow:
    def __init__(self, service, output, catalog):
        self.service, self.output, self.catalog = service, output, catalog
        self.counter, self.artifacts = 0, {}
        description = self.tool("hia_describe", section="manifest")
        require(description["catalog_sha256"] == catalog, "candidate catalog identity differs")
        self.manifest = json.loads(self.retain(description["manifest"]))
        self.profiles = self.manifest["profiles"]
        require(self.manifest["consumer_api"] == "HIAAgentService.acquire_slot/invoke_lease/release_slot",
                "installation has no public lease consumer")
        for ref in self.manifest["profile_manifests"].values():
            self.retain(ref)

    def tool(self, name, **args):
        if name != "hia_describe":
            args["catalog_sha256"] = self.catalog
        if name not in ("hia_describe", "hia_read"):
            self.counter += 1
            args["request_key"] = f"moment-h0-consumer-v1/{self.counter:04d}/{name}"
        reply = self.service.call(name, args)
        require(reply.get("status") == "completed", name + " rejected; original response retained")
        result = reply["result"]
        self.retain_refs(result)
        return result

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
            target = self.output / "artifacts" / (ref["sha256"] + ".bin")
            if target.exists():
                require(target.read_bytes() == data, "retained content changed")
            else:
                save(target, data)
            self.artifacts[ref["id"]] = {"reference": ref, "byte_length": len(data), "file": str(target.relative_to(self.output))}
        return (self.output / self.artifacts[ref["id"]]["file"]).read_bytes()

    def capture(self, label, data):
        target = self.output / "inputs" / (label + ".bin")
        save(target, data)
        return self.tool("hia_artifact", artifact_profile=self.profiles["artifact"], source={
            "kind": "path", "path": str(target), "expected_sha256": sha256(data).hexdigest(),
            "max_bytes": max(1, len(data))})["artifact"]

    def qualify_workload(self, index, frames, source, canonical, protocol):
        profiles = self.profiles
        encode = lambda obj: json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
        prefix = f"workload-{index}"
        workload = {"schema": "hepta.hia.agent.workload.v2", "foreign_buffer_exports": [
            {"function": "f0", "max_buffer_bytes": 128}], "warmup_iterations": 0, "repetitions": 1,
            "cases": [workload_case(frame) for frame in frames]}
        baseline = self.capture(prefix + "-core", canonical)
        raw = self.capture(prefix + "-assembly", source)
        workload_ref = self.capture(prefix, encode(workload))
        objective = self.capture(prefix + "-objective", encode(protocol["objective"]))
        cost = self.capture(prefix + "-cost", encode(protocol["cost_policy"]))
        context = self.tool("hia_context", compiler_profile=profiles["compiler"], target_profile=profiles["target"],
            baseline_program=baseline, workload=workload_ref, objective=objective,
            budget={**protocol["context_budget"], "cost_policy": cost})["context"]
        candidate = self.tool("hia_candidate", context=context,
            change={"kind": "import", "format": "hia-asm.v1", "source": raw})["candidate"]
        require(self.retain(candidate) == canonical, "identity candidate differs from baseline Core")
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
                    and emitted["external_assembler_used"] is False, "unexpected emission route")
            build = json.loads(self.retain(emitted["build_receipt"]))
            self.retain(build["object_artifact"])
            require(build["foreign_buffer_exports"] == [["f0", 128]]
                    and build["signatures"] == {
                        "f0": {"params": ["readbuf", "mutbuf", "mutbuf"], "returns": ["u32"],
                               "abi": "hepta.hia.agent.borrowed-byte-snapshots.v1", "max_buffer_bytes": 128},
                        "f1": {"params": ["bool", "u64", "u64"], "returns": ["u64"]},
                        "f2": {"params": ["u64", "u64", "u64"], "returns": ["u64"]},
                        "f3": {"params": ["u64", "u64", "u64", "u64"], "returns": ["u64"]}},
                    "public ABI changed")
            encoded = self.tool("hia_verify", context=context, candidate=program, base_program=baseline,
                validation_profile=profiles["validation"], claims=["encoding_check"],
                subject={"kind": "native_artifact", "backend_profile": profiles["backend"],
                         "native_artifact": emitted["native_artifact"], "build_receipt": emitted["build_receipt"]})
            require(all(row["status"] == "proved" for row in encoded["checks"]), "encoding check not proved")
            built.append((emitted, [proof["verification_receipt"], encoded["verification_receipt"]]))
        before, (after, receipts) = built[0][0], built[1]
        evaluation = self.tool("hia_evaluate", context=context, baseline_artifact=before["native_artifact"],
            candidate_artifact=after["native_artifact"], build_receipt=after["build_receipt"], verification_receipts=receipts)
        require(evaluation["outcome"] == "unchanged" and evaluation["planned_workload_complete"] is True
                and evaluation["termination_confirmed"] is True, "frozen identity evaluation failed")
        require(self.retain(before["native_artifact"]) == self.retain(after["native_artifact"]),
                "identity route produced different images")
        adopted = self.tool("hia_adopt", context=context, target_slot="fcf2-h0-consumer-v1/" + prefix,
            expected_current={"generation": "0", "epoch": "0"}, candidate_artifact=after["native_artifact"],
            evaluation_receipt=evaluation["evaluation_receipt"], verification_receipts=receipts)
        require(adopted["current"] == {"generation": "1", "epoch": "1"}, "unexpected adopted generation")
        binding = H0SlotBinding(self.catalog, json.dumps(self.manifest["profile_manifests"]["backend"]),
            json.dumps(self.manifest["installation"]), json.dumps(after["native_artifact"]),
            adopted["target_slot"], adopted["current"]["generation"])
        measurements = json.loads(self.retain(evaluation["measurements"]))
        save(self.output / (prefix + "-RESULT.json"), {"evaluation": evaluation, "adoption": adopted,
             "case_labels": [frame["label"] for frame in frames], "optimization_claim": False})
        return binding, measurements
