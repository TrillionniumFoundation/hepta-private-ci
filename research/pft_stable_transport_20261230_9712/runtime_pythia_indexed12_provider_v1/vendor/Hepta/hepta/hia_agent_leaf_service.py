"""Finite Agent integration for explicit HIA-owned scalar leaf plans.

The ordinary service delegates here only after the administrator selects the
closed native leaf profile. This module retains the exact Core, plan, native
object/final bytes, compiler capture and proof obligations. A retained proof is
never a substitute for fresh proof and loaded-byte binding on a later call.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import tempfile
import time

from .hia_agent_contract import installation_manifest, SCALAR_LEAF_PLAN_SCHEMA, validate
from .hia_agent_store import digest, reject
from .hia_compiler_leaf_producer import DELIVERY, EXECUTION
from .hia_proof_contract import SAFE_CORE_METHOD, SAFE_CORE_SERVICE_PROFILE, SAFE_CORE_DOMAIN
from .hia_selfhost_leaf_proof import (METHOD as LEAF_METHOD,
    SERVICE_PROFILE as LEAF_SERVICE_PROFILE, DOMAIN as LEAF_DOMAIN)


def admit_emit(self, args, program):
    if (not self._selfhost_leaf() or args["output_kind"] != "shared"
            or args["codegen"]["kind"] != "explicit_scalar_leaf"):
        reject("E_HIA_SELFHOST_PROFILE", "native leaf delivery requires its explicit plan and shared output", "codegen")
    self._profile(args["codegen"]["plan_profile"], "plan")
    plan, _ = self.store.get_json(args["codegen"]["plan"])
    validate(plan, SCALAR_LEAF_PLAN_SCHEMA, "scalar_leaf_plan")
    from .hia_scalar_leaf_native_shared import _admit
    _admit(program, plan)
    return plan


def profile_bodies(self, bodies):
    from .hia_safe_core import LEAF_ARTIFACT_PROFILE, LIMITS
    from .hia_scalar_leaf_native_shared import PROFILE
    bodies["backend"].update(
        profile=PROFILE, output_kinds=["shared"], codegen_kinds=["explicit_scalar_leaf"],
        external_abi="exactly one pure u8 argument/result; complete RAX normalized",
        max_exports=1, runtime_imports=[], shared_linker="GNU ld only",
        core_scope="primitive v8; one straight-line block; at most 64 const/wrapping/bitwise operations",
        delivery_profile=DELIVERY, machine_plans=True,
        explicit_stack_access=False, hosted_input_representation=True,
        native_frame_and_plan_admission=True,
        evaluate_supported=self._selfhost_execution(), adopt_supported=self._selfhost_execution(),
        fresh_independent_proof_before_publication=True)
    if self._selfhost_execution():
        bodies["backend"].update(execution_profile=EXECUTION,
            execution_authority="exact operator selection plus fresh same-child supplied-byte proof and complete-RX binding",
            execution_abi="complete u64 RAX; logical u8 argument/result; no external buffers",
            future_calls="each lease repeats proof/load binding within its original native call cap")
    bodies["lowering"].update(
        rules="explicit SSA register plan; HIA-owned frame admission, register interference, encoding and ELF bytes",
        producer=self.producer.description(), inspection="unsupported")
    bodies["plan"].update(plan_schema=SCALAR_LEAF_PLAN_SCHEMA,
        supported_schemas=["hepta.hia.scalar-leaf-plan.v1"],
        choices="every SSA value explicitly assigned r8, r9 or rdx; inclusive liveness checked by the HIA producer; no inferred register plan or immediate forms",
        preserved=["original admitted Core", "explicit complete register choices", "public pure-u8 ABI"],
        automatic_layout_search=False, unchecked_bytes=False)
    bodies["validation"]["machine_plan_refinement"] = "No pre-emission lowering claim; the actual complete object/final ELF receives an independent all-input proof."
    bodies["validation"]["encoding_check"] = "Rerun the same pinned HIA leaf generator and linker, compare all retained bytes; this equality alone is not an independent semantic proof."
    bodies["validation"]["independent_native_refinement"] = {
        "available": True, "method": LEAF_METHOD, "profile": LEAF_SERVICE_PROFILE,
        "artifact_profile": LEAF_ARTIFACT_PROFILE, "output_kind": "shared",
        "entry_abi": "one primitive-v8 pure-u8 parameter/result and one Core block",
        "foreign_buffer_exports": [], "limits": dict(LIMITS),
        "inputs": "exact retained native HIA leaf object, final ELF and Core; fresh proof without reemission",
        "proof_scope": LEAF_DOMAIN, "evaluation_or_adoption_enabled": self._selfhost_execution()}


def compile_leaf(self, program, kind, machine_plan, timeout_ms, *, foreign_buffer_exports=()):
    if (not self._selfhost_leaf() or kind != "shared" or type(machine_plan) is not dict
            or foreign_buffer_exports != ()):
        reject("E_HIA_SELFHOST_PROFILE", "the selected shared profile admits explicit-plan pure-u8 leaf shared output only", "codegen")
    from .hia_scalar_leaf_native_shared import build_verified_native_scalar_leaf
    deadline = time.monotonic() + timeout_ms / 1000
    with tempfile.TemporaryDirectory(prefix="selfhost-leaf-build-", dir=self.store.root) as directory:
        output, query_directory = Path(directory) / "program.so", Path(directory) / "queries"
        linked = build_verified_native_scalar_leaf(program, output, machine_plan=machine_plan,
            manifest=self.producer.manifest, manifest_sha256=self.producer.selection.sha256,
            selected_producer=self.producer, timeout_seconds=min(60, deadline - time.monotonic()),
            query_directory=query_directory)
        data, object_bytes = output.read_bytes(), bytes.fromhex(linked["object_bytes_hex"])
        queries = [{"name": path.name, "sha256": sha256(path.read_bytes()).hexdigest(),
                    "artifact": self.store.put(path.read_bytes(), "machine-validation-query")}
                   for path in sorted(query_directory.glob("*.smt2"))]
    linked.pop("output", None)
    producer = self.producer.description()
    self.producer.check_receipt(linked["producer_receipt"], program, object_bytes, machine_plan=machine_plan)
    if (linked["object_sha256"] != sha256(object_bytes).hexdigest()
            or linked["artifact_sha256"] != sha256(data).hexdigest()
            or len(queries) != 5 or time.monotonic() >= deadline):
        reject("E_HIA_RECEIPT_BINDING", "shared object/final proof or original build deadline differs", "codegen")
    object_artifact = self.store.put(object_bytes, "build-object", {
        "schema": "hepta.hia.agent.build-object.v2", "core_sha256": program.sha256,
        "machine_plan_sha256": linked["machine_plan_sha256"], "installation": self.identities, "producer": producer})
    return data, {"schema": "hepta.hia.agent.selfhost-leaf-build.v1", "kind": "shared",
        "core_sha256": program.sha256, "input_sha256": program.input_sha256,
        "implementation_sha256": self.identities["backend_sha256"],
        "producer": producer, "producer_receipt": linked["producer_receipt"],
        "delivery_profile": DELIVERY,
        "build_deadline_met": True,
        "linked_receipt": self.store.json(linked, "selfhost-linked-receipt"),
        "linked_validation_queries": queries,
        "foreign_buffer_exports": [], "machine_plan_sha256": linked["machine_plan_sha256"],
        "object_artifact": object_artifact, "object_sha256": sha256(object_bytes).hexdigest(),
        "artifact_sha256": sha256(data).hexdigest(), "commands": linked["commands"]}


def validate_build(self, record, data, metadata, program):
    """Validate exact immutable build inputs, without inventing a receipt."""
    if any(record.get(name) != value for name, value in metadata.items()):
        reject("E_HIA_RECEIPT_BINDING", "build record differs from retained native metadata")
    if type(record.get("machine_plan")) is not dict:
        reject("E_HIA_RECEIPT_BINDING", "native leaf build lacks its explicit plan")
    from .hia_scalar_leaf_native import _frame
    _frame_bytes, plan_bytes, _export = _frame(program, record["machine_plan"])
    plan_sha256 = sha256(plan_bytes).hexdigest()
    built = record.get("native_build")
    expected_schema = ("hepta.hia.agent.build.v1" if self.producer is None else
                       "hepta.hia.agent.build.v3" if self._selfhost_leaf() else
                       "hepta.hia.agent.build.v2")
    if record.get("schema") != expected_schema:
        reject("E_HIA_RECEIPT_BINDING", "build receipt schema differs from the selected producer")
    if (type(built) is not dict or type(record.get("object_artifact")) is not dict
            or record["object_artifact"] != built.get("object_artifact")
            or record.get("object_sha256") != built.get("object_sha256")
            or built.get("core_sha256") != program.sha256
            or built.get("input_sha256") != program.input_sha256
            or built.get("implementation_sha256") != self.identities["backend_sha256"]
            or built.get("kind") != record["output_kind"]
            or built.get("foreign_buffer_exports") != record.get("foreign_buffer_exports", [])
            or built.get("artifact_sha256") != sha256(data).hexdigest()):
        reject("E_HIA_RECEIPT_BINDING", "build record differs from actual artifact bytes")
    object_bytes, object_metadata = self.store.get(record["object_artifact"], kind="build-object")
    expected_metadata = {"schema": "hepta.hia.agent.build-object.v1", "core_sha256": program.sha256,
        "machine_plan_sha256": built.get("machine_plan_sha256"), "installation": self.identities}
    if self.producer is not None:
        producer = self.producer.description()
        shared = self._selfhost_leaf()
        if (record.get("producer") != producer or built.get("producer") != producer
                or record["output_kind"] != ("shared" if shared else "object")
                or type(record["machine_plan"]) is not dict
                or record["codegen"]["kind"] != "explicit_scalar_leaf"
                or built.get("machine_plan_sha256") != plan_sha256
                or built.get("foreign_buffer_exports") != []
                or built.get("schema") != ("hepta.hia.agent.selfhost-leaf-build.v1" if shared
                                            else "hepta.hia.agent.selfhost-build.v1")):
            reject("E_HIA_RECEIPT_BINDING", "selfhost build does not match its selected producer profile")
        self.producer.check_receipt(built.get("producer_receipt"), program, object_bytes, machine_plan=record["machine_plan"])
        expected_metadata.update(schema="hepta.hia.agent.build-object.v2", producer=producer)
    if (object_metadata != expected_metadata or sha256(object_bytes).hexdigest() != record["object_sha256"]
            or record["object_artifact"]["sha256"] != record["object_sha256"]
            or record["output_kind"] == "object" and object_bytes != data):
        reject("E_HIA_RECEIPT_BINDING", "retained object differs from its exact build binding")
    return object_bytes


def execution_inputs(self, artifact, context=None):
    """Recover either side's exact subject from its immutable native metadata."""
    from .hia_agent_leaf_execution import (SUBJECT_SCHEMA, SUBJECT_KEYS, INPUT_SCHEMA,
                                               admit_inputs, source_identity)
    from .hia_compiler_producer import selected_compiler_producer
    if (not self._selfhost_execution() or selected_compiler_producer() is not self.producer
            or installation_manifest() != self.identities):
        reject("E_HIA_EXECUTION_PROFILE", "the original operator execution selection and installation are required", "execution")
    data, metadata, program = self._native(artifact, context)
    subject_ref = metadata.get("execution_subject")
    subject, _ = self.store.get_json(subject_ref, kind="selfhost-execution-subject")
    expected = {"schema": SUBJECT_SCHEMA,
        **{key: value for key, value in metadata.items() if key != "execution_subject"},
        "input_sha256": program.input_sha256, "final_image_sha256": sha256(data).hexdigest(),
        "native_build": subject.get("native_build") if type(subject) is dict else None}
    if (type(subject) is not dict or set(subject) != SUBJECT_KEYS or subject != expected
            or metadata.get("execution_profile") != EXECUTION):
        reject("E_HIA_EXECUTION_BINDING", "retained execution subject differs from native metadata", "execution")
    # This is a captured input descriptor, not a fabricated build-receipt
    # authority. The candidate still supplies its real build receipt; both
    # images independently retain their complete linked build inputs here.
    record = {"schema": "hepta.hia.agent.build.v3", **metadata, "native_build": subject["native_build"]}
    object_bytes = self._validate_native_build(record, data, metadata, program)
    check_shared_validation(self, record, program, object_bytes, data)
    inputs = {"schema": INPUT_SCHEMA, "execution_profile": EXECUTION,
        "subject_ref": subject_ref, "subject": subject, "core": program.as_dict(),
        "object_bytes_hex": object_bytes.hex(), "source_identity": source_identity()}
    admit_inputs(inputs, data, metadata["signatures"])
    return inputs


