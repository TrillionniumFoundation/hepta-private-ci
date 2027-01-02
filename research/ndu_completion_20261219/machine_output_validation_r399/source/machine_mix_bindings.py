"""Bind the frozen selection, original test bytes and original checkpoints."""
from fractions import Fraction as F
from pathlib import Path
from math import lcm
import struct
import time
from machine_mix_common import require, rational, json_document, failure
from saved_tensor_io import identity

KINDS = ("image", "speech")
TRAINING_JOB = "rog:1a2d36f4e93-5600-28fb"


def unpack_authority(raw, report):
    required = {"AUTHORITY.json", "CURRENT.context_ndu.pt", "GRADIENT_POINT.context_ndu.pt",
                "image.test.u8", "speech.test.s16le", "speech.test.valid.u32le"}
    require(set(raw) == required, "exact six compact runtime inputs")
    authority = json_document(raw["AUTHORITY.json"])
    report.update(status="STARTED", authority_pin=identity(raw["AUTHORITY.json"]),
                  documents={}, observations_from_previous_completed_extraction=True,
                  original_full_extraction_result_reconstructed=False)
    require(authority["schema"] == "hepta.machine-output.saved-authority.v1"
            and authority["original_training_job"] == TRAINING_JOB
            and authority["projection_does_not_reconstruct_missing_receipts"] is True
            and all(authority[k] == 0 for k in
                    ("new_tensor_loads", "new_forward_calls", "new_optimizations")),
            "frozen actual saved-word authority")
    expanded = dict(raw)
    for name, item in authority["documents"].items():
        require(type(item) is dict and set(item) == {"pin", "utf8"}
                and type(item["utf8"]) is str, "original document wrapper")
        payload = item["utf8"].encode("utf-8")
        report["documents"][name] = identity(payload)
        require(identity(payload) == item["pin"]
                == authority["all_original_21_input_pins"][name], "exact original document bytes")
        expanded[name] = payload
    require(set(authority["documents"]) == {
        "TRAINING_RESULT.json", "EVALUATION.context_ndu.initial.test.json",
        "EVALUATION.context_ndu.final.test.json", "INPUT_MANIFEST.json",
        "image.config.json", "speech.config.json", "GROUP_SELECTION.json",
        "TEST_CURVES.json", "FINAL_SOURCE_FREEZE.json"}, "complete original document set")
    for name in required - {"AUTHORITY.json"}:
        require(identity(raw[name]) == authority["all_original_21_input_pins"][name],
                "same actual private/raw input pin")
    require(authority["source_extraction_result"] ==
            authority["all_original_21_input_pins"]["EXTRACTION_RESULT.json"],
            "original complete result identity")
    report.update(status="COMPLETE", source_extraction_result=authority["source_extraction_result"],
                  source_independent_saved_join=authority["source_independent_saved_join"],
                  fresh_saved_prediction_Tensor_loads=0)
    return expanded, authority


