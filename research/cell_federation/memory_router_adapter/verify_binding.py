"""Check actual Rust API records and complete endpoint provenance; no model emulation."""
from dataclasses import dataclass
from fractions import Fraction as F

from .readback import fields, integer
from .records import (API_SOURCE_COMMIT, PROJECTION_PROFILE, QUERY_PROFILE, Q,
                      decoded, digest, encoded, is_digest, require)

Q12_PROFILE = (b"hepta.memory.hard-tanh.q12.v1:input-round=floor(x*4096+0.5);"
    b"hidden=clip(floor((dot+2048)/4096),-4096,4096);logit=int64-dot;bit=logit>=0;"
    b"bit-order=little;weights=int16le;matrix-order=C;bias=last-row")
PORT_PROFILE = (b"hepta.memory.port-drive.q24.v1:raw=int64-logit;"
    b"clip=[-134217728,134217728];width=max(output_bits,5);padding=zero;prediction=zero")


def equal(left, right, reason):
    require(encoded(left) == encoded(right), reason)


def words(endpoint):
    return [int.from_bytes(endpoint.query[i:i+2], "little", signed=True)
            for i in range(0, len(endpoint.query), 2)]


def attachment(role, suffix, endpoint):
    raw = endpoint.artifact if suffix == ".artifact.bin" else endpoint.manifest
    return dict(path=role+suffix, bytes=len(raw), sha256=digest(raw))


def output(rb, call_id, api):
    require(integer(call_id, 0, len(rb.calls)-1), "bound_call_id")
    call = rb.calls[call_id]
    require(call["request"]["api"] == api and call["response"]["returned"]["ok"] is True,
            "bound_call_api_or_failed")
    return call["response"]["returned"]["output"]


def artifact_value(value, endpoint):
    fields(value, ("weights_digest", "head_digest", "input_dimension", "hidden_width",
                   "output_bits", "port_output_width"), "artifact_return_fields")
    require(value["weights_digest"] == digest(endpoint.artifact)
            and is_digest(value["head_digest"])
            and integer(value["input_dimension"], 1, 512)
            and integer(value["hidden_width"], 1, 1024)
            and integer(value["output_bits"], 1, 32)
            and type(value["port_output_width"]) is int
            and value["port_output_width"] == max(value["output_bits"], 5), "artifact_return_binding")


def readout_value(value, descriptor):
    fields(value, ("value", "logits_q24"), "raw_readout_fields")
    raw = value["logits_q24"]
    limit = 4096*32768*(descriptor["hidden_width"]+1)
    require(type(raw) is list and len(raw) == descriptor["output_bits"]
            and all(integer(word, -limit, limit) for word in raw), "raw_readout_shape_or_range")
    require(integer(value["value"], 0, 2**32-1)
            and value["value"] == sum(1 << i for i, word in enumerate(raw) if word >= 0),
            "raw_readout_bit_projection")


def bound_value(value, source, candidate, width):
    fields(value, ("source_weights_digest", "candidate_weights_digest", "quantization_digest",
        "drive_profile_digest", "raw_logit_delta_bound_q24", "drive_delta_bound_q24"),
        "head_bound_return_fields")
    require(value["source_weights_digest"] == digest(source.artifact)
            and value["candidate_weights_digest"] == digest(candidate.artifact)
            and value["quantization_digest"] == digest(Q12_PROFILE)
            and value["drive_profile_digest"] == digest(PORT_PROFILE), "head_bound_source_or_profile")
    raw, drive = value["raw_logit_delta_bound_q24"], value["drive_delta_bound_q24"]
    require(type(raw) is list and len(raw) == width
            and all(integer(word, 0, 275142144000) for word in raw), "raw_bound_shape_or_range")
    equal(drive, [min(word, 16*Q) for word in raw]+[0]*max(0, 5-width), "drive_bound_or_padding")