def run_execution(self, data, signatures, cases, *, execution_inputs, **options):
    from .hia_agent_runner import run_native_batch
    from .hia_agent_leaf_execution import MODE
    started = time.monotonic_ns()
    outcome = run_native_batch(data, signatures, cases, _mode=MODE,
                              _execution_inputs=execution_inputs, **options)
    queries = outcome.pop("_execution_queries", [])
    outcome["execution_queries"] = [{"name": row["name"], "sha256": row["sha256"],
        "artifact": self.store.put(row["data"], "machine-validation-query")} for row in queries]
    outcome["execution_subject"] = execution_inputs["subject_ref"]
    outcome["selfhost_execution_profile"] = EXECUTION
    outcome["wall_ns"] = str(max(int(outcome["wall_ns"]), time.monotonic_ns() - started))
    if int(outcome["wall_ns"]) >= int(options["timeout_ms"]) * 1_000_000:
        outcome["status"] = "budget_exceeded"
    return outcome


def check_execution_evaluation(self, evaluation, context):
    """Consume retained execution evidence; future loads always prove afresh."""
    from .hia_agent_leaf_execution import check_report
    measurements, _ = self.store.get_json(evaluation["measurements"], kind="measurements")
    workload, _ = self.store.get_json(context["workload"])
    subjects = {}
    for label in ("baseline", "candidate"):
        artifact = evaluation[label + "_artifact"]
        inputs = self._execution_inputs(artifact, context["ref"])
        subjects[label] = inputs["subject_ref"]
        data, _metadata, program = self._native(artifact, context["ref"])
        run = measurements.get("native_runs", {}).get(label, {})
        normal = run.get("normal")
        if (type(normal) is not dict or normal.get("status") != "returned"
                or normal.get("termination_confirmed") is not True or run.get("traps") != []
                or normal.get("execution_subject") != inputs["subject_ref"]
                or normal.get("selfhost_execution_profile") != EXECUTION):
            reject("E_HIA_EXECUTION_BINDING", "adoption lacks complete exact selfhost execution evidence", "adoption")
        queries = []
        for row in normal.get("execution_queries", []):
            raw, _ = self.store.get(row["artifact"], kind="machine-validation-query")
            queries.append({"name": row["name"], "sha256": row["sha256"], "data": raw})
        report = normal["report"]
        if (report.get("warmup") != int(workload["warmup_iterations"])
                or report.get("repetitions") != int(workload["repetitions"])):
            reject("E_HIA_EXECUTION_BINDING", "execution evidence differs from the frozen workload", "adoption")
        if not check_report(report, inputs, bytes.fromhex(inputs["object_bytes_hex"]),
                data, program, workload["cases"], queries, deadline_met=True):
            reject("E_HIA_EXECUTION_BINDING", "unproved execution cannot authorize adoption", "adoption")
    if (evaluation.get("selfhost_execution_profile") != EXECUTION
            or evaluation.get("execution_subjects") != subjects
            or measurements.get("selfhost_execution_profile") != EXECUTION
            or measurements.get("execution_subjects") != subjects
            or measurements.get("context") != context["ref"]
            or measurements.get("workload") != context["workload"]
            or any(measurements.get(label + "_artifact") != evaluation[label + "_artifact"]
                   for label in ("baseline", "candidate"))):
        reject("E_HIA_EXECUTION_BINDING", "evaluation does not bind both immutable execution subjects", "adoption")


