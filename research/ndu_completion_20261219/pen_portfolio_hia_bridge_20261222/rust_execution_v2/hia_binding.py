"""Join ten retained HIA reports and the accepted ELF; never call the HIA service."""
from pathlib import Path
from hashlib import sha256
import json
import byte_inputs as bio

ROOT = Path("/home/qian-qi/.cache/ndu-pen-portfolio-hia-282018167c22-v1")
SOURCE = ROOT / "source_v2"
ACCEPTED = ROOT / "transport_v2/HIA_ACCEPTED.json"
ELF = ROOT / "source_v1/libpen_portfolio_select_v1.so"
LOADER = "/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2"
INSTALLATION = {
    "catalog_sha256": "61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8",
    "backend_sha256": "929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe",
    "worker_sha256": "7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642",
}
PROFILE = "697defc1481eceb601c23d14c7f15013dbb2b94fe1cc1a3de75eb44f572ac28d"


def digest(value, size=64):
    return type(value) is str and len(value) == size and set(value) <= set("0123456789abcdef")


def fixed_pin(value, cap):
    bio.require(type(value) is dict and set(value) == {"bytes", "sha256"} and
        type(value["bytes"]) is int and 0 < value["bytes"] <= cap and digest(value["sha256"]) and
        value["sha256"] != "0" * 64, "bounded_nonempty_actual_pin")
    return value


def reference(value, context=False):
    keys = {"id", "sha256"} if context else {"id", "sha256", "uri"}
    bio.require(type(value) is dict and set(value) == keys and digest(value["sha256"]) and
        type(value["id"]) is str and 0 < len(value["id"]) <= 128,
        "actual_original_HIA_reference")
    if not context:
        bio.require(type(value["uri"]) is str and value["uri"].startswith("hia://artifacts/") and
                    len(value["uri"]) <= 256, "original_retained_artifact_uri")
    return value


def inputs(authority, plan):
    binding = authority["hia"]
    bio.require(type(binding) is dict and set(binding) ==
        {"accepted_input", "elf", "loader", "publication"} and digest(binding["publication"], 40),
        "Root_completed_HIA_binding_required")
    expected = {
        str(ACCEPTED): fixed_pin(binding["accepted_input"], 1024 ** 2),
        str(ELF): fixed_pin(binding["elf"], 262144),
        LOADER: fixed_pin(binding["loader"], 1024 ** 2),
        **plan["runtime_fixed"],
    }
    bio.require(len(expected) == 6 and len(plan["runtime_fixed"]) == 3 and
        plan["hia_paths"] == {"accepted": str(ACCEPTED), "elf": str(ELF), "loader": LOADER},
        "six_fixed_machine_runtime_inputs")
    return expected


def exact_request(template, actual, aliases, source_pins):
    if type(template) is dict and set(template) == {"$bind"}:
        bio.require(actual == aliases[template["$bind"]], "exact_prior_HIA_response_reference")
    elif type(template) is dict and set(template) == {"$full_utf8_blob"}:
        bio.require(type(actual) is str, "original_full_UTF8_request")
        data = actual.encode("utf-8")
        bio.require({"bytes": len(data), "sha256": sha256(data).hexdigest()} ==
            source_pins[template["$full_utf8_blob"]], "complete_fixed_HIA_input_bytes")
    elif type(template) is dict:
        bio.require(type(actual) is dict and set(actual) == set(template), "exact_HIA_request_fields")
        for name, value in template.items():
            exact_request(value, actual[name], aliases, source_pins)
    elif type(template) is list:
        bio.require(type(actual) is list and len(actual) == len(template), "exact_HIA_request_array")
        for left, right in zip(template, actual):
            exact_request(left, right, aliases, source_pins)
    else:
        bio.require(type(actual) is type(template) and actual == template, "fixed_HIA_request_literal")


