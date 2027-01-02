"""Bind eight original files for output-level OOF directions; no numeric scoring."""
from dataclasses import dataclass
import hashlib
import struct

from alpha_input_binding import (
    MANIFEST_SHA, SOURCE_SHA, TRAIN_ROWS, Meter, decode_json, exact_read,
    identity, parse_npy_f64, pin_valid)

RIDGES = (1e-6, 1e-3, 1.0, 1e3)
OOF_NAMES = tuple("OOF."+str(k)+".npy" for k in range(4))
NAMES = ("INPUT_MANIFEST.json", "speech.train.s16le",
         "speech.train.valid.u32le", "CV_SELECTION.json", *OOF_NAMES)
PAYLOAD_BYTES = 9169990
WORD_COUNT = 1048576


def check_bindings(b):
    if (type(b) is not dict
            or b.get("schema") != "hepta.oof-output-direction-input-bindings.v1"
            or b.get("basis_source_freeze_sha256") != SOURCE_SHA
            or b.get("output_path") != "alpha_times_stored_post_tanh_output"
            or b.get("head_scaling_equivalence_claimed") is not False
            or b.get("exact_input_count") != 8
            or b.get("input_payload_bytes") != PAYLOAD_BYTES
            or b.get("train_source_rows") != list(TRAIN_ROWS)
            or b.get("ridge_order") != list(RIDGES)
            or b.get("all_four_rays_predeclared") is not True
            or b.get("select_lambda_or_alpha") is not False
            or b.get("validation_test_numeric_inputs_authorized") is not False
            or set(b.get("inputs", {})) != set(NAMES)):
        raise ValueError("fixed eight-input output-direction contract")
    pins = b["inputs"]
    if (any(not pin_valid(p) for p in pins.values())
            or sum(p["bytes"] for p in pins.values()) != PAYLOAD_BYTES
            or pins["INPUT_MANIFEST.json"]["sha256"] != MANIFEST_SHA):
        raise ValueError("exact original input pins")
    if (len(b.get("original_fourteen_input_pins", {})) != 14
            or len(b.get("original_speech_parameter_identities", {})) != 22):
        raise ValueError("complete original source model/data provenance")
    cost = b.get("original_cost", {})
    if cost != {
            "image_constant_hex":"-0x1.0000000000000p-2",
            "speech_constant_hex":"-0x1.0000000000000p-2",
            "speech_loss_scale_hex":"0x1.0000000000000p-1",
            "extra_stage_fee_hex":"0x0.0p+0", "probability_denominator":128,
            "atom_counts":{"image":64,"speech":64}}:
        raise ValueError("unchanged common-value atom law and original cost")
    if b.get("original_actual_provenance", {}).get("rank8_result") != {
            "bytes":87269,
            "sha256":"16cb14c779dc1c69e96eecaa6d952d90a01680631f041ed821ecd774c1b74d92"}:
        raise ValueError("fixed completed rank8 result provenance")