def check_shared_validation(self, record, program, object_bytes, final_bytes):
    """Check the retained linked observation without granting execution."""
    from .hia_scalar_leaf_native_shared import PROFILE, _source_identity
    from .hia_program_selfhost import TARGET
    from .hia_safe_core_leaf_elf import LEAF_LAYOUT, bind_scalar_leaf_artifact
    built = record["native_build"]
    if (record.get("delivery_profile") != DELIVERY
            or built.get("delivery_profile") != DELIVERY
            or built.get("build_deadline_met") is not True):
        reject("E_HIA_RECEIPT_BINDING", "shared delivery identity or original build deadline differs")
    linked, _ = self.store.get_json(built.get("linked_receipt"), kind="selfhost-linked-receipt")
    expected = {"schema": "hepta.hia.native-scalar-leaf-shared-build.v1", "ok": True,
        "profile": PROFILE, "target": TARGET, "kind": "shared",
        "status": "independently_smt_validated_not_executed", "artifact_layout": LEAF_LAYOUT,
        "core_sha256": program.sha256, "input_sha256": program.input_sha256,
        "machine_plan_sha256": built["machine_plan_sha256"],
        "object_sha256": sha256(object_bytes).hexdigest(), "object_bytes": len(object_bytes),
        "object_bytes_hex": object_bytes.hex(), "artifact_sha256": sha256(final_bytes).hexdigest(),
        "artifact_bytes": len(final_bytes), "exports": sorted(program.scalar_entrypoints),
        "producer": self.producer.description(), "producer_receipt": built["producer_receipt"],
        "source_identity": _source_identity(), "commands": built.get("commands"),
        "flags": ["-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack", "-z", "relro",
                  "-z", "now", "--build-id=none", "--hash-style=both"],
        "claims": {"native_compiler_executed": True, "python_emitter_used": False,
            "fallback_used": False, "external_assembler_used": False, "external_linker_used": True,
            "explicit_complete_register_plan": True, "implicit_profitability_optimizer_used": False,
            "fresh_independent_actual_byte_validation": True, "generated_program_executed": False,
            "actual_loaded_bytes_observed": False, "serialized_receipt_authorizes_execution": False,
            "whole_worker_self_hosted": False, "whole_language_soundness_proved": False,
            "loaded_python_correspondence_proved": False, "mcp_profile_enabled": True,
            "production_activated": False}}
    if (type(linked) is not dict or any(linked.get(key) != value for key, value in expected.items())
            or "output" in linked or type(linked.get("validation")) is not dict):
        reject("E_HIA_RECEIPT_BINDING", "linked receipt differs from the retained object, final image or selected producer")
    from .hia_scalar_leaf_native import _inspect_object
    machine_text = _inspect_object(object_bytes, expected["exports"][0])
    if (linked.get("machine_text_sha256") != sha256(machine_text).hexdigest()
            or linked.get("machine_text_bytes") != len(machine_text)):
        reject("E_HIA_RECEIPT_BINDING", "retained leaf text facts differ from the actual object")
    validation = linked["validation"]
    try:
        binding = bind_scalar_leaf_artifact(object_bytes, final_bytes, expected["exports"][0])
    except ValueError as exc:
        reject("E_HIA_RECEIPT_BINDING", "retained selfhost shared bytes fail their independent layout: " + str(exc))
    if validation.get("image_binding") != binding["binding"]:
        reject("E_HIA_RECEIPT_BINDING", "linked proof does not bind the complete retained body and wrapper")
    self._check_machine_queries(built.get("linked_validation_queries"), validation)
    return validation


