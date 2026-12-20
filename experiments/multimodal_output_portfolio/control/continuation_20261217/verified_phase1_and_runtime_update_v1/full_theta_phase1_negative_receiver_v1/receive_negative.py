"""One bounded independent reception of the saved Phase-I negative result.

Only two pinned, standard-library data receivers are imported. No producer,
model, Torch, codec, VJP, optimizer, root search, subprocess or network is used.
Media quality is inherited only after exact bytes and target identities equal
the previously independently decoded baseline. Otherwise this scope is
inconclusive and preserves a failure receipt; no unsupported quality is accepted.
"""
import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile
from fractions import Fraction as F

LABELS = ("lambda_1", "lambda_1_2", "lambda_1_4")
IDS = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
CORE_SHA = "1b21a2733525f0aef152fa1e98b3e8d91cec463b5c7775d8059a199edb00e73a"
RATIONAL_SHA = "6900cb547f15c4ce06bfbd7adc7baba5ced5ce2d69e1a17694bb77f82e4506c4"
PRODUCER_SHA = "7fc73e8c4e7ad0954b6af9acf21e01abdc542e3ff6957c68cb2009db73400b9c"
SCIENCE_INPUT_SHA = "a06f20b6ae643d959c988fa88f691dfffe64f53417ef6b162dd63eae2453f47f"
BASELINE_SHA = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
OLD_MANIFEST_SHA = "fe18c36851b20d97e39b3662a9e3ee6ce4934997bd5fb07470cb5bcc78a607ce"
BASELINE_ASSESSMENT_SHA = "df1315513267fef0f1a3eb2651e134d4c16b6f5379c8dbd1576edf6df442f4b0"
MEDIA_RECEIPT_SHA = "51b7e9c0ab4aa962dd6ca70c52b937a7b518921e49b48105c628fc881d86f128"
MANIFEST_SHA = "93c8455a78603fec49a6702ad34d1ab0432f733696164e0250a3094671c5551e"
START_CPU, START_WALL = time.process_time(), time.monotonic()
CHECKS, READ_BYTES = 0, 0
CORE, RAT, SPEC = None, None, None
OBSERVATIONS = {}
RUNTIME = {}
FILE_CAP, READ_CAP, CHECK_CAP = 8 << 20, 512 << 20, 32000000


def check(_phase=None, _count=None):
    checks = CHECKS + (CORE.CHECKS if CORE else 0) + (RAT.CHECKS if RAT else 0)
    if (time.process_time() - START_CPU > 60 or time.monotonic() - START_WALL > 90
            or READ_BYTES > READ_CAP or checks > CHECK_CAP):
        raise RuntimeError("fixed saved-data reception work budget exceeded")
    if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > 1 << 30:
        raise RuntimeError("observed receiver RSS exceeds one GiB")


def need(ok, why):
    global CHECKS
    CHECKS += 1
    if CHECKS % 1024 == 0:
        check()
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def read(path, pin=None, cap=FILE_CAP):
    global READ_BYTES
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path and 0 <= cap <= FILE_CAP,
         "canonical bounded input path")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink() and before.st_size <= cap,
         "ordinary complete input file")
    with path.open("rb") as handle:
        opened = os.fstat(handle.fileno())
        raw = handle.read(cap + 1)
        closed = os.fstat(handle.fileno())
    after = path.lstat()
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stamp(before) == stamp(opened) == stamp(closed) == stamp(after)
         and len(raw) == before.st_size, "stable complete byte read")
    READ_BYTES += len(raw)
    if pin is not None:
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "complete input size and SHA256")
    check()
    return raw


def read_pin(pin):
    need(type(pin) is dict and type(pin["bytes"]) is int and 0 <= pin["bytes"] <= FILE_CAP
         and type(pin["sha256"]) is str and len(pin["sha256"]) == 64, "complete bounded file pin")
    return read(pin["path"], pin, pin["bytes"])


def relative(name):
    need(type(name) is str and name and not name.startswith("/")
         and all(part not in ("", ".", "..") for part in name.split("/")), "canonical relative artifact name")
    return name