def bind_documents(raw, report):
    report.update(status="STARTED", current=None)
    try:
        report["authority"] = {}
        raw, authority = unpack_authority(raw, report["authority"])
        docs = {name: json_document(raw[name]) for name in (
            "TRAINING_RESULT.json", "EVALUATION.context_ndu.initial.test.json",
            "EVALUATION.context_ndu.final.test.json", "INPUT_MANIFEST.json",
            "image.config.json", "speech.config.json", "GROUP_SELECTION.json",
            "TEST_CURVES.json", "FINAL_SOURCE_FREEZE.json")}
        result, selection, curve = (docs[n] for n in ("TRAINING_RESULT.json", "GROUP_SELECTION.json",
                                                       "TEST_CURVES.json"))
        require(result.get("schema") == "hepta.global-ndu-training-context-one-update.v1"
                and result.get("status") == "PASSED_SINGLE_CONTEXT_UPDATE"
                and result.get("execution_complete") is True
                and all(result.get(k) is True for k in ("sources_unchanged", "inputs_unchanged", "rng_unchanged")),
                "completed original one-update result")
        require(len(result["arms"]) == 1, "one original arm")
        arm = result["arms"][0]
        require(arm["arm"] == "context_ndu" and arm["architecture"] == "context"
                and arm["completed"] is True and arm["status"] == "COMPLETED"
                and arm["accepted_updates"] == 1 and len(arm["updates"]) == 1
                and arm["updates"][0]["step"] == 0 and arm["updates"][0]["accepted"] is True,
                "same initial and accepted-final epochs")
        registry = result["evidence"]["private_files"]
        require(result["evidence"]["retention_errors"] == [], "original retention complete")
        for name in raw:
            if name.endswith(".pt"):
                require(identity(raw[name]) == registry[name], "same private registry byte pin")
        require(arm["updates"][0]["gradient_point"] ==
                dict(file="GRADIENT_POINT.context_ndu.pt", **registry["GRADIENT_POINT.context_ndu.pt"]),
                "pre-update gradient checkpoint receipt")
        manifest = docs["INPUT_MANIFEST.json"]
        require(manifest["schema"] == "hepta.global-ndu-development64-inputs.v1"
                and manifest["heldout_kind"] == "development_heldout"
                and manifest["same_semantic_multimodal_context"] is False
                and manifest["validation_test_previously_exposed"] is True
                and manifest["sample_selection_depends_on_metrics"] is False,
                "original development task-mixture scope")
        for name in ("image.test.u8", "speech.test.s16le", "speech.test.valid.u32le",
                     "image.config.json", "speech.config.json"):
            require(identity(raw[name]) == manifest["files"][name], "original raw/config input identity")
        for kind in KINDS:
            require(docs[kind + ".config.json"] == arm["original_metadata"][kind]["original_config"],
                    "original architecture configuration")
        for phase in ("initial", "final"):
            name = "EVALUATION.context_ndu." + phase + ".test.json"
            doc = docs[name]
            require(doc == arm[phase]["test"] and doc["phase"] == phase and doc["split"] == "test"
                    and doc["used_for_step_selection"] is False, "original test evaluation")
            for kind in KINDS:
                name = phase.upper() + ".context_ndu." + kind + ".test.pt"
                require(doc["private_predictions"][kind] == dict(file=name, **registry[name]),
                        "saved reconstruction receipt")
                inp = "HELDOUT_INPUT.context_ndu." + kind + ".test.pt"
                require(doc["private_inputs"][kind]["artifact"] == dict(file=inp, **registry[inp]),
                        "saved target receipt")
        require(docs["EVALUATION.context_ndu.initial.test.json"]["private_inputs"] ==
                docs["EVALUATION.context_ndu.final.test.json"]["private_inputs"],
                "same test input identity across epochs")
        require(selection["schema"] == "hepta.group-output-mixture.frozen.v1"
                and selection["split"] == "validation" and selection["test_reselection"] is False
                and selection["objective"]["weights"] == selection["weights"]
                and selection["objective"]["group_constraints_satisfied"] is True,
                "validation-selected frozen two-group weights")
        config = selection["config"]
        require(config["original_training_job"] == TRAINING_JOB
                and config["producer_run_identity"] == "ndu-saved-output-extract-282018-r399-rog-v3"
                and config["inputs"]["test"] == identity(raw["TEST_CURVES.json"])
                and config["extraction_result"] == authority["source_extraction_result"],
                "actual 2D selection lineage")
        extraction = authority["projection"]
        require(extraction["status"] == "PASS" and extraction["work_status"] == "COMPLETE"
                and extraction["work_entered"] == extraction["work_returned"] == 1,
                "original completed saved-word extraction")
        require(curve["schema"] == "hepta.saved-output.curves.v1" and curve["split"] == "test"
                and curve["original_training_job"] == TRAINING_JOB
                and curve["extraction_result"] == authority["source_extraction_result"],
                "same exact test curves")
        old = extraction["test_result"]
        require(set(curve["vectors"]) == {"old_real", "new_real", "diversity"},
                "complete fixed curve vectors")
        for name, values in curve["vectors"].items():
            require(values == old[name] and len(values) == 128, "same original extracted exact vectors")
        denominator = 1
        for values in curve["vectors"].values():
            for value in values:
                denominator = lcm(denominator, rational(value).denominator)
                require(denominator.bit_length() <= 1024, "fixed common curve denominator bound")
        report["common_curve_denominator"] = denominator
        report["common_curve_denominator_bits"] = denominator.bit_length()
        require(curve["residual_bounds"] ==
                {k: old[k] for k in ("old_terminal_residual_bound", "new_terminal_residual_bound")},
                "same machine endpoint residuals")
        weights = [rational(x) for x in selection["weights"]]
        limits = [rational(x) for x in selection["limits"]]
        require(len(weights) == len(limits) == 2 and
                all(0 <= w <= cap <= 1 for w, cap in zip(weights, limits))
                and all(max(w.numerator.bit_length(), w.denominator.bit_length()) <= 640 for w in weights),
                "fixed bounded group weights")
        beta = rational(selection["beta"])
        require(beta == F.from_float(0.1) and rational(selection["delta"]) == 1
                and rational(curve["beta_hex"]) == beta, "same actual risk profile")
        h_a, h_b = rational(selection["H_linear"]), rational(selection["H_logcosh"])
        require(h_a == F.from_float(1.02) and h_b == F.from_float(.005),
                "same explicit real-lift H coefficients")
        report.update(status="COMPLETE", weights=weights, beta=beta, H_a=h_a, H_b=h_b,
                      original_training_job=TRAINING_JOB, selection_pin=identity(raw["GROUP_SELECTION.json"]),
                      inference_weights_are_not_reselected=True,
                      development_holdout_is_not_population_confirmation=True,
                      simultaneous_semantic_context_claimed=False)
        return docs, weights, beta, h_a, h_b, extraction
    except BaseException as error:
        report.update(status="FAILED", first_error=failure(error))
        raise


