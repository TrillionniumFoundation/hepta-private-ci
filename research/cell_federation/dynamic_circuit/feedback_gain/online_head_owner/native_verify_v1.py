"""Original native calls, complete endpoint provenance and actual raw readouts."""
from research.cell_federation.memory_router_adapter.records import (
    PROJECTION_PROFILE, QUERY_PROFILE, decoded, digest, require)
from research.cell_federation.memory_router_adapter.verify_binding import (
    PORT_PROFILE, Q12_PROFILE, RawOrigin, artifact_value, attachment,
    bound_value, equal, output, readout_value, words)
from .build_v1 import API_SOURCE_COMMIT
from .native_gain_verify_v1 import verify_gain
from .native_readback_v1 import fields
from .records_v1 import LOCAL_COEFFICIENTS, Q


def endpoint_binding(rb, role, endpoint, value):
    fields(value, ("role", "selected", "artifact", "artifact_attachment", "manifest_attachment",
        "source_set_digest", "query", "arithmetic_profile_digest", "port_drive_profile_digest",
        "projection_profile_digest", "artifact_constructor_call_id", "port_constructor_call_id"),
        "editable_endpoint_fields")
    require(value["role"] == role, "editable_endpoint_role")
    selected, manifest = decoded(endpoint.selected_json), decoded(endpoint.manifest)
    equal(value["selected"], selected, "editable_complete_selected_config")
    equal(value["artifact_attachment"], attachment(role, ".artifact.bin", endpoint),
          "editable_actual_artifact_attachment")
    equal(value["manifest_attachment"], attachment(role, ".manifest.json", endpoint),
          "editable_actual_manifest_attachment")
    query = words(endpoint)
    equal(value["query"], dict(raw_bytes=list(endpoint.query), raw_digest=digest(endpoint.query),
        encoded_q12=query, encoded_i16le_digest=digest(endpoint.query),
        profile_digest=digest(QUERY_PROFILE)), "editable_complete_actual_query")
    require(all(-4096 <= word <= 4096 for word in query), "editable_query_words")
    first = 3 if role == "candidate" else 0
    equal((value["artifact_constructor_call_id"], value["port_constructor_call_id"]),
          (first, first+1), "editable_actual_constructor_positions")
    descriptor = output(rb, first, "artifact_from_bytes")
    equal(value["artifact"], descriptor, "editable_endpoint_actual_artifact_return")
    require(descriptor["output_bits"] >= 4 and len(query) == descriptor["input_dimension"],
            "editable_actual_heads_and_query_dimensions")
    equal(output(rb, first+1, "port_from_bytes"),
          dict(source_set_digest=value["source_set_digest"]), "editable_actual_source_port")
    require(value["source_set_digest"] == manifest["source_set_sha256"]
            and value["arithmetic_profile_digest"] == digest(Q12_PROFILE)
            and value["port_drive_profile_digest"] == digest(PORT_PROFILE)
            and value["projection_profile_digest"] == digest(PROJECTION_PROFILE),
            "editable_bound_numerical_profiles")
    require(selected["weights_digest"] == descriptor["weights_digest"]
            and selected["head_digest"] == descriptor["head_digest"]
            and selected["model_manifest_digest"] == digest(endpoint.manifest)
            and selected["encoder_digest"] == selected["preprocessor_digest"] == digest(QUERY_PROFILE)
            and selected["quantization_digest"] == digest(Q12_PROFILE),
            "editable_complete_content_provenance")
    for name in ("input_dimension", "hidden_width", "output_bits"):
        equal(manifest[name], descriptor[name], "editable_manifest_dimension")
    require(manifest["model_id"] == selected["model_id"], "editable_actual_model_id")
    equal(manifest["generation"], selected["generation"], "editable_actual_model_generation")
    equal(selected["input_feature_dimension"], descriptor["input_dimension"], "editable_selected_input")
    equal(selected["state_width"], descriptor["port_output_width"], "editable_selected_state")


