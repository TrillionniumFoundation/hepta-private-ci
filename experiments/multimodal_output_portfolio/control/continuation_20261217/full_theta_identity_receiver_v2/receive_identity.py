"""Independent saved-data reception, stage 1. No producer/model imports or execution."""
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import zipfile
from fractions import Fraction

BASE = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac")
ACTUAL = BASE / "full_theta_recursive_actual_v1/actual_one"
ARMS = (("mean", "mean"), ("ndu", "implicit_cubic_q8over9"))
SPLITS = ("train", "eval")
LABELS = ("baseline", "mean", "ndu", "cold_mean", "cold_ndu")
SHAPES = (
    ("adapter_w", (4, 4, 768)), ("adapter_b", (4, 4)),
    ("flow1_w", (32, 44)), ("flow1_b", (32,)),
    ("flow2_w", (16, 32)), ("flow2_b", (16,)),
    ("policy_w", (5, 22)), ("policy_b", (5,)),
    ("head0_w", (16448, 16)), ("head0_b", (16448,)),
    ("head1_w", (3072, 16)), ("head1_b", (3072,)),
    ("head2_w", (16000, 16)), ("head2_b", (16000,)),
    ("head3_w", (12288, 16)), ("head3_b", (12288,)),
)
PARAMETERS = 827123
MODES, SUFFIXES = ("text", "image", "audio", "video"), ("txt", "png", "wav", "avi")
HEAD_WORDS = (16448, 3072, 16000, 12288)
FILE_CAP = 8 << 20
READ_CAP = 768 << 20
CHECK_CAP = 24000000
CHECKS = 0
BYTES_READ = 0
START_CPU = time.process_time()
START_WALL = time.monotonic()


def budget():
    if time.process_time() - START_CPU > 90 or time.monotonic() - START_WALL > 150:
        raise RuntimeError("fixed independent reception budget exceeded")
    if CHECKS > CHECK_CAP or BYTES_READ > READ_CAP:
        raise RuntimeError("fixed data reception menu exceeded")


def need(ok, message):
    global CHECKS
    CHECKS += 1
    if CHECKS % 4096 == 0:
        budget()
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "JSON duplicate key")
        result[key] = value
    return result


def no_constant(value):
    raise ValueError("nonfinite JSON literal: " + value)


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=no_constant)


def read(path, pin=None, cap=FILE_CAP):
    global BYTES_READ
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink(), "ordinary immutable input file")
    need(0 <= before.st_size <= cap, "bounded input size")
    with path.open("rb") as handle:
        raw = handle.read(cap + 1)
    after = path.lstat()
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(identity(before) == identity(after) and len(raw) == before.st_size, "stable complete input read")
    BYTES_READ += len(raw)
    if pin is not None:
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "input bytes and SHA: " + str(path))
    budget()
    return raw


def rel(name):
    need(type(name) is str and name and not name.startswith("/")
         and all(x not in ("", ".", "..") for x in name.split("/")), "fixed relative artifact name")
    return name


def pair(value):
    value = Fraction(value)
    return [str(value.numerator), str(value.denominator)]


def f32_units(word):
    exponent, mantissa = (word >> 23) & 255, word & ((1 << 23) - 1)
    need(exponent != 255, "finite F32 word")
    units = mantissa if exponent == 0 else ((1 << 23) + mantissa) << (exponent - 1)
    return -units if word >> 31 else units


def rne_shift(value, shift):
    if shift <= 0:
        return value << -shift
    q, remainder = divmod(value, 1 << shift)
    half = 1 << (shift - 1)
    return q + int(remainder > half or (remainder == half and q & 1))


def rne_f32_dyadic(integer, denominator_power, zero_sign=0):
    """Software IEEE ties-even, including signed zero; finite result required."""
    sign = (1 << 31) if integer < 0 else zero_sign if integer == 0 else 0
    value = abs(integer)
    if value == 0:
        return sign
    shift = max(denominator_power - 149, value.bit_length() - 24)
    significand = rne_shift(value, shift)
    if significand == 0:
        return sign
    if significand == 1 << 24:
        significand >>= 1
        shift += 1
    if significand < 1 << 23:
        need(shift == denominator_power - 149, "subnormal F32 quantum")
        return sign | significand
    exponent = shift - denominator_power + 150
    need(1 <= exponent < 255, "finite normal F32 exponent")
    return sign | (exponent << 23) | (significand - (1 << 23))


def f64_to_f32(value):
    need(math.isfinite(value), "finite saved feedback")
    numerator, denominator = value.as_integer_ratio()
    power = denominator.bit_length() - 1
    need(denominator == 1 << power, "binary64 dyadic denominator")
    zero_sign = (struct.unpack("<Q", struct.pack("<d", value))[0] >> 63) << 31
    return rne_f32_dyadic(numerator, power, zero_sign)


def projected_word(base_word, gradient_units, gradient_word):
    """Exact scale=1/8 product, binary64 add RNE, box4, then binary32 RNE."""
    integer = (f32_units(base_word) << 6) + gradient_units  # units 2^-155
    zero_sign = (1 << 31) if base_word == 1 << 31 and gradient_word == 1 << 63 else 0
    if integer:
        shift = max(0, abs(integer).bit_length() - 53)
        rounded = rne_shift(abs(integer), shift) << shift
        integer = -rounded if integer < 0 else rounded
    limit = 4 << 155
    integer = min(limit, max(-limit, integer))
    return rne_f32_dyadic(integer, 155, zero_sign)