def verify_calls(rb, endpoints):
    """Bind every observed input/return, including successful calls before a refusal."""
    descriptors = {}
    for name, (item, raw) in rb.attachments.items():
        role, suffix = name.split(".", 1)
        require(role in endpoints, "attachment_role_not_requested")
        endpoint = endpoints[role]
        expected_raw = endpoint.artifact if suffix == "artifact.bin" else endpoint.manifest
        require(raw == expected_raw, "owned_attachment_bytes_changed")
        equal(item, attachment(role, "."+suffix, endpoint), "attachment_metadata_changed")
    for call in rb.calls:
        issued, returned = call["request"], call["response"]["returned"]
        api, inputs = issued["api"], issued["input"]
        if api in ("artifact_from_bytes", "port_from_bytes"):
            role = inputs.get("role")
            require(role in endpoints, "public_call_unrequested_role")
            expected_role = "initial" if "initial" in endpoints else ("active" if issued["call_id"] < 2 else "candidate")
            require(role == expected_role, "constructor_role_position")
            endpoint = endpoints[role]
            artifact = attachment(role, ".artifact.bin", endpoint)
            manifest = attachment(role, ".manifest.json", endpoint)
            require(artifact["path"] in rb.attachments and manifest["path"] in rb.attachments,
                    "public_call_attachment_missing")
            expected = dict(role=role, attachment=artifact) if api == "artifact_from_bytes" else dict(
                role=role, artifact_attachment=artifact, manifest_attachment=manifest,
                selected=decoded(endpoint.selected_json))
            equal(inputs, expected, "actual_constructor_request_mismatch")
            if returned["ok"]:
                value = returned["output"]
                if api == "artifact_from_bytes":
                    artifact_value(value, endpoint)
                    require(role not in descriptors, "duplicate_artifact_constructor")
                    descriptors[role] = value
                else:
                    equal(value, dict(source_set_digest=decoded(endpoint.manifest)["source_set_sha256"]),
                          "actual_port_return_mismatch")
        elif api == "head_edit_bound":
            source, candidate = endpoints["active"], endpoints["candidate"]
            equal(inputs, dict(source_weights_digest=digest(source.artifact),
                candidate_weights_digest=digest(candidate.artifact)), "actual_bound_request_mismatch")
            if returned["ok"]:
                bound_value(returned["output"], source, candidate, descriptors["active"]["output_bits"])
        else:
            role = "initial" if "initial" in endpoints else "candidate"
            endpoint = endpoints[role]
            equal(inputs, dict(weights_digest=digest(endpoint.artifact),
                source_set_digest=decoded(endpoint.manifest)["source_set_sha256"],
                query_q12=words(endpoint)), "actual_predict_request_mismatch")
            if returned["ok"]:
                readout_value(returned["output"], descriptors[role])
    for role, value in rb.endpoints.items():
        require(role in endpoints, "unrequested_bound_endpoint")
        verify_endpoint(rb, role, endpoints[role], value)


