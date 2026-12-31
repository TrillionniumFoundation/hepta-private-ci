"""Admit only the complete original stage-A result and its exact TRAIN captures."""
import hashlib
import json
import struct

from scalar_arithmetic import exact_binary64
from scalar_io import pin, read_pinned, require


ARMS = ("original_mean", "original_ndu", "context_mean", "context_ndu")
ROWS = [block * 64 + offset for block in range(4) for offset in range(16)]
LAYOUT = (("h", 0, 32768, "f64le", [64, 64]),
          ("z", 32768, 2097152, "f64le", [64, 4096]),
          ("targets", 2129920, 524288, "i16le", [64, 4096]),
          ("lengths", 2654208, 128, "u16le", [64]),
          ("image_y", 2654336, 512, "f64le", [64]),
          ("speech_y", 2654848, 512, "f64le", [64]))


def validate_stage_a(inputs):
    result = json.loads(read_pinned(inputs["stage_A_global_result"])[0])
    protocol = json.loads(read_pinned(inputs["stage_A_protocol"])[0])
    require(result["schema"] == "hepta.ndu.speech-train-stage-a-result.v1"
            and result["status"] == "COMPLETED_CAPTURE_ALL_A64_DOMAINS_PASS",
            "complete bound stage A")
    require(result["protocol_sha256"] == inputs["stage_A_protocol"]["sha256"]
            and result["inputs_declaration_sha256"] == inputs["stage_A_inputs"]["sha256"],
            "stage A source/input declaration identity")
    for key in ("execution_completed", "capture_matrix_completed", "all_before_after_identities_pass",
                "all_arms_exact_A64_domain_pass"):
        require(result[key] is True, "required completed stage-A gate: " + key)
    require(result["original_identities_before"] == result["original_identities_after"]
            and len(result["original_identities_after"]) == 50
            and result["source_identities_before"] == result["source_identities_after"]
            and len(result["source_identities_after"]) == 5, "original complete custody")
    require(sum(row["label"].startswith("original/") for row in inputs["read_only_inputs"]) == 50,
            "all fifty original files rebound")
    for row in inputs["read_only_inputs"]:
        if row["label"].startswith("original/"):
            old = result["original_identities_after"][row["label"][9:]]
            require(all(row[k] == old[k] for k in ("bytes", "sha256", "version", "mode")),
                    "all original identities rebound")
    for key, expected in (("predictor_completed", 32), ("checkpoint_loads_completed", 4),
                          ("valid_coordinates_checked", 878892), ("solver_or_root_calls", 0),
                          ("model_backwards", 0), ("edited_parameters", 0)):
        require(result[key] == expected, "fixed stage A matrix: " + key)
    require(result["validation_or_test_used"] is False
            and protocol["matrix"]["arms"] == list(ARMS)
            and [a["arm"] for a in inputs["arms"]] == list(ARMS)
            and [a["arm"] for a in result["records"]] == list(ARMS), "TRAIN arm order")
    return result


def target_binary64_word(target):
    if target == 0:
        return 0
    magnitude = abs(target)
    width = magnitude.bit_length()
    fraction = (magnitude << (53 - width)) - (1 << 52)
    exponent = width - 1 - 15 + 1023
    return ((int(target < 0) << 63) | (exponent << 52) | fraction)


def load_arm(declared, record, global_result):
    name = declared["arm"]
    require(name == record["arm"] and declared["generation"] == record["generation"]
            and declared["checkpoint"] == record["checkpoint"], "same original checkpoint generation")
    require(record["baseline"]["passed"] is True
            and record["baseline"]["Y_bits_identical"] is True
            and record["baseline"]["MSE_bits_identical"] is True
            and record["exact_domain"]["all_valid_pass"] is True, "eligible original arm")
    raw = read_pinned({**declared["binary"], "label": name + "/binary"})[0]
    manifest = json.loads(read_pinned({**declared["manifest"], "label": name + "/manifest"})[0])
    require(len(raw) == 2655360 and manifest["schema"] == "hepta.ndu.speech-train-stage-a-private-capture.v1"
            and manifest["arm"] == name and manifest["original_generation"] == declared["generation"]
            and manifest["checkpoint"] == declared["checkpoint"]
            and manifest["protocol_sha256"] == global_result["protocol_sha256"], "capture origin")
    require(manifest["baseline_pass"] is True and manifest["exact_A64_domain_pass"] is True
            and manifest["global_completion_requires_bound_public_RESULT"] is True,
            "capture requires the admitted final global result")
    require(manifest["source_rows"] == declared["source_rows"] == ROWS
            and manifest["normalized_input_identities"] == declared["normalized_input_identities"]
            == global_result["normalized_TRAIN_identities"], "sample and normalization identity")
    for kind, result_key in (("binary", "binary"), ("manifest", "private_manifest")):
        bound = record["capture"][result_key]
        require(all(declared[kind][k] == bound[k] for k in ("bytes", "sha256", "file")),
                "capture file bound to final RESULT")
    require(manifest["binary"] == record["capture"]["binary"], "manifest whole binary link")
    require(manifest["fields"] == declared["fields"] and len(manifest["fields"]) == 6,
            "all field pins")
    parts = {}
    for field, expected in zip(manifest["fields"], LAYOUT):
        name, offset, size, dtype, shape = expected
        require((field["name"], field["offset"], field["bytes"], field["dtype"], field["shape"])
                == (name, offset, size, dtype, shape) and field["order"] == "C", "complete contiguous layout")
        part = raw[offset:offset + size]
        require(pin(part) == {"bytes": size, "sha256": field["sha256"]}, "field byte identity")
        parts[name] = part
    targets = struct.unpack("<262144h", parts["targets"])
    lengths = struct.unpack("<64H", parts["lengths"])
    require(all(0 < length <= 4096 for length in lengths) and sum(lengths) == 219723,
            "exact original valid prefix matrix")
    norm = hashlib.sha256()
    for target in targets:
        norm.update(struct.pack("<Q", target_binary64_word(target)))
    normalized = global_result["normalized_TRAIN_identities"]
    require(norm.hexdigest() == normalized["speech.target"]["sha256"]
            == normalized["speech.source"]["sha256"]
            and hashlib.sha256(struct.pack("<64q", *lengths)).hexdigest()
            == normalized["speech.lengths"]["sha256"], "exact integer normalization readback")
    require(hashlib.sha256(parts["speech_y"]).hexdigest() == record["actual_speech_y"]["sha256"]
            and hashlib.sha256(parts["image_y"]).hexdigest() == record["image_y"]["sha256"],
            "original image/speech value identity")
    return {"z": struct.unpack("<262144Q", parts["z"]), "targets": targets, "lengths": lengths,
            "image_y": tuple(map(exact_binary64, struct.unpack("<64Q", parts["image_y"]))),
            "speech_y": tuple(map(exact_binary64, struct.unpack("<64Q", parts["speech_y"])))}