def finite_hex(value, count, width):
    raw = bytes.fromhex(value)
    need(len(raw) == count * width and raw.hex() == value, "canonical saved finite-word hex")
    for (word,) in struct.iter_unpack("<I" if width == 4 else "<Q", raw):
        exponent = (word >> (23 if width == 4 else 52)) & (255 if width == 4 else 2047)
        need(exponent != (255 if width == 4 else 2047), "finite saved words")
    return raw


def layouts(width):
    rows, offset = [], 0
    for name, shape in SHAPES:
        row = {"name": name, "shape": list(shape), "offset": offset, "bytes": width * math.prod(shape)}
        if width == 8:
            row["dtype"] = "f64le"
        rows.append(row)
        offset += row["bytes"]
    need(offset == width * PARAMETERS, "complete sixteen-block layout")
    return rows


def expected_names():
    names = ["ADMISSION.json", "checkpoints/baseline.f32le", "checkpoints/baseline.layout.json",
             "ORIGINAL_TRAIN_FLOORS.json", "BANK_TRAIN.json"]
    names += [f"trees/baseline/train/{c:02d}.zip" for c in range(8)]
    names += ["HISTORICAL_BASELINE.json", "assessments/baseline-train.json"]
    for label, _arm in ARMS:
        names += [f"checkpoints/{label}.f32le", f"checkpoints/{label}.layout.json",
                  f"gradients/{label}.f64le", f"gradients/{label}.layout.json"]
    names += ["PROPOSAL_TRACE.json", "PAIR_FROZEN.json"]
    for label, _arm in ARMS:
        names += [f"trees/{label}/train/{c:02d}.zip" for c in range(8)]
        names += [f"assessments/{label}-train.json"]
    names += ["TRAIN_DECISION_FROZEN.json", "BANK_EVAL.json"]
    for label in ("baseline", "mean", "ndu"):
        names += [f"trees/{label}/eval/{c:02d}.zip" for c in range(8)]
        names += [f"assessments/{label}-eval.json"]
    for label in ("cold_mean", "cold_ndu"):
        for split in SPLITS:
            names += [f"trees/{label}/{split}/{c:02d}.zip" for c in range(8)]
    names += ["INPUT_POSTIMAGES.json", "COLD_RELOAD.json", "HELDOUT_REPORT.json",
              "PROGRESS_FINAL.json", "RUNTIME.json", "RESULT.json"]
    need(len(names) == len(set(names)) == 110, "normal original artifact menu")
    return names


def manifest(contract):
    raw = read(ACTUAL / "ARTIFACT_MANIFEST.json", contract["actual_manifest"])
    obj = parse(raw)
    need(obj["schema"] == "complete-normal-or-failure-prefix.v1", "original manifest schema")
    need(obj["publication_complete"] is True and obj["fixed_menu_completed"] is True
         and obj["all_files_created_exclusively"] is True, "complete original publication flags")
    need(obj["scientific_status"] == "COMPLETE_FIXED_FULL_THETA_RECURSIVE_NDU_PAIR", "normal original status")
    entries = obj["files"]
    need([row["name"] for row in entries] == expected_names(), "exact original creation order and names")
    files = {rel(row["name"]): row for row in entries}
    actual_names = []
    for directory, directories, names in os.walk(ACTUAL, followlinks=False):
        need(all(not (Path(directory) / name).is_symlink() for name in directories), "ordinary artifact directories")
        actual_names.extend((Path(directory) / name).relative_to(ACTUAL).as_posix() for name in names)
    need(set(actual_names) == set(files) | {"ARTIFACT_MANIFEST.json"} and len(actual_names) == 111,
         "complete directory file set, no substituted subset")
    total = 0
    for name, pin in files.items():
        read(ACTUAL / name, pin)
        total += pin["bytes"]
    need(total == obj["payload_bytes"] and total + len(raw) == contract["actual_total_bytes"],
         "full original payload byte total")
    return files


def public_sha(key):
    digest = hashlib.sha256()
    for component in key:
        data = bytes([component]) if type(component) is int else component
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    return digest.hexdigest()