def verify_endpoint(rb, role, endpoint, value):
    fields(value, ("role", "selected", "artifact", "artifact_attachment", "manifest_attachment",
        "source_set_digest", "query", "arithmetic_profile_digest", "port_drive_profile_digest",
        "projection_profile_digest", "artifact_constructor_call_id", "port_constructor_call_id"),
        "endpoint_binding_fields")
    require(value["role"] == role, "endpoint_role")
    selected, manifest = decoded(endpoint.selected_json), decoded(endpoint.manifest)
    equal(value["selected"], selected, "complete_selected_config_changed")
    equal(value["artifact_attachment"], attachment(role, ".artifact.bin", endpoint), "artifact_attachment")
    equal(value["manifest_attachment"], attachment(role, ".manifest.json", endpoint), "manifest_attachment")
    query_words = words(endpoint)
    equal(value["query"], dict(raw_bytes=list(endpoint.query), raw_digest=digest(endpoint.query),
        encoded_q12=query_words, encoded_i16le_digest=digest(endpoint.query),
        profile_digest=digest(QUERY_PROFILE)), "actual_query_profile_or_words")
    require(all(-4096 <= word <= 4096 for word in query_words), "actual_query_word_range")
    first = 2 if role == "candidate" else 0
    equal((value["artifact_constructor_call_id"], value["port_constructor_call_id"]),
          (first, first+1), "endpoint_constructor_positions")
    descriptor = output(rb, first, "artifact_from_bytes")
    equal(value["artifact"], descriptor, "actual_artifact_return_not_endpoint")
    require(descriptor["output_bits"] >= 4
            and len(query_words) == descriptor["input_dimension"], "four_real_heads_and_true_dimension")
    equal(output(rb, first+1, "port_from_bytes"),
          dict(source_set_digest=value["source_set_digest"]), "actual_port_source_binding")
    require(value["source_set_digest"] == manifest["source_set_sha256"]
            and value["arithmetic_profile_digest"] == digest(Q12_PROFILE)
            and value["port_drive_profile_digest"] == digest(PORT_PROFILE)
            and value["projection_profile_digest"] == digest(PROJECTION_PROFILE), "endpoint_profile_binding")
    require(selected["weights_digest"] == descriptor["weights_digest"]
            and selected["head_digest"] == descriptor["head_digest"]
            and selected["model_manifest_digest"] == digest(endpoint.manifest)
            and selected["encoder_digest"] == selected["preprocessor_digest"] == digest(QUERY_PROFILE)
            and selected["quantization_digest"] == digest(Q12_PROFILE), "complete_content_binding")
    for name in ("input_dimension", "hidden_width", "output_bits"):
        equal(manifest[name], descriptor[name], "manifest_dimension_binding")
    require(manifest["model_id"] == selected["model_id"], "manifest_model_binding")
    equal(manifest["generation"], selected["generation"], "manifest_generation_binding")
    equal(selected["input_feature_dimension"], descriptor["input_dimension"], "selected_input_dimension")
    equal(selected["state_width"], descriptor["port_output_width"], "selected_state_width")


@dataclass(frozen=True)
class RawOrigin:
    rust_identity: str
    body: bytes
    drive: tuple
    logits: tuple
    call_id: int


def verify_origin(rb, wrapper, role, endpoint, execution_id):
    fields(wrapper, ("identity", "body_json"), "origin_wrapper")
    require(type(wrapper["body_json"]) is str, "origin_raw_body_string")
    body_raw = wrapper["body_json"].encode("utf-8")
    require(len(body_raw) <= 65536 and digest(body_raw) == wrapper["identity"], "raw_origin_digest")
    body = decoded(body_raw, 65536)
    fields(body, ("schema", "execution_id", "declared_api_source_commit", "endpoint",
        "raw_predict_call_id", "readout", "projection", "ordinary_execute_runtime_receipt"),
        "origin_body_fields")
    require(body["schema"] == "hepta.memory-router.readout-origin.v1"
            and body["execution_id"] == execution_id
            and body["declared_api_source_commit"] == API_SOURCE_COMMIT
            and body["ordinary_execute_runtime_receipt"] is None, "origin_scope_or_identity")
    equal(body["endpoint"], rb.endpoints[role], "origin_complete_endpoint_changed")
    verify_endpoint(rb, role, endpoint, body["endpoint"])
    expected_id = 2 if role == "initial" else 5
    equal(body["raw_predict_call_id"], expected_id, "actual_predict_position")
    returned = output(rb, expected_id, "raw_predict_q12")
    equal(body["readout"], returned, "origin_not_actual_raw_readout")
    drive = tuple(max(-Q, min(Q, word)) for word in returned["logits_q24"][:4])
    equal(body["projection"], dict(profile_digest=digest(PROJECTION_PROFILE),
        indices=[0, 1, 2, 3], clipped_q24=drive, u_denominator=Q,
        bias_pair_numerators=[1, -1], bias_denominator_relative_to_u=8, temperature=1),
        "actual_four_head_projection")
    return RawOrigin(wrapper["identity"], body_raw, drive,
                     tuple(returned["logits_q24"]), expected_id)


def budget(value, distance, scheduler):
    denominator = {"serial": 12884901888, "atomic_batch": 8589934592}[scheduler]
    within = F(3*distance, 64*Q) <= F(3276775, denominator)
    equal(value, dict(distance_q24=distance, functional_bound_numerator=3*distance,
        functional_bound_denominator=64*Q, nu_numerator=3276775,
        nu_denominator=denominator, within_budget=within), "exact_budget_binding")
    return within