def check_shared_build(self, ref, record, program, object_bytes, final_bytes):
    from .hia_selfhost_leaf_proof import consume
    validation = check_shared_validation(self, record, program, object_bytes, final_bytes)
    built = record["native_build"]
    subject = {"candidate_core_sha256": program.sha256,
               "native_artifact": record["native_artifact"], "build_receipt": ref}
    evidence = {"method": LEAF_METHOD, "outcome": "proved",
        "profile": validation.get("profile"), "service_profile": LEAF_SERVICE_PROFILE,
        "delivery_profile": DELIVERY,
        "artifact_binding": self._native_refinement_binding(subject, record, program, object_bytes, final_bytes),
        "source_identity": validation.get("source_identity"),
        "checker_sha256": digest(validation.get("source_identity")),
        "solver": validation.get("solver"), "validation": validation,
        "deadline_met": built["build_deadline_met"]}
    consume("proved", subject, evidence)


def independent_refinement(self, args, program, context):
    from .hia_safe_core import (ARTIFACT_PROFILE, ARTIFACT_OBLIGATIONS, SafeCoreRejected,
        _profile, _checker_source_identity, validate_safe_core_artifact)
    selected_shared = self._selfhost_leaf()
    method, service_profile, artifact_profile, domain = (
        SAFE_CORE_METHOD, SAFE_CORE_SERVICE_PROFILE, ARTIFACT_PROFILE, SAFE_CORE_DOMAIN)
    validation_options = {}
    if selected_shared:
        from .hia_safe_core import LEAF_ARTIFACT_PROFILE
        from .hia_safe_core_leaf_elf import LEAF_LAYOUT
        method, service_profile, artifact_profile, domain = (
            LEAF_METHOD, LEAF_SERVICE_PROFILE,
            LEAF_ARTIFACT_PROFILE, LEAF_DOMAIN)
        validation_options["artifact_layout"] = LEAF_LAYOUT
    subject = args["subject"]
    built, final_bytes, object_bytes, retained = self._build_inputs(
        subject["build_receipt"], args["context"], subject["native_artifact"])
    if retained.sha256 != program.sha256:
        reject("E_HIA_RECEIPT_BINDING", "retained machine subject differs from the requested Core", "verification")
    identity = _checker_source_identity()
    evidence = {"method": method, "profile": artifact_profile,
        "service_profile": service_profile,
        "artifact_binding": self._native_refinement_binding(subject, built, program, object_bytes, final_bytes),
        "source_identity": identity, "checker_sha256": digest(identity), "solver": None,
        "validation": None, "queries": [], "deadline_met": False}
    if selected_shared:
        evidence["delivery_profile"] = DELIVERY

    def finish(status, reason=None):
        evidence["outcome"] = status
        if reason is not None:
            evidence["reason"] = reason
        return status, domain, evidence

    if built["output_kind"] != "shared" or built["native_build"].get("foreign_buffer_exports") != []:
        return finish("unsupported", "Agent machine validation admits final shared ELF with scalar entries only")
    try:
        if selected_shared:
            from .hia_scalar_leaf_native_shared import _admit
            _admit(program, built["machine_plan"])
        else:
            _profile(program, foreign_buffer_exports=())
    except SafeCoreRejected as exc:
        return finish("unsupported", str(exc))
    except ValueError as exc:
        if not selected_shared:
            raise
        return finish("unsupported", str(exc))
    remaining = min(60000, self._remaining_ms(context))
    if remaining < 100:
        return finish("unknown", "less than the minimum 100 ms remains in the frozen verification budget")
    status, reason = "unknown", None
    with tempfile.TemporaryDirectory(prefix="machine-proof-", dir=self.store.root) as directory:
        query_directory = Path(directory) / "queries"
        try:
            evidence["validation"] = validate_safe_core_artifact(program, object_bytes, final_bytes,
                timeout_ms=remaining, query_directory=query_directory, **validation_options)
            status = "proved"
        except SafeCoreRejected as exc:
            evidence["validation"] = exc.validation
            counterexample = exc.counterexample
            violation_names = {name for name, expected in ARTIFACT_OBLIGATIONS if expected == "unsat"}
            if (type(counterexample) is dict and counterexample.get("obligation") in violation_names
                    and type(exc.validation) is dict and exc.validation.get("status") == "refuted"):
                status = "refuted"
                evidence["counterexample"] = counterexample
            reason = str(exc)
        except ValueError as exc:
            status, reason = "unsupported", str(exc)
        validation = evidence["validation"]
        if validation is not None:
            evidence["solver"] = validation["solver"]
        for path in sorted(query_directory.glob("*.smt2")):
            data = path.read_bytes()
            evidence["queries"].append({"name": path.name, "sha256": sha256(data).hexdigest(),
                "artifact": self.store.put(data, "machine-validation-query")})
    evidence["deadline_met"] = self._remaining_ms(context) > 0
    if not evidence["deadline_met"]:
        status, reason = "unknown", "the frozen context deadline expired before proof publication"
    return finish(status, reason)