def original_inputs(contract, files, get):
    producer = parse(read(contract["producer_input"]["path"], contract["producer_input"]))
    bank = parse(read(contract["bank_manifest"]["path"], contract["bank_manifest"]))
    receipt = parse(read(contract["bank_receipt"]["path"], contract["bank_receipt"]))
    read(contract["original_bundle"]["path"], contract["original_bundle"])
    expected = {producer["task_root"] + "/INPUT.json":
                {"bytes": contract["producer_input"]["bytes"], "sha256": contract["producer_input"]["sha256"]}}
    for row in list(producer["sources"].values()) + [producer[key] for key in
            ("bank_manifest", "bank_root_normal", "checkpoint", "original_bundle")]:
        expected[row["path"]] = {"bytes": row["bytes"], "sha256": row["sha256"]}
    admission, post = get("ADMISSION.json"), get("INPUT_POSTIMAGES.json")
    need(admission["input_pins"] == expected == post["fixed_files"], "original fixed-file pre/post pins")
    need(admission["input_sha256"] == contract["producer_input"]["sha256"]
         and admission["input_bytes"] == contract["producer_input"]["bytes"], "original input identity")
    need(admission["menu"] == producer["menu"] and admission["budget"] == producer["budget"],
         "original science menu and resource budget retained")
    need(admission["cloud_priority_status"] == producer["cloud_priority_status"]
         and admission["no_previous_unknown_job_replayed"] is True, "original execution identity record")
    need(post["all_readback_equal"] is True and post["full_parameter_models_unchanged_after_freeze"] is True,
         "original postimage declarations retained")
    need(receipt["normal"] is True and receipt["metadata_only"] is True
         and receipt["file_count"] == 145 and receipt["total_bytes"] == 1789527, "original bank byte receipt")
    bank_rows = {row["path"]: {"name": row["path"], "bytes": row["bytes"], "sha256": row["sha256"]}
                 for row in receipt["files"] if row["path"] != "BANK_MANIFEST.json"}
    need(len(bank_rows) == 144 and post["bank_file_count"] == 144 and post["bank_files"] == bank_rows,
         "all original 144 bank payload pins plus manifest")
    packets = bank["packets"]
    need(len(packets) == 16 and len({p["participant_id"] for p in packets}) == 16, "participant-disjoint fixed bank")
    indexed = {}
    for split in SPLITS:
        chosen = [p for p in packets if p["split"] == split]
        need([p["video_id"] for p in chosen] == producer[split + "_ids"], "fixed split order")
        record = get("BANK_" + split.upper() + ".json")
        need(record["ids"] == producer[split + "_ids"] and record["actual_encoder_forwards"] == 0,
             "same fixed split without encoder rerun")
        need(record["frozen_before_load"] is True and record["summary"]["selected_split"] == split,
             "saved load-stage declarations")
        expected_split = {}
        for p in chosen:
            for row in [p["embedding"]] + p["inputs"] + p["targets"]:
                expected_split[row["name"]] = row
                need(bank_rows[row["name"]] == row, "packet pin belongs to original bank")
        need(record["identities"] == expected_split, "complete selected split byte identities")
        need(record["summary"]["manifest_sha256"] == contract["bank_manifest"]["sha256"]
             and record["summary"]["packet_count"] == 8
             and record["summary"]["encoder_forward_reexecuted"] is False,
             "fixed bank metadata scope")
        indexed[split] = chosen
    return producer, indexed


def checkpoint_and_update(get, raw, pair_record, trace):
    layout32, layout64 = layouts(4), layouts(8)
    checkpoints = {}
    for label in ("baseline", "mean", "ndu"):
        data = raw(f"checkpoints/{label}.f32le")
        need(len(data) == 4 * PARAMETERS, "all 827123 checkpoint words")
        layout = get(f"checkpoints/{label}.layout.json")
        expected = {"layout": layout32, "parameters": PARAMETERS, "sha256": sha(data),
                    "initial_fusion": "typed-text-image-audio-video-4x768-to-4x4-v2",
                    "static_output_feedback": False}
        need(layout == expected, "full checkpoint canonical layout")
        for (word,) in struct.iter_unpack("<I", data):
            need((word & 0x7fffffff) <= 0x40800000, "finite box4 checkpoint word")
        checkpoints[label] = data
    need(sha(checkpoints["baseline"]) == pair_record["baseline_sha256"] == trace["baseline_sha256"]
         == "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8", "complete fixed baseline")
    need(trace["baseline_layout"] == get("checkpoints/baseline.layout.json"), "trace complete baseline layout")
    results = {}
    for label, arm in ARMS:
        gradient = raw(f"gradients/{label}.f64le")
        need(len(gradient) == 8 * PARAMETERS and get(f"gradients/{label}.layout.json") == layout64,
             "complete ordered F64 gradient")
        wrapper = pair_record["candidates"][arm]
        need(set(wrapper) == {"checkpoint", "layout", "gradient", "gradient_layout", "proposal"}, "actual saved-pair wrapper")
        record = wrapper["proposal"]
        need(record["objective"] == arm and record["baseline_sha256"] == pair_record["baseline_sha256"]
             and record["gradient_accumulation"] == "F32 VJP -> F64 ordered sum / 8"
             and record["checkpoint_bytes"] == 4 * PARAMETERS
             and record["checkpoint_sha256"] == sha(checkpoints[label]), "proposal full checkpoint binding")
        need(record["gradient_f64le_bytes"] == len(gradient) and record["gradient_f64le_sha256"] == sha(gradient)
             and record["gradient_layout"] == layout64, "proposal gradient bytes and layout")
        need(record["parameters"] == PARAMETERS and record["trainable_blocks"] == [n for n, _ in SHAPES]
             and record["fixed_steps"] == 1 and record["post_step_repairs"] == 0
             and record["selected_or_adopted"] is False and record["shared_forward_with_other_arm"] is True,
             "fair fixed full-theta one-step proposal")
        need(record["nominal_step"] == "1/8" and record["nominal_norm_cap"] == "1"
             and record["parameter_projection"] == ["-4", "4"] and record["gradient_ascent"] is True,
             "original projected ascent rule")
        norm = record["gradient_l2"]
        need(type(norm) is float and math.isfinite(norm) and 0 <= norm < 1 and record["scale"] == 0.125,
             "this actual run's unclipped scale, no replacement gradient")
        square_sum, edit_total, changed_total, blocks = 0, 0, 0, []
        for row32, row64 in zip(layout32, layout64):
            start, length = row32["offset"], row32["bytes"]
            old = struct.iter_unpack("<I", checkpoints["baseline"][start:start + length])
            new = struct.iter_unpack("<I", checkpoints[label][start:start + length])
            offset64, bytes64 = row64["offset"], row64["bytes"]
            directions = struct.iter_unpack("<Q", gradient[offset64:offset64 + bytes64])
            changed, edit = 0, 0
            for (before,), (after,), (word64,) in zip(old, new, directions):
                need(((word64 >> 52) & 2047) != 2047, "finite saved F64 gradient")
                value = struct.unpack("<d", struct.pack("<Q", word64))[0]
                numerator, denominator = value.as_integer_ratio()
                need((numerator << 152) % denominator == 0, "necessary F32-mean lattice 2^-152")
                units = (numerator << 152) // denominator
                square_sum += units * units
                need(projected_word(before, units, word64) == after, "exact eager F64 add/box/F32-RNE update")
                changed += int(before != after)
                delta = f32_units(after) - f32_units(before)
                edit += delta * delta
            blocks.append({"name": row32["name"], "parameter_words": length // 4,
                           "changed_words": changed, "squared_edit_units_2pow_minus298": str(edit)})
            changed_total += changed
            edit_total += edit
        exact_square = Fraction(square_sum, 1 << 304)
        reported_square = Fraction.from_float(norm) ** 2
        # Deliberately a conservative consistency test, not bit-exact Torch reduction replay.
        k = 4 * PARAMETERS + 1024
        gamma = Fraction(k, (1 << 53) - k)
        need(exact_square < 1, "independent exact norm below the original clipping threshold")
        need(abs(reported_square - exact_square) <= gamma * exact_square,
             "reported norm consistent with documented conservative binary64 error model")
        expected_edit = {"blocks": blocks, "changed_parameter_words": changed_total,
                         "squared_edit_units_2pow_minus298": str(edit_total),
                         "squared_edit_denominator": str(1 << 298), "nominal_step_radius_is_pre_F32": True}
        need(record["exact_f32_edit"] == expected_edit, "every exact F32 edit statistic")
        results[arm] = {"exact_gradient_squared_norm": pair(exact_square),
                        "reported_gradient_squared_norm": pair(reported_square),
                        "norm_consistency_relative_bound": pair(gamma), "scale": "1/8",
                        "exact_update_words_checked": PARAMETERS, "edit": expected_edit,
                        "VJP_recomputed": False, "Torch_reduction_bit_reproduced": False}
    return checkpoints, results