def import_data_module(name, pin, size, expected_sha):
    raw = read_pin(pin)
    need(len(raw) == size and sha(raw) == expected_sha, "unchanged reviewed data-only dependency")
    spec = importlib.util.spec_from_file_location(name, pin["path"])
    need(spec is not None and spec.loader is not None, "explicit pinned data module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def expected_names():
    names = ["ADMISSION.json", "BANK_TRAIN.json", "ORIGINAL_TRAIN_FLOORS.json",
             "ANCHOR_ADMISSION.json", "BASELINE_PHASEI_STATUS.json", "NATIVE_GRADIENTS.json",
             "DIRECTION.f64le", "FINITE_PROPOSAL.json", "CANDIDATES_FROZEN.json",
             "TRAIN_DECISION_FROZEN.json", "INPUT_OUTPUT_POSTIMAGES.json",
             "PROGRESS_FINAL.json", "RUNTIME.json", "RESULT.json", "ARTIFACT_MANIFEST.json"]
    names += ["gradients/%02d.f32le" % i for i in range(48)]
    for label in LABELS:
        names += ["checkpoints/" + label + suffix for suffix in (".f32le", ".layout.json", ".edit.json")]
        names += ["trees/" + label + "/train/%02d.zip" % i for i in range(8)]
        names += ["structures/" + label + ".json", "assessments/" + label + "-train.json",
                  "endpoints/" + label + ".json"]
    need(len(names) == len(set(names)) == 105, "whole original fixed artifact menu")
    return set(names)


def manifest_admission():
    pin = SPEC["producer"]["manifest"]
    need(pin["bytes"] == 13353 and pin["sha256"] == MANIFEST_SHA, "observed original Phase-I manifest")
    raw = read_pin(pin)
    obj = parse(raw)
    need(obj["schema"] == "complete-normal-or-failure-prefix.v1"
         and obj["scientific_status"] == "COMPLETE_FIXED_THREE_ENDPOINT_PHASEI_RESTORATION"
         and obj["fixed_menu_completed"] is True and obj["publication_complete"] is True
         and obj["all_files_created_exclusively"] is True, "complete original publication")
    root = Path(SPEC["producer"]["actual_root"])
    need(root.is_absolute() and root.resolve() == root
         and Path(pin["path"]) == root / "ARTIFACT_MANIFEST.json", "fixed actual data root")
    rows = obj["files"]
    need(len(rows) == 104 and len({r["name"] for r in rows}) == 104, "104 original nonmanifest files")
    files = {}
    for row in rows:
        name = relative(row["name"])
        need(type(row["bytes"]) is int and 0 <= row["bytes"] <= FILE_CAP, "original per-file bound")
        files[name] = {"path": str(root / name), "bytes": row["bytes"], "sha256": row["sha256"]}
    files["ARTIFACT_MANIFEST.json"] = pin
    need(set(files) == expected_names()
         and sum(r["bytes"] for r in rows) == obj["payload_bytes"]
         and sum(r["bytes"] for r in files.values()) == 207845528, "exact normal original full byte menu")
    observed = []
    for directory, directories, names in os.walk(root, followlinks=False):
        need(all(not (Path(directory) / name).is_symlink() for name in directories), "ordinary original subdirectories")
        observed.extend((Path(directory) / name).relative_to(root).as_posix() for name in names)
    need(len(observed) == 105 and set(observed) == set(files), "dedicated actual output inventory")
    for name in sorted(files):
        read_pin(files[name])
    return files


def load_json(files, name):
    return parse(read_pin(files[name]))


def same_record_pin(record, name, files):
    need(record == {"name": name, "bytes": files[name]["bytes"], "sha256": files[name]["sha256"]},
         "producer record binds complete original file")


def reference_admission():
    references = SPEC["references"]
    old_manifest = parse(read_pin(references["original_manifest"]))
    need(references["original_manifest"]["sha256"] == OLD_MANIFEST_SHA
         and old_manifest["publication_complete"] is True and old_manifest["fixed_menu_completed"] is True,
         "original full-theta raw data identity")
    old_files = {r["name"]: r for r in old_manifest["files"]}
    media_raw = read_pin(references["media_receipt"])
    need(len(media_raw) == 433687 and sha(media_raw) == MEDIA_RECEIPT_SHA,
         "ROOT-received independent actual codec/target result")
    media = parse(media_raw)
    need(media["normal"] is True and media["schema"] == "independent-full-theta-media-reception.v1"
         and media["original_manifest"]["sha256"] == OLD_MANIFEST_SHA
         and media["scope"]["all_quality_pairs_and_feedback_words_match_original_records"] is True,
         "previous independent complete media quality and feedback reception")
    execution = parse(read_pin(references["media_execution"]))
    terminal = execution["terminal"]
    need(terminal["exit_code"] == 0, "persisted normal original media receiver terminal")
    published = parse(terminal["output"].encode("utf-8"))
    need(published["normal"] is True and published["sha256"] == MEDIA_RECEIPT_SHA
         and published["bytes"] == len(media_raw), "actual original media receipt publication")
    need(type(references["normal_observation_pins"]) is list
         and references["normal_observation_pins"], "original reference observation records retained")
    for pin in references["normal_observation_pins"]:
        read_pin(pin)
    return old_files, media


def source_admission(files):
    original = parse(read_pin(SPEC["producer"]["input"]))
    need(SPEC["producer"]["input"]["sha256"] == SCIENCE_INPUT_SHA
         and original["schema"] == "neural-media-full-theta-phase1-restoration.v1"
         and original["sources"]["run_restoration.py"]["sha256"] == PRODUCER_SHA,
         "fixed scientific source and input; no post-result menu amendment")
    need(original["train_ids"] == list(IDS) and original["eval_ids"] == []
         and original["menu"]["endpoint_labels"] == list(LABELS)
         and original["menu"]["quality_rows"] == 288 and original["menu"]["quality_VJP_rows"] == 48,
         "complete original train-only fixed proposal")
    need(set(SPEC["producer"]["sources"]) == set(original["sources"]) and len(original["sources"]) == 12,
         "complete original twelve-source closure")
    for name, pin in SPEC["producer"]["sources"].items():
        old = original["sources"][name]
        need((pin["bytes"], pin["sha256"]) == (old["bytes"], old["sha256"]), "unchanged original source bytes")
        read_pin(pin)
    need(type(SPEC["producer"]["normal_observation_pins"]) is list
         and SPEC["producer"]["normal_observation_pins"], "ROOT original producer observations retained")
    for pin in SPEC["producer"]["normal_observation_pins"]:
        read_pin(pin)
    terminal_raw = parse(read_pin(SPEC["producer"]["terminal_observation"]))
    need(terminal_raw["isError"] is False and terminal_raw["structuredContent"] is None
         and len(terminal_raw["content"]) == 1 and terminal_raw["content"][0]["type"] == "text",
         "exact saved original terminal response representation")
    terminal = parse(terminal_raw["content"][0]["text"].encode("utf-8"))
    need(terminal["job_id"] == "1a295681260-d253-ed9" and terminal["exit_code"] == 0
         and terminal["state"] == "succeeded" and terminal["terminal_publication_confirmed"] is True
         and terminal["output_complete"] is True and terminal["output_durable"] is True
         and terminal["cancelled"] is False and terminal["timed_out"] is False
         and terminal["automatic_retry"] is False, "preserved actual normal original producer terminal")
    result = load_json(files, "RESULT.json")
    need(result["status"] == "COMPLETE_FIXED_THREE_ENDPOINT_PHASEI_RESTORATION"
         and result["fixed_menu_completed"] is True and result["publication_complete"] is True
         and result["input_sha256"] == SCIENCE_INPUT_SHA, "same actual normal producer result")
    return original, result


def frozen_proposal_admission(files, original):
    frozen = load_json(files, "CANDIDATES_FROZEN.json")
    need(frozen["schema"] == "three-PhaseI-F32-endpoints-before-actual-selection.v1"
         and frozen["all_three_checkpoints_frozen_before_first_new_actual_tree"] is True
         and frozen["train_context_ids"] == list(IDS) and frozen["eval_loaded"] is False
         and frozen["automatic_additional_rounds"] == 0
         and frozen["fixed_menu"] == original["menu"]
         and frozen["quality_targets"] == "max(original_kappa, original_theta0_quality)",
         "original all-candidate freeze and added Phase-I target semantics")
    need(frozen["baseline"] == original["checkpoint"]
         and frozen["baseline_assessment"] == original["baseline_assessment"]
         and frozen["baseline"]["sha256"] == BASELINE_SHA, "same complete original anchor")
    for field, name in (("native_gradients", "NATIVE_GRADIENTS.json"),
                        ("direction", "DIRECTION.f64le"), ("finite_proposal", "FINITE_PROPOSAL.json")):
        same_record_pin(frozen[field], name, files)
    need(set(frozen["candidates"]) == set(LABELS), "all three original candidates retained")
    for label in LABELS:
        for key, suffix in (("checkpoint", ".f32le"), ("layout", ".layout.json"), ("edit_file", ".edit.json")):
            same_record_pin(frozen["candidates"][label][key], "checkpoints/" + label + suffix, files)
    native = load_json(files, "NATIVE_GRADIENTS.json")
    proposal = load_json(files, "FINITE_PROPOSAL.json")
    adapted = CORE.adapt_native_records(native["records"], proposal)
    need(native["totals"] == {"initial": 8, "advance": 64, "policy": 72, "head": 608,
                             "nontext_proxy": 456, "VJP_entered": 48, "VJP_returned": 48}
         and native["full_theta_shared"] is True and native["foundation_encoder_calls"] == 0,
         "retained original native VJP schedule; not replayed")
    for index, pin in enumerate(adapted["row_pins"]):
        name = "gradients/%02d.f32le" % index
        need(pin["name"] == name and pin["bytes"] == files[name]["bytes"] == 3308492
             and pin["sha256"] == files[name]["sha256"], "all native gradients retained by full-byte identity")
    need(files["DIRECTION.f64le"]["bytes"] == 6616984, "complete saved realized direction")
    return frozen, {"native_files": 48, "native_words_preserved": 39701904,
                    "unique_native_bytes_hashed": 158807616, "full_native_hash_passes": 2,
                    "native_words_algebraically_reconstructed": 0,
                    "coefficient_cleanup": adapted["cleanup_receipt"],
                    "full_Gram_entries_recomputed": 0, "Hildreth_updates_replayed": 0,
                    "optimality_or_VJP_correctness_proved": False}


def media_members(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        items = archive.infolist()
        need(len(items) == len({i.filename for i in items}) == 78
             and sum(i.file_size for i in items) <= 2 << 20
             and all(i.compress_type == zipfile.ZIP_STORED and i.file_size == i.compress_size
                     for i in items), "bounded original stored ZIP container, not a codec call")
        names = archive.namelist()
        need(names[:2] == ["TREE.json", "CALLS.json"], "original archive header order")
        return [archive.read(name) for name in names[2:]]


def baseline_inputs(original, old_files, media):
    ref = SPEC["references"]
    bank_raw = read_pin(ref["bank_manifest"])
    need(ref["bank_manifest"]["sha256"] == original["bank_manifest"]["sha256"]
         == "909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c",
         "unchanged original empirical bank")
    bank = parse(bank_raw)
    need(len(bank["packets"]) == 16 and len({p["participant_id"] for p in bank["packets"]}) == 16,
         "original participant-disjoint bank")
    packets = [p for p in bank["packets"] if p["split"] == "train"]
    need([p["video_id"] for p in packets] == list(IDS), "unchanged original train ordering")
    checkpoint = read_pin(ref["baseline_checkpoint"])
    need(len(checkpoint) == 3308492 and sha(checkpoint) == BASELINE_SHA, "full original checkpoint")
    saved = parse(read_pin(ref["baseline_assessment"]))
    need(ref["baseline_assessment"]["sha256"] == BASELINE_ASSESSMENT_SHA
         == original["baseline_assessment"]["sha256"], "unchanged original actual baseline assessment")
    need(len(ref["baseline_trees"]) == 8, "complete original baseline tree references")
    accepted = {r["name"]: r for r in media["hot"] if r["name"].startswith("trees/baseline/train/")}
    need(len(accepted) == 8, "previous independent media acceptance for every baseline context")
    trees, archives, target_texts, media_references = [], [], [], []
    for context, (packet, pin) in enumerate(zip(packets, ref["baseline_trees"])):
        name = "trees/baseline/train/%02d.zip" % context
        need((pin["bytes"], pin["sha256"]) ==
             (old_files[name]["bytes"], old_files[name]["sha256"]) ==
             (original["baseline_trees"][context]["bytes"], original["baseline_trees"][context]["sha256"]),
             "baseline archive pinned to old raw reception and original Phase-I input")
        raw = read_pin(pin)
        tree = RAT.tree_snapshot(raw, packet, BASELINE_SHA)
        archived = media_members(raw)
        record, receipt = tree["original_record"], accepted[name]
        need(receipt["video_id"] == IDS[context] and receipt["checkpoint_sha256"] == BASELINE_SHA
             and receipt["media_members_checked"] == 76 and receipt["mode_counts"] == [19] * 4
             and receipt["target_sha256"] == record["targets_sha256"]
             and receipt["qualities"] == [p["quality"] for p in record["payloads"]]
             and receipt["decoded_valid"] == [p["decoded_valid"] for p in record["payloads"]]
             and receipt["structural_complete"] == [p["structural_complete"] for p in record["payloads"]],
             "all original baseline saved quality/completion fields independently accepted")
        feedback = b"".join(bytes.fromhex(p["feedback_f64_hex"]) for p in record["payloads"])
        need(len(feedback) == receipt["feedback_all_f64le_bytes"] == 9728
             and sha(feedback) == receipt["feedback_all_f64le_sha256"],
             "whole baseline feedback bytes bound to independent reference")
        text_pin = ref["train_text_targets"][context]
        need(text_pin["sha256"] == packet["targets"][0]["sha256"]
             and text_pin["bytes"] == packet["targets"][0]["bytes"], "same original text target")
        text = read_pin(text_pin)
        need(all(blob == text for payload, blob in zip(record["payloads"], archived)
                 if payload["mode"] == "text"), "every baseline text payload equals the original target bytes")
        trees.append(tree)
        archives.append(archived)
        target_texts.append(text)
        media_references.append({"context": context, "baseline_archive_sha256": pin["sha256"],
                                 "target_sha256": record["targets_sha256"], "payloads": 76,
                                 "previous_independent_media_receipt_sha256": MEDIA_RECEIPT_SHA})
    return checkpoint, packets, trees, archives, target_texts, saved, media_references


def literal_partition(cohort, label):
    roots, children = {}, {}
    for context, tree in enumerate(cohort):
        roots.setdefault(tree["root"], []).append(context)
        for branch in tree["branches"]:
            children.setdefault(branch["key"], []).extend([[context, i] for i in branch["indices"]])
    root_groups, child_groups = sorted(roots.values()), sorted(children.values())
    owner = {c: index for index, group in enumerate(root_groups) for c in group}
    invalid = [{"members": group, "root_classes": sorted({owner[c] for c, _leaf in group})}
               for group in child_groups if len({owner[c] for c, _leaf in group}) != 1]
    # Preserve the WHOLE global child grouping before any nested representation.
    # A child alias spanning roots is never split to make an invalid filtration pass.
    OBSERVATIONS.setdefault("literal_partitions", {})[label] = {
        "root_classes": root_groups, "global_child_members": child_groups,
        "cross_root_child_aliases": invalid}
    need(not invalid, "global child alias crosses observable roots; nested-domain unavailable")
    nested = [{"contexts": group, "group_members": [members for members in child_groups
              if owner[members[0][0]] == index]} for index, group in enumerate(root_groups)]
    CORE.canonical_partition(nested)
    return {"roots": root_groups, "children": child_groups, "nested": nested,
            "counts": [[node["integer_counts"] for node in tree["original_record"]["policy_nodes"]]
                       for tree in cohort]}


def parameter_receipt(index, files, frozen, baseline, direction):
    label = LABELS[index]
    name = "checkpoints/" + label + ".f32le"
    candidate = read_pin(files[name])
    checkpoint_sha = files[name]["sha256"]
    layout = {"layout": CORE.layout(), "parameters": 827123,
              "initial_fusion": "typed-text-image-audio-video-4x768-to-4x4-v2",
              "static_output_feedback": False, "sha256": checkpoint_sha}
    need(load_json(files, "checkpoints/" + label + ".layout.json") == layout,
         "full original sixteen-block nonstatic layout")
    receipt = CORE.verify_endpoint(index, baseline, BASELINE_SHA, direction, candidate, checkpoint_sha, check)
    saved = load_json(files, "checkpoints/" + label + ".edit.json")
    original = saved["edit"]
    need(saved["baseline_sha256"] == BASELINE_SHA and saved["candidate_sha256"] == checkpoint_sha
         and saved["lambda_f64_hex"] == receipt["lambda_f64_hex"]
         and original == frozen["candidates"][label]["edit"], "exact original edit report binding")
    need(CORE.fraction(original["actual_L2_squared"]) == CORE.fraction(receipt["edit_l2_squared"])
         and original["actual_L2_at_most_one_eighth"] is True
         and original["actual_post_F32_edit_checked"] is True, "actual F32 L2, separately from nominal Linf")
    exact_units = CORE.fraction(receipt["edit_l2_squared"]) * (1 << 298)
    need(exact_units.denominator == 1 and str(exact_units.numerator) ==
         original["squared_edit_units_2pow_minus298"]
         and original["squared_edit_denominator"] == str(1 << 298)
         and original["changed_parameter_words"] == receipt["changed_bit_words"],
         "complete exact F32 edit statistics")
    need(len(original["blocks"]) == len(saved["arithmetic"]) == 16, "all original block records")
    for source, arithmetic, actual in zip(original["blocks"], saved["arithmetic"], receipt["blocks"]):
        square = CORE.fraction(actual["edit_l2_squared"]) * (1 << 298)
        need(square.denominator == 1 and source == {
            "name": actual["name"], "parameter_words": actual["bytes"] // 4,
            "changed_words": actual["changed_bit_words"],
            "squared_edit_units_2pow_minus298": str(square.numerator)}, "every original block edit")
        need(arithmetic == {"name": actual["name"], "offset_words": actual["offset"] // 4,
            "parameter_words": actual["bytes"] // 4,
            "box_projected_coordinates": actual["clipped_before_RNE_words"],
            "separate_F64_multiply_add_then_box_then_F32_RNE": True}, "original actual update arithmetic")
    return receipt


def inherit_media(label, context, tree, current, baseline_tree, previous, target_text):
    record, old = tree["original_record"], baseline_tree["original_record"]
    need(record["video_id"] == old["video_id"] and record["targets_sha256"] == old["targets_sha256"]
         and len(current) == len(previous) == 76, "same context, targets and complete physical payload indexing")
    differences = []
    fields = ("mode", "bytes", "sha256", "decoded_valid", "decode_status",
              "structural_complete", "feedback_f64_hex", "quality")
    for index, (raw, before, saved, original) in enumerate(zip(
            current, previous, record["payloads"], old["payloads"])):
        if raw != before:
            differences.append({"payload": index, "baseline_bytes": len(before), "candidate_bytes": len(raw),
                                "baseline_sha256": sha(before), "candidate_sha256": sha(raw)})
        else:
            need(all(saved[key] == original[key] for key in fields),
                 "identical media and target inherit only independently accepted codec/quality fields")
    OBSERVATIONS.setdefault("media_byte_comparisons", []).append({
        "label": label, "context": context, "compared_payloads": 76,
        "byte_differences": differences, "new_codec_calls": 0})
    need(not differences, "saved media differs: this no-codec inheritance scope is inconclusive")
    text = []
    for index, (payload, raw) in enumerate(zip(record["payloads"], current)):
        if payload["mode"] == "text":
            text.append({"payload": index, "bytes": len(raw), "sha256": sha(raw),
                         "target_sha256": sha(target_text), "exact_target_bytes_equal": raw == target_text,
                         "exact_quality_one": RAT.rat(payload["quality"]) == 1,
                         "decoded_valid": payload["decoded_valid"]})
    need(len(text) == 19, "complete per-context actual text equality menu")
    return text


def structure_record(cohort, baseline, original_partition, current_partition, text_checks):
    same_global = (original_partition["roots"] == current_partition["roots"]
                   and original_partition["children"] == current_partition["children"])
    contexts, same_cells, same_partitions = [], True, same_global
    for context, (tree, old) in enumerate(zip(cohort, baseline)):
        before_nodes, after_nodes = old["original_record"]["policy_nodes"], tree["original_record"]["policy_nodes"]
        changed = [{"node": index, "before": a["integer_counts"], "after": b["integer_counts"]}
                   for index, (a, b) in enumerate(zip(before_nodes, after_nodes))
                   if a["integer_counts"] != b["integer_counts"]]
        groups, before = {}, {}
        for branch in tree["branches"]:
            groups.setdefault(branch["key"], []).extend(branch["indices"])
        for branch in old["branches"]:
            before.setdefault(branch["key"], []).extend(branch["indices"])
        old_members = sorted(before.values(), key=lambda row: row[0])
        new_members = sorted(groups.values(), key=lambda row: row[0])
        equal = old_members == new_members
        same_cells, same_partitions = same_cells and not changed, same_partitions and equal
        text_bad = [i for i, leaf in enumerate(tree["leaves"]) if leaf["quality"][0] != 1]
        contexts.append({
            "context": context, "video_id": tree["video_id"],
            "all9_actual_Hamilton16_counts": [node["integer_counts"] for node in after_nodes],
            "all9_actual_fine64": [node["fine64"] for node in tree["audit"]],
            "changed_Hamilton16_nodes": changed, "legacy_cell_unchanged": not changed,
            "before_public_groups": old_members, "after_public_groups": new_members,
            "partition_membership_unchanged": equal,
            "actual_public_key_digests": [RAT.pub(key) for key in groups],
            "public_key_identity_not_required_to_equal_old_state": True,
            "text_quality_not_one_leaves": text_bad, "all73_actual_text_qualities_one": not text_bad,
            "actual19_text_payload_checks": text_checks[context],
            "all19_actual_text_bytes_equal": all(x["exact_target_bytes_equal"] for x in text_checks[context]),
            "all_five_actions": all(node["legal_actions"] == list(range(5)) for node in after_nodes),
            "domain_failures": tree["domain"], "incomplete_paths": tree["incomplete"],
        })
    return {"contexts": contexts, "legacy_cell_unchanged": same_cells,
            "before_root_context_classes": original_partition["roots"],
            "after_root_context_classes": current_partition["roots"],
            "root_public_alias_membership_unchanged": original_partition["roots"] == current_partition["roots"],
            "before_global_child_members": original_partition["children"],
            "after_global_child_members": current_partition["children"],
            "whole_cohort_public_partition_unchanged": same_global,
            "public_partition_membership_unchanged": same_partitions,
            "algorithm_cell_status": "UNCHANGED" if same_cells else "CELL_EXIT",
            "algorithm_partition_status": "UNCHANGED" if same_partitions else "PARTITION_CHANGED",
            "algorithm_fixed_cell_accept": same_cells and same_partitions,
            "fixed_fine64_cell_assumed": False, "scientific_gates_independent_of_cell_status": True,
            "complete_actual_rows_saved_before_profile_availability_is_considered": True}


def quality_rows(assessment):
    result, available = [], {}
    for law in RAT.LAWS:
        record = assessment["laws"][law]
        available[law] = record["available"]
        if record["available"]:
            need(len(record["quality"]) == 32, "all exact original quality coordinates")
            result.extend({"law": law, **row} for row in record["quality"])
        else:
            need(record["quality"] == [], "unavailable law is not a partial quality average")
            result.extend({"law": law, "context": c, "modality": m, "expected": None}
                          for c in range(8) for m in range(4))
    return result, available


def quality_status(classification):
    rows = []
    for item in classification["rows"]:
        row = {"law": item["law"], "context": item["context"], "modality": item["modality"],
               "available": item["available"]}
        if item["available"]:
            row.update(q0=item["baseline_quality"], quality=item["actual_quality"],
                       kappa=item["original_kappa"], target=item["new_nonregression_bound"],
                       kappa_margin=item["original_kappa_margin"],
                       baseline_nonregression_margin=item["baseline_nonregression_margin"],
                       target_margin=RAT.pair(RAT.rat(item["actual_quality"]) -
                                              RAT.rat(item["new_nonregression_bound"])),
                       deficit=item["deficit"], original_kappa_pass=item["original_kappa_pass"],
                       baseline_nonregression_pass=item["baseline_nonregression_pass"])
        rows.append(row)
    all_available = all(classification["law_available"].values())
    return {"rows": rows, "all_laws_available": all_available,
            "max_deficit": classification["quality_max_deficit"],
            "sum_deficit": classification["quality_total_deficit"],
            "all96_original_kappa_pass": classification["all_original_96_quality_gates_pass"],
            "all96_baseline_nonregression_pass": classification["all_96_added_baseline_nonregression_gates_pass"],
            "all96_target_pass": all_available and RAT.rat(classification["quality_max_deficit"]) == 0,
            "quality_anchor_is_original_theta0": True,
            "nonregression_is_explicit_additional_PhaseI_requirement": True}


def decision_record(baseline_status, endpoints, classifications, parameters, files):
    selection = CORE.choose_restoration(classifications, parameters)
    start = (RAT.rat(baseline_status["max_deficit"]), RAT.rat(baseline_status["sum_deficit"]))
    rows, eligible, feasible, inside = [], [], [], []
    for index, label in enumerate(LABELS):
        item, classification = endpoints[label], classifications[index]
        status, structure = item["quality"], item["structure"]
        full_domain = item["comparison"]["complete_candidate"] and item["comparison"]["domain_valid_candidate"]
        all_text = all(c["all73_actual_text_qualities_one"] and c["all19_actual_text_bytes_equal"]
                       for c in structure["contexts"])
        all_actions = all(c["all_five_actions"] for c in structure["contexts"])
        common_quality = status["all96_target_pass"] and full_domain and all_text and all_actions
        nonregression = status["all96_baseline_nonregression_pass"]
        norm = item["edit"]["actual_L2_at_most_one_eighth"]
        value = (RAT.rat(status["max_deficit"]), RAT.rat(status["sum_deficit"])) if status["all_laws_available"] else None
        descent = value is not None and value < start
        accepted = descent and full_domain and all_text and all_actions and nonregression and norm
        need(accepted == classification["eligible_strict_restoration_progress"],
             "independent complete scientific and parameter acceptance agree")
        primary = item["comparison"]["laws"]["continuous_q"]["profiles"]["implicit_cubic_q8over9"]
        original_gate = status["all96_original_kappa_pass"] and full_domain and primary.get("strict_unquantized_improvement", False)
        rows.append({"label": label, "checkpoint": item["checkpoint"], "layout": item["layout"],
                     "quality_residual": None if value is None else [RAT.pair(x) for x in value],
                     "strict_actual_lexicographic_residual_descent": descent,
                     "all96_baseline_nonregression": nonregression,
                     "actual_domain_and_complete": full_domain, "all_actual_text_equalities": all_text,
                     "all_five_actions": all_actions, "actual_F32_edit_L2_pass": norm,
                     "original_training_gate_pass": original_gate,
                     "new_PhaseI_common_quality_gate_pass": common_quality,
                     "local_fixed_cell_accept": structure["algorithm_fixed_cell_accept"],
                     "algorithm_cell_status": structure["algorithm_cell_status"],
                     "algorithm_partition_status": structure["algorithm_partition_status"],
                     "eligible_actual_restoration_point": accepted})
        if common_quality:
            feasible.append(label)
        if accepted:
            eligible.append((value[0], value[1], RAT.rat(parameters[index]["edit_l2_squared"]), index, label))
            if structure["algorithm_fixed_cell_accept"]:
                inside.append(label)
    selected_index = selection["accepted_progress_index"]
    selected = None if selected_index is None else LABELS[selected_index]
    feasible_selected = selected is not None and endpoints[selected]["quality"]["all96_target_pass"]
    state = ("COMMON_FEASIBLE_CHECKPOINT_PENDING_ROOT_RECEPTION" if feasible_selected else
             "PARTIAL_RESTORATION" if selected is not None else "NO_ACCEPTED_RESTORATION_DIRECTION")
    need(selected == (min(eligible)[-1] if eligible else None), "complete train-only lexicographic selection")
    return {"schema": "actual-train-only-three-law-PhaseI-decision.v1",
            "baseline_residual": [RAT.pair(x) for x in start], "candidates": rows,
            "eligible_labels": [row[-1] for row in sorted(eligible)],
            "eligible_labels_inside_old_cell": inside,
            "all_scientifically_common_quality_feasible_labels": feasible,
            "selected_restoration_label": selected, "thetaF_label": selected if feasible_selected else None,
            "restoration_status": state, "automatic_adoption": False,
            "original_training_gate_not_substituted_by_PhaseI_feasibility": True,
            "NDU_not_used_to_rank_restoration_points": True, "eval_used": False,
            "objective_arms_started": 0, "cold_reloads_performed": 0,
            "fixed_cell_exit_is_reported_not_relabelled_as_scientific_failure": True,
            "new_contract_allows_actual_validated_cross_cell_retention": True,
            "no_positive_real_common_feasible_point_claimed_before_actual_assessment": True,
            "all_candidates_frozen": {"name": "CANDIDATES_FROZEN.json",
                                       "bytes": files["CANDIDATES_FROZEN.json"]["bytes"],
                                       "sha256": files["CANDIDATES_FROZEN.json"]["sha256"]}}


def run():
    files = manifest_admission()
    original, original_result = source_admission(files)
    old_files, media = reference_admission()
    frozen, retained_native = frozen_proposal_admission(files, original)
    baseline, packets, old_trees, old_media, target_texts, old_assessment, inherited = baseline_inputs(
        original, old_files, media)
    bundle = read_pin(SPEC["references"]["original_bundle"])
    need(sha(bundle) == original["original_bundle"]["sha256"], "same original quality-threshold bundle")
    declared_floors = load_json(files, "ORIGINAL_TRAIN_FLOORS.json")
    floors, _old_catalog = RAT.original_floors(bundle, list(IDS), declared_floors)
    floors_pairs = [[RAT.pair(x) for x in row] for row in floors]
    original_partition = literal_partition(old_trees, "baseline")
    need(original_partition["roots"] == [[i] for i in range(8)], "original distinct-root anchor")
    old_assessment = RAT.assessment(old_trees, floors, old_assessment)
    baseline_work = dict(RAT.WORK)
    anchors, old_available = quality_rows(old_assessment)
    old_classification = CORE.classify_actual_endpoint(
        0, BASELINE_SHA, anchors, floors_pairs, anchors, old_available,
        not old_assessment["incomplete_paths"], not old_assessment["domain_failures"], True,
        original_partition["counts"], original_partition["counts"],
        original_partition["nested"], original_partition["nested"],
        "actual-endpoint-gates-with-cell-changes-reported-v1")
    baseline_status = quality_status(old_classification)
    need(load_json(files, "BASELINE_PHASEI_STATUS.json") == {
        "source_assessment": original["baseline_assessment"], "quality": baseline_status,
        "no_new_baseline_model_or_NDU_run": True, "no_strict_Slater_assumed": True},
        "exact infeasible original anchor, with no baseline redefinition")
    direction = read_pin(files["DIRECTION.f64le"])
    endpoints, classifications, parameters, summaries, equality = {}, [], [], [], []
    for index, label in enumerate(LABELS):
        check()
        parameter = parameter_receipt(index, files, frozen, baseline, direction)
        parameters.append(parameter)
        checkpoint_sha = files["checkpoints/" + label + ".f32le"]["sha256"]
        cohort, text_checks = [], []
        for context, packet in enumerate(packets):
            raw = read_pin(files["trees/" + label + "/train/%02d.zip" % context])
            tree = RAT.tree_snapshot(raw, packet, checkpoint_sha)
            text_checks.append(inherit_media(label, context, tree, media_members(raw),
                                             old_trees[context], old_media[context], target_texts[context]))
            cohort.append(tree)
        current_partition = literal_partition(cohort, label)
        structure = structure_record(cohort, old_trees, original_partition, current_partition, text_checks)
        saved_structure = load_json(files, "structures/" + label + ".json")
        OBSERVATIONS.setdefault("saved_partition_diagnostics", {})[label] = {
            key: saved_structure[key] for key in ("before_root_context_classes", "after_root_context_classes",
                                                  "before_global_child_members", "after_global_child_members")}
        need(structure == saved_structure,
             "all original structural/cell/whole-cohort partition/text fields independently reconstructed")
        saved = load_json(files, "assessments/" + label + "-train.json")
        checked = RAT.assessment(cohort, floors, saved)
        actual, available = quality_rows(checked)
        text_equal = all(row["exact_target_bytes_equal"] for context in text_checks for row in context)
        classification = CORE.classify_actual_endpoint(
            index, checkpoint_sha, anchors, floors_pairs, actual, available,
            not checked["incomplete_paths"], not checked["domain_failures"], text_equal,
            original_partition["counts"], current_partition["counts"],
            original_partition["nested"], current_partition["nested"],
            "actual-endpoint-gates-with-cell-changes-reported-v1")
        classifications.append(classification)
        quality = quality_status(classification)
        comparison = RAT.compare(old_assessment, checked)
        archives = [{"name": "trees/" + label + "/train/%02d.zip" % context,
                     "bytes": files["trees/" + label + "/train/%02d.zip" % context]["bytes"],
                     "sha256": files["trees/" + label + "/train/%02d.zip" % context]["sha256"]}
                    for context in range(8)]
        structure_name = "structures/" + label + ".json"
        endpoint = {"checkpoint": frozen["candidates"][label]["checkpoint"],
                    "layout": frozen["candidates"][label]["layout"],
                    "edit": frozen["candidates"][label]["edit"],
                    "quality": quality, "structure": structure, "comparison": comparison,
                    "archives": archives, "structure_file": {"name": structure_name,
                    "bytes": files[structure_name]["bytes"], "sha256": files[structure_name]["sha256"]}}
        need(endpoint == load_json(files, "endpoints/" + label + ".json"),
             "complete original endpoint, no dropped negative coordinate/profile")
        endpoints[label] = endpoint
        summaries.append(RAT.summarize(label, "train", checked))
        equality.append({"label": label, "all_608_media_payload_bytes_equal_baseline": True,
                         "all_saved_feedback_and_independent_quality_fields_equal": True,
                         "all_96_exact_expected_qualities_equal_baseline": all(
                             a["expected"] == b["expected"] for a, b in zip(anchors, actual)),
                         "leaf_law_equality": {law: all(tree["laws"][law] == old["laws"][law]
                                               for tree, old in zip(cohort, old_trees)) for law in RAT.LAWS},
                         "policy_F32_node_bytes_equal": sum(a["policy_f32_hex"] == b["policy_f32_hex"]
                             for tree, old in zip(cohort, old_trees)
                             for a, b in zip(tree["original_record"]["policy_nodes"], old["original_record"]["policy_nodes"])),
                         "policy_nodes_compared": 72,
                         "exact_max_deficit_equal_baseline": quality["max_deficit"] == baseline_status["max_deficit"],
                         "exact_sum_deficit_equal_baseline": quality["sum_deficit"] == baseline_status["sum_deficit"],
                         "CELL_EXIT": classification["algorithm_guards"]["CELL_EXIT"],
                         "PARTITION_CHANGED": classification["algorithm_guards"]["PARTITION_CHANGED"]})
        del cohort, saved, checked
    decision = decision_record(baseline_status, endpoints, classifications, parameters, files)
    need(decision == load_json(files, "TRAIN_DECISION_FROZEN.json"),
         "entire original train-only Phase-I selection independently reconstructed")
    need(decision["restoration_status"] == original_result["restoration_status"]
         == "NO_ACCEPTED_RESTORATION_DIRECTION"
         and decision["selected_restoration_label"] is original_result["selected_restoration_label"] is None
         and decision["thetaF_label"] is original_result["thetaF_label"] is None,
         "actual negative result; no false feasible seed or adoption")
    need(original_result["objective_arms_started"] == original_result["heldout_contexts_loaded"]
         == original_result["cold_reloads_performed"] == original_result["actual_sampling_calls"] == 0
         and original_result["encoder_forward_or_training"] is False
         and original_result["global_optimality_claimed"] is False
         and original_result["deployment_accepted"] is False,
         "original no-arm/no-heldout/no-adoption boundaries retained")
    original_counts = original_result["counters"]
    need(RAT.WORK["hot_trees"] == 32 and RAT.WORK["policy_nodes"] == 288
         and RAT.WORK["quality_rows"] == 384 and RAT.WORK["legacy_inputs_bound"] == 4,
         "complete eight-context baseline and three-endpoint data menu")
    need(RAT.WORK["local_certificates"] - baseline_work["local_certificates"] == original_counts["local_evaluations"]
         and RAT.WORK["implicit_certificates"] - baseline_work["implicit_certificates"] == original_counts["inverse_calls"]
         and original_counts["inverse_comparisons"] == 80 * original_counts["inverse_calls"]
         and RAT.WORK["endpoint_polynomial_evaluations"] == 2 * RAT.WORK["implicit_certificates"],
         "every actual certificate checked by saved endpoints, no repeated inverse search")
    manifest = parse(read_pin(files["ARTIFACT_MANIFEST.json"]))
    prefix_end = next(i for i, row in enumerate(manifest["files"]) if row["name"] == "INPUT_OUTPUT_POSTIMAGES.json")
    postimages = load_json(files, "INPUT_OUTPUT_POSTIMAGES.json")
    need(postimages["prior_scientific_output_files"] == manifest["files"][:prefix_end]
         and postimages["all_readback_equal"] is True and postimages["baseline_unchanged"] is True,
         "whole original postimage receipt retained")
    for name in sorted(files):
        read_pin(files[name])
    check()
    return {"schema": "phase-I-negative-result-independent-data-reception.v1", "normal": True,
            "original_manifest": SPEC["producer"]["manifest"], "original_files": 105,
            "original_total_bytes": 207845528, "inherited_baseline_media_evidence": inherited,
            "native_gradient_preservation": retained_native,
            "actual_checkpoint_updates": parameters, "baseline_quality": baseline_status,
            "endpoint_equalities": equality, "all_profiles": summaries,
            "actual_endpoint_classifications": classifications, "training_decision": decision,
            "literal_partitions": OBSERVATIONS["literal_partitions"],
            "data_receiver_work": dict(RAT.WORK), "original_producer_counters_unchanged": original_counts,
            "scope": {"model_or_producer_imports": 0, "Torch_imports": 0, "codec_calls": 0,
                      "new_forward_or_VJP_calls": 0, "optimizer_or_Hildreth_calls": 0,
                      "new_NDU_inverse_solves": 0, "new_inverse_search_iterations": 0,
                      "strict_entropic_exp_log_recomputations": 0,
                      "legacy_comparison_conditions_on_original_saved_entropic_certificate": True,
                      "saved_local_inverse_certificate_endpoints_checked": True,
                      "baseline_media_quality_inherited_only_after_exact_raw_bytes_and_target_match": True,
                      "complete_native_gradient_contraction_reconstructed": False,
                      "original_VJP_correctness_reproved": False,
                      "decoder_raw_head_tensor_or_neural_forward_recomputed": False,
                      "external_process_terminal_independently_observed_here": False,
                      "heldout_used_for_reception_or_selection": False, "deployment_accepted": False}}


def limit_signal(number, _frame):
    raise RuntimeError("fixed data reception resource signal " + str(number))


def carrier_admission():
    expected = SPEC["runtime"]
    need(sys.version_info[:3] == tuple(expected["python_version"])
         and str(Path(sys.executable)) == expected["python_executable"],
         "fixed ROOT-reviewed data interpreter identity")
    with Path("/proc/self/cgroup").open("r") as handle:
        membership = handle.read(8193)
    need(len(membership) <= 8192, "bounded actual cgroup observation")
    rows = [line[3:] for line in membership.splitlines() if line.startswith("0::")]
    need(len(rows) == 1 and rows[0].startswith("/"), "actual cgroup-v2 membership")
    directory = Path("/sys/fs/cgroup") / rows[0].lstrip("/")
    values = {}
    for name in ("memory.max", "memory.swap.max", "cpu.max"):
        with (directory / name).open("r") as handle:
            value = handle.read(1025)
        need(len(value) <= 1024, "bounded cgroup resource observation")
        values[name] = value.strip()
    quota, period = values["cpu.max"].split()
    need(values["memory.max"] == str(1 << 30) and values["memory.swap.max"] == "0"
         and quota != "max" and int(quota) == int(period), "actual one-GiB/no-swap/one-CPU carrier")
    need(os.sched_getaffinity(0) == {0} and os.getpriority(os.PRIO_PROCESS, 0) == 15,
         "actual original CPU0/nice15 carrier")
    RUNTIME.update(python_version=sys.version, python_executable=sys.executable,
                   cgroup_directory=str(directory), cgroup_values=values, affinity=[0], nice=15)


def write_exclusive(output, name, raw):
    if time.process_time() - START_CPU >= 65 or time.monotonic() - START_WALL >= 100:
        raise RuntimeError("fixed publication reserve exhausted")
    if name not in ("RESULT.json", "FAILURE.json", "MANIFEST.json") or len(raw) > 2 << 20:
        raise ValueError("fixed bounded receiver output")
    path = output / name
    with path.open("xb") as handle:
        if handle.write(raw) != len(raw):
            raise OSError("incomplete exclusive receiver write")
        handle.flush()
        os.fsync(handle.fileno())
    with path.open("rb") as handle:
        if handle.read(len(raw) + 1) != raw:
            raise OSError("complete own output readback differs")
    return {"name": name, "bytes": len(raw), "sha256": sha(raw)}


def main():
    global CORE, RAT, SPEC
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    signal.signal(signal.SIGALRM, limit_signal)
    signal.signal(signal.SIGXCPU, limit_signal)
    resource.setrlimit(resource.RLIMIT_CPU, (65, 66))
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 100 - (time.monotonic() - START_WALL)))
    raw = read(args.input, cap=65536)
    need(sha(raw) == args.input_sha256, "ROOT-fixed complete receiver input SHA256")
    SPEC = parse(raw)
    need(SPEC["schema"] == "phase-I-negative-result-data-input.v1"
         and SPEC["execution_authority"] == "ROOT-only-reviewed-data-reception"
         and SPEC["original_science_reexecution_authorized"] is False,
         "independent saved-data task with no scientific execution authority")
    need(sys.implementation.name == "cpython" and sys.version_info >= (3, 11)
         and sys.float_info.radix == 2 and sys.float_info.mant_dig == 53 and sys.float_info.rounds == 1,
         "CPython and binary64 round-to-nearest primitives")
    need(Path(SPEC["receiver_source"]["path"]) == Path(__file__).resolve(), "executing the pinned receiver")
    read_pin(SPEC["receiver_source"])
    output = Path(SPEC["output_root"])
    need(output.is_absolute() and output.resolve() == output, "canonical new receiver output")
    output.mkdir(parents=True, exist_ok=False)
    try:
        carrier_admission()
        sys.dont_write_bytecode = True
        CORE = import_data_module("phase_i_frozen_data_core", SPEC["data_core"], 52760, CORE_SHA)
        RAT = import_data_module("original_frozen_rational_receiver", SPEC["rational_receiver"], 48958, RATIONAL_SHA)
        need(not any(name == "torch" or name.startswith("torch.") for name in sys.modules), "no Torch imported")
        result = run()
        result.update(input_sha256=args.input_sha256, receiver_source=SPEC["receiver_source"],
                      data_dependencies={"core": SPEC["data_core"], "rational": SPEC["rational_receiver"]},
                      actual_runtime=dict(RUNTIME),
                      root_original_observation_pins=SPEC["producer"]["normal_observation_pins"],
                      independent_checks=CHECKS + CORE.CHECKS + RAT.CHECKS,
                      input_bytes_read=READ_BYTES, cpu_seconds=time.process_time() - START_CPU,
                      wall_seconds=time.monotonic() - START_WALL,
                      peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
        check()
        result_pin = write_exclusive(output, "RESULT.json", canonical(result))
        manifest_pin = write_exclusive(output, "MANIFEST.json", canonical({
            "schema": "bounded-data-reception-publication.v1", "normal": True,
            "input_sha256": args.input_sha256, "files": [result_pin], "publication_complete": True}))
        print(canonical({"normal": True, "result": result_pin, "manifest": manifest_pin,
                         "independent_checks": result["independent_checks"],
                         "scientific_status": result["training_decision"]["restoration_status"]}).decode("ascii"), end="", flush=True)
        return 0
    except BaseException as error:
        failure = {"schema": "phase-I-negative-result-data-failure.v1", "normal": False,
                   "input_sha256": args.input_sha256, "error_type": type(error).__name__, "error": str(error),
                   "traceback": traceback.format_exc(limit=12), "observations": OBSERVATIONS,
                   "wrapper_checks": CHECKS, "core_checks": CORE.CHECKS if CORE else 0,
                   "rational_checks": RAT.CHECKS if RAT else 0, "input_bytes_read": READ_BYTES,
                   "science_or_codec_reexecuted": False, "failure_does_not_reclassify_original_science": True}
        try:
            pin = write_exclusive(output, "FAILURE.json", canonical(failure))
            print(canonical({"normal": False, "failure": pin}).decode("ascii"), end="", flush=True)
        except BaseException as publication_error:
            print(canonical({"normal": False, "publication_complete": False,
                             "error": str(error), "publication_error": str(publication_error)}).decode("ascii"), end="", flush=True)
        return 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


if __name__ == "__main__":
    raise SystemExit(main())
