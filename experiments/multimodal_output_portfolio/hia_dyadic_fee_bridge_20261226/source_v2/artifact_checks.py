"""Fresh producer bytes, independent proof, and explicit semantic mutants."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program_native import emit_program_machine, compile_program_machine
from hepta.hia_safe_core import (
    ARTIFACT_OBLIGATIONS, ARTIFACT_PROFILE_V4, SafeCoreRejected,
    _checker_source_identity, _profile, validate_safe_core_artifact)
from hepta.hia_safe_core_x64 import SafeCoreMachineRejected, decode
from mutations import mutate
from probe_sources import positive_sources, source_refusals, decoder_refusals
from retention import raw_write, json_write, failure

def complete_proof(report, checked, obj, final):
    expected = {"core_sha256": checked.sha256, "input_sha256": checked.input_sha256,
        "object_sha256": sha256(obj).hexdigest(), "final_image_sha256": sha256(final).hexdigest(),
        "entry_symbol": checked.as_dict()["functions"][0]["name"], "foreign_buffer_exports": []}
    rows = report.get("obligations")
    if (report.get("ok") is not True or report.get("complete") is not True
            or report.get("status") != "smt_validated"
            or report.get("profile") != ARTIFACT_PROFILE_V4
            or report.get("validation_mode") != "independent_supplied_bytes"
            or report.get("subject") != expected or type(rows) is not list
            or tuple((r.get("name"), r.get("result"), r.get("expected")) for r in rows)
                != tuple((n, e, e) for n, e in ARTIFACT_OBLIGATIONS)):
        raise ValueError("the complete fresh independent proof contract differs")

def capture_image(path, image):
    raw_write(path / "candidate.o", image.object_bytes)
    raw_write(path / "candidate.text.bin", image.text_bytes)
    metadata = asdict(image)
    metadata.pop("object_bytes")
    metadata.pop("text_bytes")
    return json_write(path / "emission.json", metadata)

def compile_retained(path, checked, image, linker):
    commands = []
    try:
        return compile_program_machine(image, program=checked, output=path / "program.so",
            kind="shared", linker=linker, command_log=commands,
            parent_death_guard=True, timeout_seconds=15)
    finally:
        # A failed producer call still leaves all commands returned by its own logger.
        json_write(path / "link_commands.json", commands)

def prove(store, path, checked, obj, final, *, negative=False):
    store.reserve("independent_proof")
    try:
        report = validate_safe_core_artifact(checked, obj, final,
            profile_version=4, timeout_ms=15000, query_directory=path / "queries")
    except BaseException as exc:
        json_write(path / "proof_failure.json", failure(exc))
        store.event("proof_failed", name=path.name, failure=failure(exc))
        if (negative and isinstance(exc, SafeCoreRejected)
                and type(exc.counterexample) is dict
                and exc.counterexample.get("obligation") ==
                    "core_to_final_image_return_abort_and_caller_bytes"
                and type(exc.validation) is dict
                and exc.validation.get("status") == "refuted"):
            return {"status": "semantic_refutation", "failure": failure(exc)}
        raise
    json_write(path / "proof.json", report)
    store.event("proof_returned", name=path.name, report=report)
    if negative:
        raise ValueError("fixed semantically wrong bytes passed the checker")
    complete_proof(report, checked, obj, final)
    return report

def build_positives(store, source_root, linker):
    artifacts = {}
    for name, source, arity, result_type in positive_sources(source_root):
        path = store.root / "positive" / name
        path.mkdir(parents=True)
        raw_write(path / "source.hia", source.encode())
        checked = store.call("assemble", lambda: assemble_program(source),
            lambda value: json_write(path / "core.json", value.as_dict()))
        image = store.call("emit", lambda: emit_program_machine(checked),
            lambda value: capture_image(path, value))
        # compile_program_machine performs one additional internal canonical emit.
        compiled = store.call("compile_with_reemit",
            lambda: compile_retained(path, checked, image, linker),
            lambda value: json_write(path / "compilation.json", value))
        final = (path / "program.so").read_bytes()
        raw_write(path / "returned_final.bin", final)
        if compiled.get("artifact_sha256") != sha256(final).hexdigest():
            raise ValueError("final bytes differ from returned producer identity")
        proof = prove(store, path, checked, image.object_bytes, final)
        artifacts[name] = {"checked": checked, "object": image.object_bytes,
                          "final": final, "proof": proof, "arity": arity,
                          "result_type": result_type}
    if len(artifacts) != 7:
        raise ValueError("positive artifact count differs")
    return artifacts

def check_refusals(store):
    rows = []
    for name, source, version in source_refusals():
        store.event("source_refusal_intent", name=name, source=source, profile=version)
        path = store.root / "structural" / name
        checked = store.call("assemble_for_refusal", lambda: assemble_program(source),
            lambda value: json_write(path / "core_returned.json", value.as_dict()))
        store.reserve("profile_refusal", 1 << 20)
        try:
            returned = _profile(checked, profile_version=version)
        except SafeCoreRejected as exc:
            row = {"name": name, "stage": "safe_core_profile", "failure": failure(exc)}
            store.event("source_refusal_returned", **row)
            rows.append(row)
        else:
            store.event("source_refusal_unexpected_accept", name=name, returned=returned)
            raise ValueError("expected structural refusal")
    for name, data, enabled in decoder_refusals():
        store.event("decoder_refusal_intent", name=name, hex=data.hex(), enabled=enabled)
        store.reserve("decoder_refusal", 1 << 20)
        try:
            returned = decode(data, constant_shr32_forms=enabled)
        except SafeCoreMachineRejected as exc:
            row = {"name": name, "stage": "independent_decoder", "failure": failure(exc)}
            store.event("decoder_refusal_returned", **row)
            rows.append(row)
        else:
            store.event("decoder_refusal_unexpected_accept", name=name,
                        returned={str(k): asdict(v) for k, v in returned.items()})
            raise ValueError("expected decoder refusal")
    if len(rows) != 15:
        raise ValueError("fixed structural refusal count differs")
    json_write(store.root / "STRUCTURAL_REFUSALS.json", rows)
    return rows

def check_mutants(store, artifacts):
    rows = []
    for kind, name in (("mul_to_add", "multiply_u64"), ("literal9_to10", "shr_9"),
                       ("le_to_lt", "risk_budget_general")):
        path = store.root / "negative" / kind
        path.mkdir(parents=True)
        original = artifacts[name]
        store.event("mutation_intent", kind=kind, original=name)
        obj, final, metadata = mutate(kind, original["object"], original["final"], name)
        raw_write(path / "mutant.o", obj)
        raw_write(path / "mutant.so", final)
        json_write(path / "mutation.json", metadata)
        store.event("mutation_returned", kind=kind, metadata=metadata)
        rows.append(prove(store, path, original["checked"], obj, final, negative=True))
    json_write(store.root / "SEMANTIC_REFUTATIONS.json", rows)
    return rows