def verify_tree(data, name, packet, checkpoint_sha, shared):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        need(len(infos) == 78 and len({i.filename for i in infos}) == 78, "complete 78-member actual tree")
        for info in infos:
            need(info.compress_type == zipfile.ZIP_STORED and info.compress_size == info.file_size <= FILE_CAP
                 and info.date_time == (1980, 1, 1, 0, 0, 0) and info.create_system == 3
                 and info.external_attr == 0o100600 << 16 and not info.extra and not info.comment,
                 "fixed complete stored ZIP member metadata")
        tree = parse(archive.read("TREE.json"))
        observations = parse(archive.read("CALLS.json"))
        payloads, nodes, leaves, branches = [tree[key] for key in ("payloads", "policy_nodes", "leaves", "first_branches")]
        need((len(payloads), len(nodes), len(leaves), len(branches)) == (76, 9, 73, 8), "original physical catalog")
        names = ["TREE.json", "CALLS.json"] + [f"media/{i:03d}.{SUFFIXES[MODES.index(p['mode'])]}"
                                                    for i, p in enumerate(payloads)]
        need(archive.namelist() == names, "original ZIP member order")
        media = [archive.read(member) for member in names[2:]]
    need(tree["schema"] == "neural-media-actual-tree-text-initial-memory-v1"
         and tree["decoder_route"] == "text-initial-memory-v1" and tree["checkpoint_sha256"] == checkpoint_sha,
         "fresh actual text-memory tree binding")
    need(tree["video_id"] == packet["video_id"]
         and tree["inputs_sha256"] == [p["sha256"] for p in packet["inputs"]]
         and tree["targets_sha256"] == [p["sha256"] for p in packet["targets"]], "actual tree input/target commitments")
    requested = [bool(value) for value in packet["mask"]]
    need(requested == [True] * 4 == tree["requested_modalities"], "original complete four-mode request")
    need(tree["payloads_fully_saved"] is True and tree["all_raw_head_tensors_saved"] is False
         and tree["all_raw_head_tensor_commitments_saved"] is True
         and tree["all_canonical_paths_constructed"] is True and tree["rng_calls"] == 0,
         "archived media versus head-commitment scope")
    need(tree["actual_head_outputs"] == tree["actual_byte_decodes"] == 76
         and tree["policy_calls"] == 9 and tree["leaf_scores"] == 73, "saved per-tree operation counts")
    calls = observations["calls"]
    need(len(calls) == 398 and observations["transparent_observations"] is True
         and observations["model_input_targets"] is False, "complete ordered observation record")
    expected_counts = {}
    for key, count in (("model_initial", 1), ("model_advance", 8), ("model_policy", 9),
                       ("model_head", 76), ("codec_emit", 76), ("codec_decode", 76),
                       ("codec_feedback", 76), ("codec_quality", 76)):
        for suffix in ("_entered", "_returned"):
            expected_counts[key + suffix] = count
    need(observations["counts"] == expected_counts, "per-tree original counters")
    initial = calls[0]
    h0 = finite_hex(initial["state_f32_hex"], 16, 4)
    mask = finite_hex(initial["mask_f32_hex"], 4, 4)
    need(initial == {"kind": "initial", "embedding_f32_sha256": packet["embedding"]["sha256"],
                     "mask_f32_hex": struct.pack("<4f", *packet["mask"]).hex(), "state_f32_hex": h0.hex()},
         "saved initial arguments and result")
    memory = tree["encoder_memory"]
    need(memory == {"f32_hex": h0.hex(), "sha256": sha(h0),
                    "source": "same tree model.initial output before actions",
                    "policy_reads_memory_as_extra_feature": False}, "persistent encoder memory identity")
    root = (h0, mask)
    need(tree["initial_public_sha256"] == public_sha(root), "literal public root components")
    cursor, emission_index = 1, 0

    def consume(kind):
        nonlocal cursor
        need(cursor < len(calls) and calls[cursor]["kind"] == kind, "complete original call ordering: " + kind)
        row = calls[cursor]
        cursor += 1
        return row

    def emission(mode, innovation, current):
        nonlocal emission_index
        i = emission_index
        emission_index += 1
        p, blob = payloads[i], media[i]
        argument = h0 if mode == 0 else current
        head, emitted = consume("head"), consume("codec_emit")
        decoded, feedback = consume("codec_decode"), consume("codec_feedback")
        need(p["mode"] == MODES[mode] and len(blob) == p["bytes"] and sha(blob) == p["sha256"],
             "complete actual media byte pin")
        need(tree["payload_storage"][i] == {"name": names[2 + i], "bytes": len(blob), "sha256": sha(blob)},
             "archive payload storage pin")
        need(head == {"kind": "head", "argument_f32_hex": argument.hex(), "mode": mode,
                      "innovation": innovation, "bytes": 4 * HEAD_WORDS[mode], "sha256": p["head_f32_sha256"]},
             "head argument and saved raw-head commitment, not a recomputation")
        need(emitted == {"kind": "codec_emit", "mode": mode, "bytes": len(blob), "sha256": sha(blob)},
             "observed emitted bytes")
        need(decoded == {"kind": "codec_decode", "mode": mode, "input_bytes": len(blob),
                         "input_sha256": sha(blob), "valid": p["decoded_valid"], "status": p["decode_status"]},
             "observed decode input and saved status")
        fb = finite_hex(p["feedback_f64_hex"], 16, 8)
        need(feedback == {"kind": "codec_feedback", "mode": mode, "f64_hex": fb.hex()},
             "complete recorded feedback words")
        need(p["emission_public_state_f32_hex"] == current.hex()
             and p["model_head_argument_state_f32_hex"] == argument.hex()
             and p["text_uses_encoder_memory"] is (mode == 0), "original decoder argument route")
        need(type(p["structural_complete"]) is bool and type(p["decoded_valid"]) is bool,
             "literal saved completion state")
        return i

    def policy(index, state, remaining, key, current):
        row = nodes[index]
        finite_hex(row["policy_f32_hex"], 5, 4)
        complete = [payloads[i]["structural_complete"] for i in current]
        legal = list(range(4)) + ([4] if all(complete) else [])
        need(row["state_f32_hex"] == state.hex() and row["remaining_refines"] == remaining
             and row["legal_actions"] == legal and row["completed_modalities"] == complete
             and row["encoder_memory_f32_sha256"] == sha(h0)
             and row["public_history_sha256"] == public_sha(key), "public policy inputs and completion menu")
        need(consume("policy") == {"kind": "policy", "state_f32_hex": state.hex(), "remaining": remaining,
                                   "probabilities_f32_hex": row["policy_f32_hex"]}, "actual policy words")
        counts = row["integer_counts"]
        need(len(counts) == 5 and all(type(v) is int and v >= 0 for v in counts)
             and sum(counts) == 16 and all((counts[j] >= 1) == (j in legal) for j in range(5)),
             "legal count support; rational allocation checked separately")
        previous = shared.setdefault(key, row)
        need(previous == row, "literal same public history has the same complete saved actor")
        return counts, legal

    initial_ids = [emission(mode, 0, h0) for mode in range(4)]
    root_counts, root_legal = policy(0, h0, 2, root, initial_ids)
    need(tree["root_legal_actions"] == root_legal, "root legal action consistency")
    expected_leaves = [(initial_ids, 64 * root_counts[4], 0, ["STOP"])]
    branch_keys = []
    for n in range(8):
        action, innovation = n // 2, (-1 if n % 2 == 0 else 1)
        first = emission(action, innovation, h0)
        current = list(initial_ids)
        current[action] = first
        advance = consume("advance")
        h1 = finite_hex(advance["result_f32_hex"], 16, 4)
        feedback = struct.unpack("<16d", bytes.fromhex(payloads[first]["feedback_f64_hex"]))
        converted = b"".join(struct.pack("<I", f64_to_f32(v)) for v in feedback)
        need(advance == {"kind": "advance", "state_f32_hex": h0.hex(), "action": action,
                         "observation_f32_hex": converted.hex(), "remaining": 1, "result_f32_hex": h1.hex()},
             "recorded feedback F64-to-F32 input to advance")
        key = root + (action, media[first])
        branch_keys.append(key)
        counts, legal = policy(n + 1, h1, 1, key, current)
        stop = 1 + 9 * n
        need(branches[n] == {"first_action": action, "public_key": public_sha(key), "legal_actions": legal,
                             "stop_leaf": stop, "refine_leaves": [[stop + 1 + 2 * j, stop + 2 + 2 * j]
                                                                for j in range(4)]}, "literal branch public key")
        expected_leaves.append((list(current), 2 * root_counts[action] * counts[4], 1,
                                [action, innovation, "STOP"]))
        for second in range(4):
            for last_innovation in (-1, 1):
                last = emission(second, last_innovation, h1)
                terminal = list(current)
                terminal[second] = last
                expected_leaves.append((terminal, root_counts[action] * counts[second], 2,
                                        [action, innovation, second, last_innovation]))
    need(emission_index == 76, "all actual media emissions accounted for")
    for i, p in enumerate(payloads):
        need(consume("codec_quality") == {"kind": "codec_quality", "mode": MODES.index(p["mode"]),
                                         "quality": p["quality"]}, "saved score commitments; no target scoring rerun")
    need(cursor == len(calls), "no omitted or surplus observed call")
    for leaf, (ids, count, depth, path) in zip(leaves, expected_leaves):
        complete = all(payloads[i]["structural_complete"] for i in ids)
        status = "complete" if complete else "horizon_failure" if depth == 2 else "illegal_stop"
        need(leaf["payload_ids"] == ids and leaf["count"] == count and leaf["depth"] == depth
             and leaf["path"] == path and leaf["structural_complete"] is complete
             and leaf["terminal_status"] == status, "canonical physical path and completion semantics")
        need(depth == 2 or count == 0 or complete, "positive STOP has complete saved modalities")
    need(sum(l["count"] for l in leaves) == tree["integer_total"] == 1024
         and tree["failure_probability_count"] == sum(l["count"] for l in leaves if not l["structural_complete"])
         and tree["failure_net_reward"] == ["-1", "1"], "complete legacy physical counts")
    groups = {}
    for n, key in enumerate(branch_keys):
        groups.setdefault(key, []).extend(range(1 + 9 * n, 10 + 9 * n))
    return {"name": name, "root_public_sha256": public_sha(root),
            "literal_child_classes": len(groups), "public_groups_leaf_indices": list(groups.values()),
            "payload_bytes": sum(map(len, media)),
            "recorded_calls": len(calls), "head_forward_recomputed": False,
            "target_quality_recomputed": False}