def proof(result, request, aliases, native):
    claims = ["encoding_check", "lowering_refinement"] if native else ["core_admission", "behavior_equivalence"]
    bio.require(result["candidate"] == aliases["candidate"] and result["adopted"] is False and
        result["subject"] == request["subject"] and [c["claim"] for c in result["checks"]] == claims,
        "same_candidate_subject_and_two_required_claims")
    for c in result["checks"]:
        subject = c["subject"]
        bio.require(c["schema"] == "hepta.hia.agent.proof-result.v1" and c["status"] == "proved" and
            c["execution_authority_granted"] is False and c["global_safety_proved"] is False and
            c["profile"] == c["validator"] == request["validation_profile"] and
            c["checker"]["installation"] == INSTALLATION and
            type(c["assumptions"]) is list and type(c["unproved_obligations"]) is list and
            subject["candidate"] == aliases["candidate"] and subject["context"] == aliases["context"] and
            subject["base_program"] == aliases["retained.authored_core"] and
            subject["candidate_core_sha256"] == aliases["candidate"]["sha256"] and
            subject["base_core_sha256"] == subject["candidate_core_sha256"] and
            subject["target_profile"] == aliases["target_profile"],
            "complete_exact_machine_proof_with_retained_limitations")
        reference(c["evidence_artifact"])
        reference(c["assumptions_artifact"])
        if native:
            bio.require(subject["kind"] == "native_artifact" and
                subject["native_artifact"] == aliases["build.native_artifact"] and
                subject["build_receipt"] == aliases["build.receipt"] and
                subject["backend_profile"] == request["subject"]["backend_profile"],
                "proof_bound_to_exact_final_ELF_and_build")
        else:
            bio.require(subject["kind"] == "core", "core_proof_subject")
        if c["claim"] == "behavior_equivalence":
            bio.require(c["checker"]["method"] == "canonical_core_identity", "authored_Core_identity")
        if c["claim"] == "lowering_refinement":
            bio.require(c["checker"]["method"] == "independent_safe_core_machine_validation" and
                c["checker"]["name"] == "hepta.hia_safe_core.validate_safe_core_artifact" and
                c["checker"]["auxiliary_checker_sha256"] ==
                    "c5dc044607db861e68d6139a0d38a8195e15e235e6df787e6b67ee8d1e22e11e",
                "same_existing_independent_machine_checker")
    return reference(result["verification_receipt"])