def check_native_refinement_evidence(self, evidence, subject, context, program):
    if subject.get("kind") != "native_artifact":
        reject("E_HIA_PROOF_SCOPE", "independent machine evidence requires its exact native subject", "verification")
    built, final_bytes, object_bytes, retained = self._build_inputs(
        subject["build_receipt"], context, subject["native_artifact"])
    expected = self._native_refinement_binding(subject, built, retained, object_bytes, final_bytes)
    method = LEAF_METHOD if self._selfhost_leaf() else SAFE_CORE_METHOD
    if (evidence.get("method") != method or program.sha256 != retained.sha256
            or evidence.get("artifact_binding") != expected):
        reject("E_HIA_PROOF_SCOPE", "machine evidence differs from retained Core/object/final build bytes", "verification")
    validation = evidence.get("validation")
    if type(validation) is dict:
        if self._selfhost_leaf():
            from .hia_safe_core_leaf_elf import bind_scalar_leaf_artifact as binder
        else:
            from .hia_safe_core_elf import bind_final_artifact as binder
        binding = binder(object_bytes, final_bytes, retained.as_dict()["functions"][0]["name"])
        if validation.get("image_binding") != binding["binding"]:
            reject("E_HIA_PROOF_SCOPE", "machine proof's ELF binding differs from the actual retained bytes", "verification")
    self._check_machine_queries(evidence.get("queries"), validation)