def trace_and_publication(get, files, producer, checkpoint_data, pair_record, tree_reports):
    trace, result, decision = get("PROPOSAL_TRACE.json"), get("RESULT.json"), get("TRAIN_DECISION_FROZEN.json")
    expected_soft = {"initial": 8, "advance": 64, "policy": 72, "head": 608, "soft_quality": 608,
                     "core_graph_evaluations": 24, "Torch_VJP_calls": 16}
    need(trace["counters"] == expected_soft and len(trace["training_records"]) == 8, "original complete shared soft menu")
    need(trace["heldout_used"] is False and trace["codec_or_partition_derivative"] is False
         and trace["actual_serialized_objective_gradient"] is False and trace["higher_order_gradient"] is False
         and trace["preencoded_backbone_frozen"] is True and trace["actual_encoder_forward_calls"] == 0,
         "original training claim boundaries")
    need(pair_record["heldout_loaded"] is False and pair_record["bank_splits_loaded"] == 1
         and pair_record["same_budget_and_initial_theta"] is True and pair_record["parameters_trainable"] == PARAMETERS
         and pair_record["policy_parameters_unfrozen"] == 115
         and pair_record["train_context_ids"] == producer["train_ids"], "fair pair frozen before evaluation")
    shape_rows = layouts(4)
    for c, row in enumerate(trace["training_records"]):
        need(row["context"] == c and row["video_id"] == producer["train_ids"][c]
             and row["split"] == "train" and row["complete"] is True, "all eight fixed training contexts only")
        need(row["forward"]["counters"] == {"initial": 1, "advance": 8, "policy": 9, "head": 76,
                                          "soft_quality": 76, "head_commitments": 76, "state_policy_commitments": 9},
             "shared original per-context forward count")
        need(row["forward"]["frozen_public_feedback"] is True
             and row["forward"]["feedback_gradient_included"] is False, "original frozen feedback proxy")
        need(len(row["terminal_values"]) == 73 and all(math.isfinite(v) and 0 <= v <= 1 for v in row["terminal_values"]),
             "saved soft-terminal domain")
        groups = row["public_groups_leaf_indices"]
        actual_baseline = next(item for item in tree_reports if item["name"] == f"trees/baseline/train/{c:02d}.zip")
        need(groups == actual_baseline["public_groups_leaf_indices"], "soft proxy uses the actual frozen baseline partition")
        need(sorted(i for group in groups for i in group) == list(range(1, 73))
             and all(group for group in groups), "complete saved soft public grouping")
        need(len(row["raw_weights"]) == 73 + len(groups)
             and all(math.isfinite(v) and v >= 0 for v in row["raw_weights"]), "saved complete soft raw weights")
        for _label, arm in ARMS:
            vjp = row["VJP"][arm]
            need(vjp["create_graph"] is False and vjp["all_parameters_shared_across_nodes"] is True
                 and len(vjp["blocks"]) == 16, "saved VJP declaration and all sixteen block commitments")
            for saved, expected in zip(vjp["blocks"], shape_rows):
                need(saved["name"] == expected["name"] and saved["shape"] == expected["shape"]
                     and saved["bytes"] == expected["bytes"] and len(bytes.fromhex(saved["sha256"])) == 32,
                     "per-context VJP commitment shape; unavailable raw block not reconstructed")
        for name in ("mean", "recursive_mean_variance", "implicit_cubic_q8over9"):
            profile = row["profiles"][name]
            need(math.isfinite(profile["value"])
                 and struct.pack("<d", profile["value"]).hex() == profile["value_f64_hex"]
                 and profile["profile_gradient_unused_and_unlearned"] is True, "saved fixed-profile value encoding")
            need(len(profile["terminal_cotangent"]) == 73
                 and len(profile["raw_weight_cotangent"]) == len(row["raw_weights"])
                 and all(math.isfinite(v) for v in profile["terminal_cotangent"] + profile["raw_weight_cotangent"]),
                 "complete saved cotangent vectors, not an adjoint recomputation")
    need(result["pair_frozen"] == files["PAIR_FROZEN.json"]
         and result["training_decision_frozen"] == files["TRAIN_DECISION_FROZEN.json"]
         and decision["pair_frozen"] == files["PAIR_FROZEN.json"], "freeze pin linkage")
    for label, arm in ARMS:
        row = result["checkpoint_pins"][arm]
        expected = {"checkpoint": files[f"checkpoints/{label}.f32le"], "layout": files[f"checkpoints/{label}.layout.json"],
                    "gradient": files[f"gradients/{label}.f64le"], "gradient_layout": files[f"gradients/{label}.layout.json"],
                    "proposal": pair_record["candidates"][arm]["proposal"]}
        need(row == expected == pair_record["candidates"][arm], "published checkpoint and gradient records are actual complete artifacts")
    counters = result["counters"]
    for name, count in expected_soft.items():
        need(trace["counters"][name] == count, "original soft count retained")
    fixed = {"actual_trees_entered": 80, "actual_trees_returned": 80, "bank_codec_decodes": 128,
             "bank_codec_decodes_entered": 128, "bank_codec_decodes_returned": 128, "bank_splits_loaded": 2,
             "cohort_assessments": 6, "cold_context_exact_matches": 32, "exact_quality_rows": 576,
             "snapshot_count": 80, "reconstructed_node_laws": 720, "legacy_enclosures": 6}
    for key, value in fixed.items():
        need(counters[key] == value, "complete original menu: " + key)
    for key, value in (("model_initial", 80), ("model_advance", 640), ("model_policy", 720),
                       ("model_head", 6080), ("codec_emit", 6080), ("codec_decode", 6080),
                       ("codec_feedback", 6080), ("codec_quality", 6080)):
        need(counters[key + "_entered"] == counters[key + "_returned"] == value, "original entered/returned menu")
    need(counters["inverse_comparisons"] == counters["inverse_calls"] * 80 <= 115200
         and 0 < counters["local_evaluations"] <= 4032, "original bounded rational work record")
    need(result["status"] == "COMPLETE_FIXED_FULL_THETA_RECURSIVE_NDU_PAIR"
         and result["input_sha256"] == producer_sha and result["fixed_menu_completed"] is True
         and result["proposal_completed"] is True and result["publication_complete"] is True, "original normal complete result")
    need(result["deployment_accepted"] is False and result["global_neural_optimality_claimed"] is False
         and result["population_generalization_claimed"] is False and result["actual_encoder_training_or_forward"] is False
         and result["actual_sampling_calls"] == 0 and result["source_objective_is_soft_proxy"] is True,
         "preserve original non-deployment and non-optimality boundaries")
    need(decision["selection_used_eval"] is False and decision["automatic_adoption"] is False
         and result["training_selected"] == decision["selected"], "saved selection linkage, not gate recomputation")
    progress = get("PROGRESS_FINAL.json")
    proposals = {arm: item["proposal"] for arm, item in pair_record["candidates"].items()}
    need(progress["proposal_progress"]["completed_candidates"] == proposals, "final pair unchanged")
    need(all(progress["counters"][k] == v for k, v in counters.items() if k != "checks")
         and progress["counters"]["checks"] <= counters["checks"], "original final counters, separate receiver checks")
    runtime = get("RUNTIME.json")
    need(runtime["torch_version"] == "2.14.1+cpu" and runtime["threads"] == runtime["interop_threads"] == 1
         and runtime["deterministic_algorithms"] is True
         and runtime["python_binary_sha256"] == producer["runtime"]["python_executable"]["sha256"],
         "original recorded runtime binding, no runtime relaunched")
    cgroup = runtime["cgroup"]
    need(cgroup["values"]["memory.max"] == str(1 << 30) and cgroup["values"]["memory.swap.max"] == "0"
         and cgroup["values"]["cpu.max"] == "100000 100000" and cgroup["affinity"] == [0]
         and cgroup["nice"] == 15, "original recorded carrier limits unchanged")
    return {"producer_counters_unchanged": counters, "producer_soft_counters_unchanged": trace["counters"],
            "saved_training_selected": decision["selected"], "gate_recomputed_here": False,
            "archived_trees": len(tree_reports), "actual_encoder_forward_calls_here": 0}


