"""Read-only reuse of the received native F32 quality VJPs.

No autograd, model, codec, projection or previous solver is invoked here.
The receiver protects identities and endpoint facts; it did not re-prove the
original VJP or Gram matrix. New consumers still validate every native word.
"""
import hashlib
import math
from pathlib import Path

P, ROWS, ROW_BYTES = 827123, 48, 3308492
ORIGINAL_TASK = "/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-restoration-v1"
ORIGINAL_ROOT = ORIGINAL_TASK + "/actual_one"
BASELINE_SHA = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
ORIGINAL_INPUT_SHA = "a06f20b6ae643d959c988fa88f691dfffe64f53417ef6b162dd63eae2453f47f"
MANIFEST_SHA = "93c8455a78603fec49a6702ad34d1ab0432f733696164e0250a3094671c5551e"
NATIVE_SHA = "48e0b9d60a08a11526b07b1b1ba1776febccb2a27b3b29acda147a31378e91a7"
RECEIVER_SHA = "e0ed05a7e0c8945df0cf9e0b40b2515f4c49d3aef9f666df5c9a723d40ea56ed"
ROOT_SHA = "57df26d1438dd29c626c39b2b4f6a046eee2a4e17bc571a021e79351eee59313"
TRAIN_IDS = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin_identity(pin, size, digest):
    need(type(pin) is dict and pin["bytes"] == size and pin["sha256"] == digest,
         "exact previously received file identity")