def admit(raw, result, plan, authority, deadline):
    data = json.loads(raw[str(ACCEPTED)])
    templates = json.loads(raw[str(SOURCE / "HIA_REQUEST_TEMPLATES.json")])["requests"]
    bio.require(type(data) is dict and set(data) == {"schema", "operations"} and
        data["schema"] == "hepta.pen-hia.accepted-original-reports.v1" and
        type(data["operations"]) is list and len(data["operations"]) == len(templates) == 10,
        "ten_complete_original_HIA_operations")
    epoch = plan["hia_context_epoch"]
    bio.require(epoch["epoch"] == 2 and len(epoch["retained_operations"]) == 5,
        "fixed_second_context_with_five_retained_operations")
    aliases, seen_jobs, summaries = {}, set(), []
    for expected, row in zip(templates, data["operations"]):
        bio.check_time(deadline)
        bio.require(type(row) is dict and set(row) ==
            {"sequence", "tool", "request", "operation", "report", "Root_terminal", "origin"} and
            type(row["sequence"]) is int and row["sequence"] == expected["sequence"] and
            row["tool"] == expected["tool"], "fixed_original_HIA_operation_order")
        exact_request(expected["args_template"], row["request"], aliases, plan["hia_source_pins"])
        operation, report, terminal, origin = (row[k] for k in
            ("operation", "report", "Root_terminal", "origin"))
        bio.require(type(operation) is dict and set(operation) ==
            {"host", "job_id", "report_artifact", "request_sha256"} and
            type(operation["host"]) is str and 0 < len(operation["host"]) <= 64 and
            type(operation["job_id"]) is str and 0 < len(operation["job_id"]) <= 128 and
            digest(operation["request_sha256"]), "retained_actual_async_operation")
        key = (operation["host"], operation["job_id"])
        bio.require(key not in seen_jobs, "distinct_original_operation_identity")
        seen_jobs.add(key)
        bio.require(type(terminal) is dict and set(terminal) == {"host", "job_id", "request_sha256",
            "exit_code", "complete", "durable", "terminal", "stdout_eof", "stderr_eof",
            "cancelled", "timed_out", "stream_errors", "truncated"} and
            all(terminal[k] == operation[k] for k in ("host", "job_id", "request_sha256")) and
            type(terminal["exit_code"]) is int and terminal["exit_code"] == 0 and
            all(terminal[k] is True for k in ("complete", "durable", "terminal", "stdout_eof", "stderr_eof")) and
            all(terminal[k] is False for k in ("cancelled", "timed_out", "truncated")) and
            terminal["stream_errors"] == [], "Root_accepted_complete_original_operation")
        bio.require(type(origin) is dict and set(origin) == {"publication", "path", "pin"} and
            origin["publication"] == authority["hia"]["publication"] and
            type(origin["path"]) is str and 0 < len(origin["path"]) <= 512 and
            not Path(origin["path"]).is_absolute() and ".." not in Path(origin["path"]).parts,
            "Root_bound_full_original_completion_publication")
        fixed_pin(origin["pin"], 4 * 1024 ** 2)
        bio.require(report["schema"] == "hia-agent-worker-report-v1" and report["complete"] is True and
            report["tool"] == row["tool"][2:] and report["request_sha256"] == operation["request_sha256"] and
            report["profile_sha256"] == PROFILE and all(report[k] == v for k, v in INSTALLATION.items()) and
            report["response"]["contract_version"] == "hepta.hia.agent-native.v1" and
            report["response"]["status"] == "completed" and
            type(report["response"]["request_id"]) is str and report["response"]["request_id"],
            "full_original_worker_report_identity")
        value, i = report["response"]["result"], row["sequence"]
        if i <= 5:
            saved = epoch["retained_operations"][i - 1]
            bio.require(operation == saved["operation"] and report == saved["report"] and
                origin["path"] == saved["origin_path"] and origin["pin"] == saved["origin_pin"],
                "reuse_five_exact_completed_retentions_without_new_calls")
            ref = reference(value["artifact"])
            expected_pin = plan["hia_source_pins"][expected["args_template"]["source"]["text"]["$full_utf8_blob"]]
            bio.require(ref["sha256"] == expected_pin["sha256"] and value["byte_length"] ==
                str(expected_pin["bytes"]) and value["content_admitted_as_program"] is False and
                value["execution_authority_granted"] is False, "exact_retained_HIA_source_artifact")
            aliases[expected["bind_response_as"]] = ref
        elif i == 6:
            bio.require(value["context_is_execution_authority"] is False and
                value["resource_reservation_held"] is False and
                value["compiler_profile"] == row["request"]["compiler_profile"] and
                value["target_profile"] == row["request"]["target_profile"], "actual_original_context")
            aliases["context"] = reference(value["context"], context=True)
            bio.require(aliases["context"]["id"] != epoch["previous_context"]["id"],
                "new_context_does_not_replay_expired_context")
            aliases["target_profile"] = value["target_profile"]
        elif i == 7:
            bio.require(value["core_admitted"] is True and value["adopted"] is False and
                value["behavior_equivalence_proved"] is False, "actual_imported_candidate")
            aliases["candidate"] = reference(value["candidate"])
            bio.require(aliases["candidate"]["id"] != epoch["previous_candidate"]["id"],
                "new_candidate_belongs_to_second_context_chain")
        elif i in (8, 10):
            aliases["core_verification" if i == 8 else "native_verification"] = \
                proof(value, row["request"], aliases, i == 10)
        else:
            bio.require(value["candidate"] == aliases["candidate"] and value["adopted"] is False and
                value["backend_profile"] == row["request"]["backend_profile"] and
                value["target_profile"] == aliases["target_profile"] and value["codegen_backend"] == "hia-direct" and
                value["external_assembler_used"] is False and value["llvm_codegen_used"] is False and
                value["linker_used"] is True and value["native_execution_observed"] is False,
                "actual_canonical_shared_build_without_execution_claim")
            aliases["build.native_artifact"] = reference(value["native_artifact"])
            aliases["build.receipt"] = reference(value["build_receipt"])
        summaries.append({"sequence": i, "tool": row["tool"], "operation": operation, "origin": origin})
    elf = raw[str(ELF)]
    bio.require(aliases["build.native_artifact"]["sha256"] == authority["hia"]["elf"]["sha256"] and
        len(elf) >= 64 and elf[:7] == b"\x7fELF\x02\x01\x01" and
        int.from_bytes(elf[16:18], "little") == 3 and int.from_bytes(elf[18:20], "little") == 62,
        "accepted_exact_shared_x86_64_ELF")
    result["hia_admission"] = {"admitted": True, "accepted_input": authority["hia"]["accepted_input"],
        "publication": authority["hia"]["publication"], "operations": summaries, "aliases": aliases,
        "context_epoch": {"epoch": 2, "retained_publication": epoch["retained_publication"],
            "previous_rejection": epoch["previous_rejection"],
            "reused_retention_count": 5, "new_context_operation_count": 5,
            "new_context_budget": data["operations"][5]["request"]["budget"]},
        "elf": authority["hia"]["elf"], "runtime": {
            LOADER: authority["hia"]["loader"], **plan["runtime_fixed"]},
        "scope": "Full ten worker reports checked; original transport/terminal evidence independently read by Root. No new HIA call or proof execution here.",
        "old_618_replayed": False, "physical_price": None}
