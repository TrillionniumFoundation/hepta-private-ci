# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""One normal admission for the already-qualified Q147 integer Core.

This creates a fresh code lease inside the same authority used for parameter
transactions. It does not copy a historical lease or accept historical quality.
The one zero-valued admission case is separate from both real owner preflights.
"""
from hashlib import sha256
from pathlib import Path
import json
import os
import struct
import threading

import preflight_contract_v12 as layout
import preflight_transaction_contract_v13 as contract


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def save(path, value):
    raw = value if type(value) is bytes else wire(value) + b"\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def actual_origin(service):
    from hepta import hia_native_byte_abi as abi
    from hepta import hia_byte_wrapper_selection as selection
    from hepta import hia_agent_service as service_module
    from hepta.hia_agent_contract import installation_manifest
    need(type(service) is service_module.HIAAgentService
         and threading.current_thread() is threading.main_thread()
         and threading.active_count() == 1, "ordinary single-controller authority")
    need(all(name not in os.environ for name in contract.REQUIRED_ABSENT_SELECTORS),
         "actual selector absence; no fallback or override")
    for module in (abi, selection, service_module):
        name = module.__name__.rsplit(".", 1)[-1]
        need(sha256(Path(module.__file__).read_bytes()).hexdigest() == contract.PRIMARY_MODULE_PINS[name],
             "actual fixed source identity: " + name)
    need(selection.selected_byte_wrapper(vars(abi)) is None
         and selection.active_byte_wrapper() is None
         and selection.native_implementation_identity(vars(abi)) == b""
         and installation_manifest() == service.identities == contract.INSTALLATION
         and all(getattr(service, key) is None for key in contract.DEFAULT_SERVICE_COMPONENTS),
         "actual fixed reference ABI, installation and service scope")
    return {"installation": contract.INSTALLATION, "selected_owner": None,
            "active_owner": None, "native_identity_hex": "", "selectors_modified": False}


def admission_observations(measurements, evaluated, session, built, image, certificate):
    need(measurements["context"] == session.context
         and measurements["planned_workload_complete"] is True
         and measurements["planned_cases"] == 1 and measurements["outcome"] == "unchanged"
         and measurements["baseline_artifact"] == measurements["candidate_artifact"]
             == built["native_artifact"]
         and evaluated["planned_workload_complete"] is True
         and evaluated["outcome"] == "unchanged", "complete same-code admission")
    expected = {0: ("readbuf", len(image), sha256(image).hexdigest()),
                1: ("mutbuf", 640, sha256(certificate).hexdigest())}
    records = []
    for role in ("baseline", "candidate"):
        native = measurements["native_runs"][role]["normal"]
        reference = measurements["reference_runs"][role]
        nr, rr = native["report"], reference["report"]
        need(native["termination_confirmed"] is True and native["status"] == "returned"
             and reference["termination_confirmed"] is True and reference["status"] == "returned",
             "confirmed original native and VM children")
        for record in (nr, rr):
            need(record["complete"] is True and record["planned_cases"] == record["completed_cases"] == 1
                 and record["warmup"] == 0 and record["repetitions"] == 1
                 and len(record["observations"]) == 1, "single admission case without hidden repetitions")
        need(nr["measured_calls"] == 1 and rr["native_code_executed"] is False
             and nr["artifact_sha256"] == contract.NATIVE_SHA256
             and rr["artifact_sha256"] == contract.CORE_SHA256,
             "actual child code identities and counts")
        no, ro = nr["observations"][0], rr["observations"][0]
        for observation in (no, ro):
            need(observation["status"] == "returned" and observation["values"] == [0],
                 "actual native/VM admission return")
            rows = observation["buffers"]
            need(len(rows) == 3 and [item["argument"] for item in rows] == [0, 1, 2],
                 "complete three snapshot results")
            for index, (kind, length, digest) in expected.items():
                need(rows[index]["kind"] == kind and rows[index]["byte_length"] == length
                     and rows[index]["sha256"] == digest, "complete input and zero-norm certificate")
            need(rows[2]["kind"] == "mutbuf" and rows[2]["byte_length"] == 8192,
                 "complete bounded workspace")
        need(no["buffers"] == ro["buffers"], "native and VM full-buffer observations")
        records.append({"role": role, "native": no, "VM": ro,
                        "native_child_status": native["status"], "VM_child_status": reference["status"]})
    return {"normal_preflight_admission_native_calls": 2,
            "normal_preflight_admission_VM_cases": 2,
            "synthetic_zero_case_only": True, "parameter_writes": 0,
            "real_endpoint_gate_evaluations": 0, "rows": records}



def fixed_path_session_class(Session, service, root, documents, out):
    """Use two pre-staged ordinary files inside the unchanged input root.

    Only these exact workload/Core bytes use path import. All small Session
    inputs keep the original inline API; no root or schema limit is extended.
    """
    root, out = Path(root), Path(out)
    need(root.is_absolute() and root == root.resolve(strict=True),
         "fixed canonical campaign root")
    input_root = (root / "inputs").resolve(strict=True)
    need(tuple(service.artifact_roots) == (input_root,),
         "unchanged single authorized input root")
    need(set(documents) == {"WORKLOAD.json", "CORE.json"}
         and all(type(value) is bytes for value in documents.values()),
         "two exact frozen path documents")
    frozen = tuple((name, bytes(documents[name])) for name in ("WORKLOAD.json", "CORE.json"))
    need([len(raw) for _, raw in frozen] == [141225, 70153],
         "fixed workload/Core extents")
    paths = tuple((input_root / "preflight_admission" / name, raw) for name, raw in frozen)

    class FixedPathSession(Session):
        def artifact(self, content):
            raw = content.encode("utf-8") if type(content) is str else wire(content)
            for path, expected in paths:
                if raw == expected:
                    source = {"kind": "path", "path": str(path),
                              "expected_sha256": sha256(raw).hexdigest(),
                              "max_bytes": len(raw)}
                    result = self.client.result("hia_artifact", self.arguments(
                        context=False, artifact_profile=self.profiles["artifact"],
                        source=source))
                    need(result["artifact"]["sha256"] == source["expected_sha256"]
                         and result["byte_length"] == str(len(raw))
                         and result["content_admitted_as_program"] is False
                         and result["execution_authority_granted"] is False,
                         "issued path artifact must retain exact bytes and no execution authority")
                    save(out / (path.name + ".CAPTURE.json"), {
                        "schema": "hepta.wsp.fixed-preflight-path-capture.v1",
                        "source": source, "result": result})
                    return result["artifact"]
            need(len(raw) <= 65536,
                 "unregistered oversized content cannot use a path fallback")
            return super().artifact(content)

    return FixedPathSession


def admit_preflight_code(service, call, journal, root, out, protocol):
    from tools.hia_agent_native_qualification import Session, ToolClient
    root, out = Path(root), Path(out)
    out.mkdir(mode=0o700)
    before = actual_origin(service)
    save(out / "ORIGIN_BEFORE.json", before)
    need(protocol["preflight_admission_budget"] == {
        "max_candidates": 1, "max_memory_bytes": "536870912", "max_model_tokens": 0,
        "max_native_wall_ms": 1000, "max_total_wall_ms": 10000},
        "fixed separate normal code-admission budget")
    image = layout.pack_fixture_image(bytes(4324 * 8), bytes(4324 * 8), bytes(147 * 8))
    certificate = struct.pack("<14Q", layout.CERT_MAGIC, 1, 0, 4324, 4177, 147, 147,
                              66, 2148, 4224, 0, (1 << 64) - 1, 0, 0) + bytes(66 * 8)
    need(len(image) == 70424 and len(certificate) == 640, "fixed synthetic admission extents")
    workload = {"schema": "hepta.hia.agent.workload.v2",
        "foreign_buffer_exports": [{"function": contract.ENTRY, "max_buffer_bytes": 70424}],
        "cases": [{"function": contract.ENTRY, "arguments": [{"bytes_hex": image.hex()},
             {"byte_length": 640, "fill_byte": 165}, {"byte_length": 8192, "fill_byte": 90}],
             "expected": {"status": "returned", "values": [0]}}],
        "warmup_iterations": 0, "repetitions": 1}
    save(out / "WORKLOAD.json", wire(workload))
    save(out / "EXPECTED_ZERO_CERTIFICATE.u64le", certificate)
    core = (root / "candidate/q147_exact_preflight_v12.core.json").read_bytes()
    need(sha256(core).hexdigest() == contract.CORE_SHA256 and wire(json.loads(core)) == core,
         "original canonical qualified Core, exact bytes")
    PathSession = fixed_path_session_class(Session, service, root,
        {"WORKLOAD.json": wire(workload), "CORE.json": core}, out)
    session = PathSession(ToolClient(call, journal=journal), prefix=protocol["campaign"] + "-preflight")
    need(session.catalog_sha256 == contract.INSTALLATION["catalog_sha256"], "actual ordinary catalog")
    session.freeze(workload, budget=protocol["preflight_admission_budget"])
    program = session.import_program(core.decode(), format="core-json")
    verified = session.verify(program)
    need(all(row["status"] == "proved" for row in verified["checks"]), "normal Core admission")
    built = session.emit(program, receipts=[verified["verification_receipt"]])
    encoded = session.encoding(program, built)
    need(all(row["status"] == "proved" for row in encoded["checks"]), "normal encoding proof")
    receipts = [verified["verification_receipt"], encoded["verification_receipt"]]
    raw, metadata, loaded = service._native(built["native_artifact"])
    need(pin(raw) == {"bytes": contract.NATIVE_BYTES, "sha256": contract.NATIVE_SHA256}
         and metadata["context"] == session.context and loaded.sha256 == contract.CORE_SHA256
         and metadata["core_sha256"] == contract.CORE_SHA256
         and metadata["output_kind"] == "shared"
         and metadata["signatures"] == {contract.ENTRY: contract.SIGNATURE}
         and metadata["foreign_buffer_exports"] == [[contract.ENTRY, 70424]],
         "actual compiled qualified image and unchanged three-loan ABI")
    for label, value in (("CORE_ADMISSION.json", verified), ("EMIT.json", built),
                         ("ENCODING_CHECK.json", encoded), ("NATIVE_METADATA.json", metadata)):
        save(out / label, value)
    evaluated = session.evaluate(built, built, receipts=receipts)
    save(out / "EVALUATE_RESULT.json", evaluated)
    retained = {}
    for name in ("evaluation_receipt", "measurements", "full_cost_ledger"):
        original = session.read(evaluated[name])
        save(out / (name.upper() + ".json"), original)
        retained[name] = json.loads(original)
    observed = admission_observations(retained["measurements"], evaluated, session, built, image, certificate)
    save(out / "ACTUAL_ADMISSION_COUNTS.json", observed)
    adopted = session.client.result("hia_adopt", session.arguments(
        target_slot=protocol["preflight_target_slot"], expected_current={"generation": "0", "epoch": "0"},
        candidate_artifact=built["native_artifact"], evaluation_receipt=evaluated["evaluation_receipt"],
        verification_receipts=receipts))
    save(out / "CODE_ADOPTION.json", adopted)
    lease = service.acquire_slot(protocol["preflight_target_slot"])
    need(wire(service._lease(lease)) == wire(lease) and lease["artifact"] == built["native_artifact"]
         and lease["generation"] == adopted["current"]["generation"], "new retained original norm-code lease")
    save(out / "CODE_LEASE.json", lease)
    after = actual_origin(service)
    save(out / "ORIGIN_AFTER.json", after)
    return {"lease": lease, "observations": observed, "context": session.context,
            "actual_native": pin(raw), "actual_core_sha256": loaded.sha256,
            "same_authority": True, "prior_owner_or_lease_adopted": False}