def admit_reuse(binding, read_pin, parse, shapes, checkpoint_raw, check, progress):
    need(binding["schema"] == "phase-I-l2-native-reuse-binding.v1"
         and binding["original_task_root"] == ORIGINAL_TASK
         and binding["original_gradient_root"] == ORIGINAL_ROOT
         and binding["new_VJP_calls"] == 0 and binding["new_proxy_graphs"] == 0,
         "independent new task with read-only original gradient reuse")
    need(hashlib.sha256(checkpoint_raw).hexdigest() == BASELINE_SHA
         and len(checkpoint_raw) == ROW_BYTES, "same complete original theta0")
    specifications = (
        ("root_normal", 4261, ROOT_SHA),
        ("negative_result", 338492, RECEIVER_SHA),
        ("original_manifest", 13353, MANIFEST_SHA),
        ("original_input", 15751, ORIGINAL_INPUT_SHA),
        ("native_metadata", 201543, NATIVE_SHA),
    )
    saved = {}
    for role, size, digest in specifications:
        check()
        pin_identity(binding[role], size, digest)
        saved[role] = parse(read_pin(binding[role]))
    need(binding["original_manifest"]["path"] == ORIGINAL_ROOT + "/ARTIFACT_MANIFEST.json"
         and binding["original_input"]["path"] == ORIGINAL_TASK + "/INPUT.json"
         and binding["native_metadata"]["path"] == ORIGINAL_ROOT + "/NATIVE_GRADIENTS.json",
         "consume the original complete task files in place")
    root, negative = saved["root_normal"], saved["negative_result"]
    need(root["schema"] == "root-phase1-negative-data-reception-v1" and root["normal"] is True
         and root["exit_code"] == 0 and root["original_receiver_job"] == "1a295956bfb-d253-1076"
         and root["complete_result_sha256"] == RECEIVER_SHA and root["complete_result_bytes"] == 338492
         and root["independent_checks"] == 25288154
         and root["complete_manifest_sha256"] == "da32c10f8d44a3569cbea6be3a4b232c40b173161f471ebf36b52db35455d6d8",
         "ROOT received the unique normal independent negative-result receiver")
    need(negative["schema"] == "phase-I-negative-result-independent-data-reception.v1"
         and negative["normal"] is True and negative["original_files"] == root["original_files"] == 105
         and negative["original_total_bytes"] == root["original_total_bytes"] == 207845528,
         "complete original negative package remains intact")
    for key in ("path", "bytes", "sha256"):
        need(negative["original_manifest"][key] == binding["original_manifest"][key],
             "independent receiver binds this original manifest")
    expected_preservation = {
        "native_files": 48, "native_words_preserved": 39701904,
        "unique_native_bytes_hashed": 158807616, "full_native_hash_passes": 2,
        "native_words_algebraically_reconstructed": 0, "full_Gram_entries_recomputed": 0,
        "Hildreth_updates_replayed": 0, "optimality_or_VJP_correctness_proved": False,
    }
    for key, value in expected_preservation.items():
        need(negative["native_gradient_preservation"][key] == root["native_gradient_preservation"][key] == value,
             "honest scope of previous native-gradient reception")
    need(root["training_status"] == "NO_ACCEPTED_RESTORATION_DIRECTION" and root["thetaF"] is None,
         "do not replace the original negative scientific outcome")
    manifest, original, native = (saved[name] for name in
                                   ("original_manifest", "original_input", "native_metadata"))
    need(manifest["schema"] == "complete-normal-or-failure-prefix.v1"
         and manifest["publication_complete"] is True and manifest["fixed_menu_completed"] is True
         and manifest["scientific_status"] == "COMPLETE_FIXED_THREE_ENDPOINT_PHASEI_RESTORATION"
         and len(manifest["files"]) == 104 and manifest["payload_bytes"] == 207832175,
         "original successful process publication, independent of restoration success")
    items = {row["name"]: row for row in manifest["files"]}
    need(len(items) == 104 and items["NATIVE_GRADIENTS.json"] == {
        "name": "NATIVE_GRADIENTS.json", "bytes": 201543, "sha256": NATIVE_SHA},
         "original native metadata is an exact original payload")
    need(original["schema"] == "neural-media-full-theta-phase1-restoration.v1"
         and original["task_root"] == ORIGINAL_TASK and original["checkpoint"]["sha256"] == BASELINE_SHA
         and tuple(original["train_ids"]) == TRAIN_IDS and original["eval_ids"] == []
         and original["sources"]["restoration_proxy.py"]["sha256"]
             == "717566bf458899c805c870b4544dcbc794eae70713e7d3bf3fbb15aa97ee5eaf"
         and original["sources"]["run_restoration.py"]["sha256"]
             == "7fc73e8c4e7ad0954b6af9acf21e01abdc542e3ff6957c68cb2009db73400b9c",
         "original shared proxy and all-context baseline provenance")
    need(len(shapes) == 16 and sum(math.prod(shape) for _name, shape in shapes) == P,
         "same complete sixteen-block parameter space")
    records = native["records"]
    need(len(records) == ROWS and len(native["contexts"]) == 8
         and native["totals"] == {
             "initial": 8, "advance": 64, "policy": 72, "head": 608, "nontext_proxy": 456,
             "VJP_entered": 48, "VJP_returned": 48}
         and native["full_theta_shared"] is True and native["foundation_encoder_calls"] == 0,
         "historical complete 48 native VJPs, not newly recomputed values")
    for c, context in enumerate(native["contexts"]):
        need(context["context"] == c and context["video_id"] == TRAIN_IDS[c]
             and context["attached_F32_to_F64_probability_normalization"] is True
             and context["frozen_actual_feedback"] is True
             and context["serialized_objective_exact_gradient"] is False,
             "original proxy semantics and context identity")
    by_name, validation = {}, {
        "complete_gradient_validation_calls": 0, "complete_gradient_validation_bytes": 0,
        "block_sha256_checks": 0, "unused_zero_byte_checks": 0,
        "row_validation_calls": [0] * ROWS, "new_VJP_calls": 0,
        "new_graphs": 0, "new_model_or_codec_calls": 0,
    }
    for k, record in enumerate(records):
        name = "gradients/" + str(k).zfill(2) + ".f32le"
        need(record["ordinal"] == k and record["context"] == k // 6
             and record["video_id"] == TRAIN_IDS[k // 6] and record["modality"] == 1 + (k % 6) // 2
             and record["family"] == ("continuous_q" if k % 2 == 0 else "legacy_cell")
             and record["dtype"] == "f32le" and record["parameter_words"] == P
             and record["native_before_any_F64_conversion"] is True
             and record["create_graph"] is False and record["allow_unused"] is True
             and len(record["blocks"]) == 16,
             "all original row coordinates, native type and derivative semantics")
        need(record["file"] == items[name] and record["file"]["bytes"] == ROW_BYTES,
             "each full native row binds the original manifest")
        offset = 0
        for block, (block_name, shape) in zip(record["blocks"], shapes):
            size = 4 * math.prod(shape)
            need(block["name"] == block_name and block["shape"] == list(shape)
                 and block["offset"] == offset and block["bytes"] == size
                 and block["source"] in ("returned_tensor", "structurally_unused_zero")
                 and type(block["sha256"]) is str and len(block["sha256"]) == 64,
                 "complete original contiguous block layout")
            offset += size
        need(offset == ROW_BYTES, "no padding, dropped block or extra parameter word")
        by_name[name] = record
    need(set(by_name) == {name for name in items if name.startswith("gradients/")},
         "all and only the original 48 complete native rows")
    report = {
        "schema": "received-native-quality-gradient-reuse.v1",
        "binding": binding, "records": records, "validation": validation,
        "historical_native_totals": native["totals"], "new_VJP_calls": 0,
        "original_proxy_metadata": binding["native_metadata"],
        "negative_result_and_scope_retained": True,
        "prior_full_Gram_recomputation": False, "VJP_correctness_reproved": False,
        "new_complete_contractions_required": 2304,
        "new_data_finite_and_layout_validation_required": True,
        "original_VJP_is_a_frozen_feedback_proxy": True,
        "serialized_objective_exact_gradient": False,
    }
    progress["native_reuse"] = report

    def read_gradient(pin):
        check()
        need(type(pin) is dict and pin["name"] in by_name, "only bound native rows may be read")
        record = by_name[pin["name"]]
        need(pin == record["file"], "unchanged complete native row identity")
        path = str(Path(ORIGINAL_ROOT) / pin["name"])
        raw = read_pin({"path": path, "bytes": pin["bytes"], "sha256": pin["sha256"]})
        need(len(raw) == ROW_BYTES, "every native F32 word read")
        for block in record["blocks"]:
            start, size = block["offset"], block["bytes"]
            piece = raw[start:start + size]
            need(len(piece) == size and hashlib.sha256(piece).hexdigest() == block["sha256"],
                 "complete native block SHA256")
            validation["block_sha256_checks"] += 1
            if block["source"] == "structurally_unused_zero":
                need(piece == bytes(size), "declared unused block retains every original zero byte")
                validation["unused_zero_byte_checks"] += 1
        validation["complete_gradient_validation_calls"] += 1
        validation["complete_gradient_validation_bytes"] += len(raw)
        validation["row_validation_calls"][record["ordinal"]] += 1
        return raw

    return records, ORIGINAL_ROOT, read_gradient, report