def validate_metadata(manifest, cv, pcm_raw, lengths, b, meter):
    if (manifest.get("schema") != "hepta.global-ndu-development64-inputs.v1"
            or manifest.get("samples_per_modality_per_split") != 64
            or manifest.get("labels_fed_to_model") is not False
            or manifest.get("labels_used_for_selection") is not False
            or manifest.get("validation_test_previously_exposed") is not True
            or manifest.get("pristine_confirmation") is not False
            or manifest.get("same_semantic_multimodal_context") is not False):
        raise ValueError("unchanged development input scope")
    original = b["original_fourteen_input_pins"]
    if (set(original) != {"INPUT_MANIFEST.json", *manifest["files"]}
            or manifest["files"] != {k:v for k,v in original.items()
                                    if k != "INPUT_MANIFEST.json"}
            or original["INPUT_MANIFEST.json"] != b["inputs"]["INPUT_MANIFEST.json"]):
        raise ValueError("original fourteen pins via manifest")
    speech = manifest["speech"]
    train = speech["split_records"]["train"]
    if (speech.get("selected_speakers_disjoint") is not True
            or train["source_rows"] != list(TRAIN_ROWS)
            or train["pcm_output"] != "speech.train.s16le"
            or train["valid_output"] != "speech.train.valid.u32le"
            or len(train["selected_records"]) != 64):
        raise ValueError("exact original train rows and masks")
    speakers = []
    records = train["selected_records"]
    for i, (record, length) in enumerate(zip(records, lengths)):
        meter.add("metadata_rows_checked", 1)
        if (type(record["source_row"]) is not int
                or record["source_row"] != TRAIN_ROWS[i]
                or type(record["valid_samples"]) is not int
                or record["valid_samples"] != length):
            raise ValueError("PCM row and mask provenance")
        speaker = record["speaker"]
        if type(speaker) is not str or not 0 < len(speaker) <= 128:
            raise ValueError("bounded actual speaker identity")
        if speaker not in speakers:
            speakers.append(speaker)
        block = pcm_raw[i*8192:(i+1)*8192]
        meter.add("pcm_prefix_sha256_bytes", len(block))
        if hashlib.sha256(block).hexdigest() != record["pcm_prefix_sha256"]:
            raise ValueError("full padded PCM prefix identity")
    if len(speakers) != 4:
        raise ValueError("four actual train speakers")
    if (cv.get("schema") != "hepta.speech-speakerfold-rank8-cv-selection.v1"
            or cv.get("rank") != 8 or cv.get("selected_ridge") != 1000
            or cv.get("validation_used") is not False
            or cv.get("test_used") is not False
            or cv.get("actual_speaker_membership_verified") is not True
            or cv.get("speakers") != 4
            or cv.get("encoder_pretrained_on_original_training_speakers") is not True
            or cv.get("label_values_fed_to_model") is not False
            or cv.get("speaker_metadata_used_only_for_training_fold_assignment") is not True
            or len(cv.get("candidates", [])) != 4
            or len(cv.get("folds", [])) != 4
            or tuple(c["ridge"] for c in cv["candidates"]) != RIDGES):
        raise ValueError("original sealed train-only CV metadata")
    fold_rows = []
    for k, (speaker, fold) in enumerate(zip(speakers, cv["folds"])):
        held = tuple(i for i,r in enumerate(records) if r["speaker"] == speaker)
        training = tuple(i for i in range(64) if i not in held)
        if (held != tuple(range(k*16, (k+1)*16))
                or type(fold["fold"]) is not int or fold["fold"] != k
                or fold["held_rows"] != list(held)
                or fold["training_rows"] != list(training)
                or any(type(i) is not int for i in fold["held_rows"]+fold["training_rows"])
                or fold["held_speakers"] != 1 or fold["training_speakers"] != 3
                or fold["subspace"]["train_rows"] != list(training)
                or fold["subspace"]["fit_row_count"] != 48
                or fold["subspace"]["rank"] != 8
                or fold["subspace"]["target_used_for_preprocessing"] is not False
                or len(fold["fits"]) != 4
                or tuple(x["ridge"] for x in fold["fits"]) != RIDGES):
            raise ValueError("actual speaker-held rows and fold training lineage")
        for ridge, fit in zip(RIDGES, fold["fits"]):
            if (fit["head"]["ridge"] != ridge
                    or fit["head"]["train_rows"] != list(training)
                    or fit["head"]["dimension"] != 9
                    or fit["head"]["penalty_includes_intercept"] is not True
                    or fit["head"]["transformed_target_surrogate"] is not True):
                raise ValueError("original folded head training lineage")
        fold_rows.append((training, held))
    return tuple(fold_rows)


@dataclass(frozen=True)
class BoundOOF:
    outputs: tuple
    pcm_int16: tuple
    lengths: tuple
    folds: tuple
    input_snapshots: tuple

    def snapshot_map(self):
        return dict(self.input_snapshots)


def load_oof(paths, bindings, meter):
    check_bindings(bindings)
    if type(paths) is not dict or set(paths) != set(NAMES):
        raise ValueError("only eight explicit input paths")
    snapshots = tuple((name,exact_read(paths[name],bindings["inputs"][name],meter))
                      for name in NAMES)
    raw = dict(snapshots)
    if len(raw["speech.train.s16le"]) != 524288 or len(raw["speech.train.valid.u32le"]) != 256:
        raise ValueError("exact PCM and mask bytes")
    lengths = struct.unpack("<64I",raw["speech.train.valid.u32le"])
    meter.add("length_words_decoded",64)
    if any(not 1 <= n <= 4096 for n in lengths):
        raise ValueError("positive bounded masks")
    pcm = struct.unpack("<262144h",raw["speech.train.s16le"])
    meter.add("pcm_int16_decoded",len(pcm))
    for i,n in enumerate(lengths):
        for value in pcm[i*4096+n:(i+1)*4096]:
            meter.add("pcm_padding_values_checked",1)
            if value != 0:
                raise ValueError("unchanged zero padding")
    folds = validate_metadata(
        decode_json(raw["INPUT_MANIFEST.json"]),decode_json(raw["CV_SELECTION.json"]),
        raw["speech.train.s16le"],lengths,bindings,meter)
    # The inherited parser's hidden=True means the exact [-1,1] word gate.
    # Here it validates saved post-tanh output, not a new hidden extraction.
    outputs = tuple(parse_npy_f64(raw[n],(64,4096),meter,hidden=True) for n in OOF_NAMES)
    return BoundOOF(outputs,pcm,lengths,folds,snapshots)


def check_unchanged(paths, bindings, before, meter):
    snapshots = before.snapshot_map()
    for name in NAMES:
        raw = exact_read(paths[name],bindings["inputs"][name],meter)
        if raw != snapshots[name]:
            raise ValueError("OOF input changed after exact algebra")
    return True