def main(contract_path):
    global producer_sha
    resource.setrlimit(resource.RLIMIT_CPU, (95, 96))
    signal.alarm(155)
    contract_raw = read(contract_path, cap=65536)
    contract = parse(contract_raw)
    need(contract["schema"] == "full-theta-identity-reception-input.v2"
         and contract["actual_root"] == str(ACTUAL), "fixed new independent reception identity")
    need(contract["prepared_statically"] is True and contract["execute_now"] is False,
         "preparation metadata is retained; ROOT dispatch is the execution authorization")
    read(Path(__file__), contract["receiver_source"], cap=65536)
    producer_sha = contract["producer_input"]["sha256"]
    output = Path(contract["output_root"])
    need(output == BASE / "full_theta_identity_receiver_v2/actual_one", "one new receiver output identity")
    output.mkdir(parents=True, exist_ok=False)
    try:
        files = manifest(contract)
        cache = {}
        def raw(name):
            return read(ACTUAL / rel(name), files[name])
        def get(name):
            if name not in cache:
                cache[name] = parse(raw(name))
            return cache[name]
        producer, packets = original_inputs(contract, files, get)
        frozen, trace = get("PAIR_FROZEN.json"), get("PROPOSAL_TRACE.json")
        checkpoint_data, updates = checkpoint_and_update(get, raw, frozen, trace)
        reports = []
        for label in LABELS:
            for split in SPLITS:
                shared = {}
                checkpoint_label = label.removeprefix("cold_")
                for c, packet in enumerate(packets[split]):
                    name = f"trees/{label}/{split}/{c:02d}.zip"
                    reports.append(verify_tree(raw(name), name, packet, sha(checkpoint_data[checkpoint_label]), shared))
        cold = get("COLD_RELOAD.json")
        expected_rows = []
        for label, arm in ARMS:
            for split in SPLITS:
                for c in range(8):
                    hot_name, cold_name = f"trees/{label}/{split}/{c:02d}.zip", f"trees/cold_{label}/{split}/{c:02d}.zip"
                    need(raw(hot_name) == raw(cold_name), "full cold archive byte equality")
                    expected_rows.append({"arm": arm, "split": split, "context": c, "hot": files[hot_name],
                                          "cold": files[cold_name], "complete_archive_bytes_equal": True,
                                          "no_new_inverse_needed_when_full_inputs_equal": True})
        need(cold["contexts"] == expected_rows and cold["complete_matches"] == 32
             and cold["actual_full_parameter_reloads"] == 2 and cold["no_saved_state_only_substitution"] is True
             and cold["inherited_hot_exact_assessments"] is True, "complete cold record binding")
        publication = trace_and_publication(get, files, producer, checkpoint_data, frozen, reports)
        # Recheck every original byte pin after reception, never write inside original output.
        for name, pin in files.items():
            read(ACTUAL / name, pin)
        read(ACTUAL / "ARTIFACT_MANIFEST.json", contract["actual_manifest"])
        budget()
        answer = {"schema": "independent-full-theta-identity-reception.v2", "normal": True,
                  "contract_sha256": sha(contract_raw), "receiver_source": contract["receiver_source"],
                  "actual_manifest": contract["actual_manifest"], "original_file_count": 111,
                  "original_total_bytes": contract["actual_total_bytes"], "checkpoint_updates": updates,
                  "trees": reports, "cold_complete_byte_matches": len(expected_rows), "publication": publication,
                  "boundaries": {"model_or_producer_imports": 0, "forward_calls": 0, "optimization_calls": 0,
                                 "new_root_solves": 0, "codec_quality_recomputations": 0, "VJP_recomputations": 0,
                                 "head_tensor_recomputations": 0, "strict_CE_exp_log_recomputations": 0,
                                 "rational_NDU_certificate_checks": "separate stage 2",
                                 "external_process_terminal_independently_observed_here": False},
                  "independent_checks": CHECKS, "bytes_read": BYTES_READ,
                  "cpu_seconds": time.process_time() - START_CPU, "wall_seconds": time.monotonic() - START_WALL}
        encoded = (json.dumps(answer, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        if len(encoded) > 1 << 20:
            raise ValueError("bounded new reception receipt")
        with (output / "RESULT.json").open("xb") as handle:
            handle.write(encoded)
        print(json.dumps({"normal": True, "independent_checks": CHECKS, "bytes": len(encoded),
                          "sha256": sha(encoded), "output": str(output / "RESULT.json")}, sort_keys=True))
    except BaseException as error:
        failure = {"normal": False, "error_type": type(error).__name__, "error": str(error),
                   "independent_checks": CHECKS, "bytes_read": BYTES_READ, "science_reexecuted": False}
        with (output / "FAILURE.json").open("xb") as handle:
            handle.write((json.dumps(failure, sort_keys=True, indent=2) + "\n").encode())
        raise


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: receive_identity.py INPUT.json")
    main(sys.argv[1])