def verify_initial(rb, endpoint, execution_id, scheduler):
    verify_calls(rb, {"initial": endpoint})
    value = rb.result["outcome"]
    require(value.get("status") == "initial_ready", "initial_not_ready")
    fields(value, ("status", "scheduler", "origin", "drive_q24", "raw_predict_call_id",
        "owner_adoption_authorized", "fresh_owner_construction_pending"), "initial_result_fields")
    require(value["scheduler"] == scheduler and value["fresh_owner_construction_pending"] is True,
            "initial_scheduler_or_owner_scope")
    origin = verify_origin(rb, value["origin"], "initial", endpoint, execution_id)
    equal(value["drive_q24"], origin.drive, "initial_drive_not_actual")
    equal(value["raw_predict_call_id"], origin.call_id, "initial_call_id")
    return origin


def verify_compare(rb, active, candidate, execution_id, scheduler, mode):
    verify_calls(rb, {"active": active.origin.endpoint, "candidate": candidate})
    value = rb.result["outcome"]
    require(value.get("status") == "proposal_ready", "comparison_not_ready")
    fields(value, ("status", "reason", "mode", "scheduler", "anchor", "candidate_origin",
        "candidate_drive_q24", "candidate_raw_predict_call_id", "owned_head_bound",
        "uniform_budget", "uniform_budget_applied", "measured_pair_budget",
        "owner_adoption_authorized", "full_owner_map_and_alias_checks_pending"),
        "proposal_result_fields")
    require(value["reason"] is None and value["mode"] == mode and value["scheduler"] == scheduler
            and value["full_owner_map_and_alias_checks_pending"] is True,
            "proposal_mode_or_publication_scope")
    equal(value["anchor"], dict(active_version_identity=active.identity,
        active_origin_identity=active.origin.identity, active_drive_q24=active.origin.drive_q24,
        source_endpoint=rb.endpoints["active"]), "complete_owned_active_anchor")
    old_body = decoded(active.origin.rust_body_json)
    old_endpoint = dict(old_body["endpoint"], role="active",
        artifact_attachment=attachment("active", ".artifact.bin", active.origin.endpoint),
        manifest_attachment=attachment("active", ".manifest.json", active.origin.endpoint),
        artifact_constructor_call_id=0, port_constructor_call_id=1)
    equal(rb.endpoints["active"], old_endpoint, "active_endpoint_not_original_complete_origin")
    bound = value["owned_head_bound"]
    fields(bound, ("call_id", "returned", "selected_real_indices",
        "selected_raw_max_q24", "selected_projection_limit_q24"), "owned_bound_fields")
    equal(bound["call_id"], 4, "actual_owned_bound_position")
    returned = output(rb, 4, "head_edit_bound")
    equal(bound["returned"], returned, "bound_not_actual_api_return")
    selected_max = max(returned["raw_logit_delta_bound_q24"][:4])
    limit = min(selected_max, 2*Q)
    equal(bound["selected_real_indices"], [0, 1, 2, 3], "bound_selected_real_heads")
    equal(bound["selected_raw_max_q24"], selected_max, "bound_selected_max")
    equal(bound["selected_projection_limit_q24"], limit, "projection_uniform_limit")
    uniform_ok = budget(value["uniform_budget"], limit, scheduler)
    origin = verify_origin(rb, value["candidate_origin"], "candidate", candidate, execution_id)
    equal(value["candidate_drive_q24"], origin.drive, "candidate_not_actual_drive")
    equal(value["candidate_raw_predict_call_id"], origin.call_id, "candidate_call_id")
    measured = max(abs(a-b) for a, b in zip(active.origin.drive_q24, origin.drive))
    require(budget(value["measured_pair_budget"], measured, scheduler), "actual_pair_over_budget")
    equal(value["uniform_budget_applied"], mode == "uniform_same_query", "scope_applied")
    if mode == "uniform_same_query":
        require(active.origin.endpoint.query == candidate.query and uniform_ok and measured <= limit,
                "same_actual_query_uniform_bound")
    return origin, F(3*(limit if mode == "uniform_same_query" else measured), 64*Q), encoded(bound)