def verify_calls(rb, endpoints, operation, anchor):
    descriptors = {}
    for name, (item, raw) in rb.attachments.items():
        role, suffix = name.split(".", 1)
        require(role in endpoints, "editable_unrequested_attachment_role")
        endpoint = endpoints[role]
        require(raw == (endpoint.artifact if suffix == "artifact.bin" else endpoint.manifest),
                "editable_original_attachment_changed")
        equal(item, attachment(role, "."+suffix, endpoint), "editable_attachment_metadata")
    gain_checks = 0
    for call in rb.calls:
        issued, returned = call["request"], call["response"]["returned"]
        api, inputs, call_id = issued["api"], issued["input"], issued["call_id"]
        if api in ("artifact_from_bytes", "port_from_bytes"):
            role = "initial" if operation != "compare" else ("active" if call_id < 3 else "candidate")
            endpoint = endpoints[role]
            artifact, manifest = (attachment(role, suffix, endpoint)
                                  for suffix in (".artifact.bin", ".manifest.json"))
            require(artifact["path"] in rb.attachments and manifest["path"] in rb.attachments,
                    "editable_constructor_attachment_missing")
            expected = dict(role=role, attachment=artifact) if api == "artifact_from_bytes" else dict(
                role=role, artifact_attachment=artifact, manifest_attachment=manifest,
                selected=decoded(endpoint.selected_json))
            equal(inputs, expected, "editable_actual_constructor_input")
            if returned["ok"]:
                if api == "artifact_from_bytes":
                    artifact_value(returned["output"], endpoint)
                    require(role not in descriptors, "editable_duplicate_artifact")
                    descriptors[role] = returned["output"]
                else:
                    equal(returned["output"],
                        dict(source_set_digest=decoded(endpoint.manifest)["source_set_sha256"]),
                        "editable_actual_port_output")
        elif api == "head_edit_bound":
            source, candidate = endpoints["active"], endpoints["candidate"]
            equal(inputs, dict(source_weights_digest=digest(source.artifact),
                candidate_weights_digest=digest(candidate.artifact)), "editable_actual_bound_input")
            if returned["ok"]:
                bound_value(returned["output"], source, candidate, descriptors["active"]["output_bits"])
        elif api == "raw_predict_q12":
            role = "initial" if operation != "compare" else ("active" if call_id == 7 else "candidate")
            endpoint = endpoints[role]
            equal(inputs, dict(role=role, weights_digest=digest(endpoint.artifact),
                source_set_digest=decoded(endpoint.manifest)["source_set_sha256"],
                query_q12=words(endpoint)), "editable_actual_prediction_input")
            if returned["ok"]:
                readout_value(returned["output"], descriptors[role])
        else:
            require(api == "feedback_gain", "editable_unknown_native_method")
            role = "initial" if operation == "anchor" else ("active" if call_id == 2 else "candidate")
            endpoint = endpoints[role]
            actual_anchor = tuple(max(-Q, min(Q, x)) for x in
                output(rb, 2, "raw_predict_q12")["logits_q24"][:4]) if operation == "anchor" else anchor
            equal(inputs, dict(role=role, weights_digest=digest(endpoint.artifact),
                coefficients=LOCAL_COEFFICIENTS, anchor_q24=actual_anchor),
                "editable_actual_gain_input")
            if returned["ok"]:
                check = verify_gain(returned["output"], endpoint, actual_anchor)
                gain_checks += check["host_validation_row_checks"]
    for role, value in rb.endpoints.items():
        require(role in endpoints, "editable_unrequested_endpoint")
        endpoint_binding(rb, role, endpoints[role], value)
    return dict(host_gain_validation_row_checks=gain_checks, new_predictions=0)


def verify_origin(rb, wrapper, role, endpoint, execution, call_id):
    fields(wrapper, ("identity", "body_json"), "editable_origin_wrapper")
    require(type(wrapper["body_json"]) is str, "editable_origin_body_string")
    body_raw = wrapper["body_json"].encode("utf-8")
    require(len(body_raw) <= 65536 and digest(body_raw) == wrapper["identity"],
            "editable_actual_origin_digest")
    body = decoded(body_raw, 65536)
    fields(body, ("schema", "execution_id", "declared_api_source_commit", "endpoint",
        "raw_predict_call_id", "readout", "projection", "ordinary_execute_runtime_receipt"),
        "editable_origin_fields")
    require(body["schema"] == "hepta.memory-router.readout-origin.v1"
            and body["execution_id"] == execution
            and body["declared_api_source_commit"] == API_SOURCE_COMMIT
            and body["ordinary_execute_runtime_receipt"] is None, "editable_actual_origin_scope")
    equal(body["endpoint"], rb.endpoints[role], "editable_origin_complete_endpoint")
    equal(body["raw_predict_call_id"], call_id, "editable_actual_prediction_position")
    returned = output(rb, call_id, "raw_predict_q12")
    equal(body["readout"], returned, "editable_origin_actual_prediction_return")
    drive = tuple(max(-Q, min(Q, word)) for word in returned["logits_q24"][:4])
    equal(body["projection"], dict(profile_digest=digest(PROJECTION_PROFILE),
        indices=[0, 1, 2, 3], clipped_q24=drive, u_denominator=Q,
        bias_pair_numerators=[1, -1], bias_denominator_relative_to_u=8, temperature=1),
        "editable_actual_feedback_projection")
    return RawOrigin(wrapper["identity"], body_raw, drive, tuple(returned["logits_q24"]), call_id)


def gain_wrapper(rb, wrapper, call_id):
    fields(wrapper, ("call_id", "returned"), "editable_gain_wrapper")
    equal(wrapper["call_id"], call_id, "editable_actual_gain_position")
    equal(wrapper["returned"], output(rb, call_id, "feedback_gain"),
          "editable_gain_not_actual_return")
    return wrapper["returned"]