def saved_observations(extraction, docs, report):
    report.update(status="STARTED", modalities={}, new_tensor_loads=0,
                  identities_are_prior_actual_codec_results=True)
    result = {}
    try:
        require(extraction["run_identity"] == "ndu-saved-output-extract-282018-r399-rog-v3",
                "same completed extraction producer")
        registry = docs["TRAINING_RESULT.json"]["evidence"]["private_files"]
        for kind in KINDS:
            observed = extraction["observations"][kind]
            require(observed["join"]["status"] == "COMPLETE"
                    and observed["join"]["kind"] == kind
                    and observed["join"]["split"] == "test", "complete original saved pair join")
            child = dict(roles={}, current=None)
            report["modalities"][kind] = child
            roles = {}
            for role, prefix in (("input", "HELDOUT_INPUT"), ("initial", "INITIAL"), ("final", "FINAL")):
                name = prefix + ".context_ndu." + kind + ".test.pt"
                item = observed["roles"][role]
                child["current"] = dict(role=role, observed=item)
                require(item["original_file"] == name and item["original_pin"] == registry[name]
                        and item["original_codec_complete"] is True
                        and item["original_load_returned"] is True, "actual saved Tensor codec receipt")
                fields = {"target", "mask"} if role == "input" else {
                    "reconstruction", "continuation", "per_example_mse"}
                if kind == "speech":
                    fields.add("lengths")
                require(set(item["identities"]) == fields, "complete original word identities")
                for field, value in item["identities"].items():
                    shape = ([64, 28, 28] if kind == "image" else [64, 4096])
                    if field in ("lengths", "continuation", "per_example_mse"):
                        shape = [64]
                    dtype = "torch.bool" if field == "mask" else (
                        "torch.int64" if field == "lengths" else "torch.float64")
                    require(set(value) == {"shape", "dtype", "device", "sha256"}
                            and value["shape"] == shape and value["dtype"] == dtype
                            and value["device"] == "cpu" and len(value["sha256"]) == 64
                            and all(x in "0123456789abcdef" for x in value["sha256"]),
                            "canonical original logical-word identity")
                generation = None if role == "input" else observed["join"][role + "_generation"]
                roles[role] = dict(item, generation=generation)
                child["roles"][role] = dict(file=name, original_pin=item["original_pin"],
                                            identities=item["identities"], generation=generation)
            binding = docs["EVALUATION.context_ndu.initial.test.json"]["private_inputs"][kind]["bindings"]
            require(binding["rows"] == list(range(64)), "same saved input row order")
            for field in ("target", "mask", "lengths"):
                require(roles["input"]["identities"].get(field) == binding[field],
                        "original input word identity matches original evaluation")
            for phase in ("initial", "final"):
                if kind == "speech":
                    require(roles[phase]["identities"]["lengths"] == binding["lengths"],
                            "same original prediction length words")
            child.update(current=None, status="COMPLETE")
            result[kind] = roles
        report["status"] = "COMPLETE"
        return result
    except BaseException as error:
        report.update(status="FAILED", first_error=failure(error))
        raise


def make_test_data(raw, saved, docs, original, torch, report):
    report.update(status="STARTED", modalities={})
    data = {}
    try:
        for kind in KINDS:
            row = dict(started_ns=time.monotonic_ns(), returned=False)
            report["modalities"][kind] = row
            shape = (64, 28, 28) if kind == "image" else (64, 4096)
            payload = raw["image.test.u8" if kind == "image" else "speech.test.s16le"]
            source = torch.frombuffer(bytearray(payload),
                                      dtype=torch.uint8 if kind == "image" else torch.int16)
            source = source.reshape(shape).float().div(255 if kind == "image" else 32768).double()
            row["returned"] = True
            row["source_identity"] = original.tensor_identity(source)
            target = source.detach().clone()
            lengths = None
            if kind == "speech":
                lengths = torch.tensor(struct.unpack("<64I", raw["speech.test.valid.u32le"]),
                                       dtype=torch.int64)
            mask = (torch.ones_like(source, dtype=torch.bool) if kind == "image" else
                    torch.arange(4096)[None] < lengths[:, None])
            binding = docs["EVALUATION.context_ndu.initial.test.json"]["private_inputs"][kind]["bindings"]
            row["actual"] = dict(source=row["source_identity"], target=original.tensor_identity(target),
                                mask=original.tensor_identity(mask),
                                lengths=None if lengths is None else original.tensor_identity(lengths),
                                rows=list(range(64)))
            require(row["actual"] == binding, "reconstructed original source/target/mask/length words")
            for field in ("target", "mask", "lengths"):
                require(row["actual"][field] == saved[kind]["input"]["identities"].get(field),
                        "actual raw normalization matches prior complete codec words")
            valid = torch.ones_like(mask) if kind == "image" else torch.arange(4096)[None] < lengths[:, None]
            require(torch.equal(mask, valid) and bool((source[~mask] == 0).all()),
                    "actual original prefix masks and zero padding")
            records = docs["INPUT_MANIFEST.json"][kind]["split_records"]["test"]
            require(records["source_rows"] == list(range(64)), "original heldout row order")
            if kind == "speech":
                require(len(records["selected_records"]) == 64 and all(
                    x["source_row"] == i and x["valid_samples"] == int(lengths[i])
                    for i, x in enumerate(records["selected_records"])), "original per-row speech lengths")
            data[kind] = dict(source=source, target=target, mask=mask, lengths=lengths,
                              rows=tuple(range(64)))
            row.update(status="COMPLETE", ended_ns=time.monotonic_ns(),
                       raw_input_bytes=len(payload), normalized_source_bytes=source.numel() * 8,
                       source_is_rebuilt_from_original_raw_not_scoring_target=True)
        report["status"] = "COMPLETE"
        return data
    except BaseException as error:
        report.update(status="FAILED", first_error=failure(error))
        raise

