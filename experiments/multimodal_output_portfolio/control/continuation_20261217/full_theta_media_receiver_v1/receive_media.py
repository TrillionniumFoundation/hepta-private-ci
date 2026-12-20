"""Bounded independent decoding/scoring of stored media. No model or producer imports."""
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
import zlib
from fractions import Fraction as F

BASE = Path("/workspace/library-files/.scratch/hepta-private-ci-722d298732ac")
ACTUAL = BASE / "full_theta_recursive_actual_v1/actual_one"
BANK = BASE / "neural_media_original_bank_reception_v1/bank_01"
NAMES, EXT = ("text", "image", "audio", "video"), ("txt", "png", "wav", "avi")
SPLITS = ("train", "eval")
ARMS = (("mean", "mean"), ("ndu", "implicit_cubic_q8over9"))
CHECKS, READ_BYTES = 0, 0
WORK = {"bank_target_decodes": 0, "actual_hot_payload_decodes": 0, "exact_quality_recomputations": 0,
        "feedback_recomputations": 0, "feedback_words_checked": 0, "hot_archives": 0,
        "cold_full_archive_equalities": 0, "cold_payload_results_inherited_by_exact_bytes": 0,
        "numeric_quality_elements": 0, "feedback_value_terms": 0, "text_edit_cells": 0}
START_CPU, START_WALL = time.process_time(), time.monotonic()


def budget():
    if time.process_time() - START_CPU > 90 or time.monotonic() - START_WALL > 150:
        raise RuntimeError("fixed pure-data reception time limit")
    if CHECKS > 4000000 or READ_BYTES > 512 << 20:
        raise RuntimeError("fixed pure-data reception menu limit")


def need(ok, reason):
    global CHECKS
    CHECKS += 1
    if CHECKS % 1024 == 0:
        budget()
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "no duplicate JSON key")
        result[key] = value
    return result


def reject(value):
    raise ValueError("nonfinite JSON literal " + value)


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def read(path, pin=None, cap=8 << 20):
    global READ_BYTES
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink() and 0 <= before.st_size <= cap, "bounded ordinary file")
    with path.open("rb") as handle:
        raw = handle.read(cap + 1)
    after = path.lstat()
    stamp = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    need(stamp(before) == stamp(after) and len(raw) == before.st_size, "complete stable file read")
    READ_BYTES += len(raw)
    if pin is not None:
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "complete original byte pin: " + str(path))
    budget()
    return raw


def safe_name(name):
    need(type(name) is str and name and not name.startswith("/")
         and all(p not in ("", ".", "..") for p in name.split("/")), "original relative artifact name")
    return name


def exact_pair(value):
    return [str(value.numerator), str(value.denominator)]


def riff_children(body):
    """Parse one already bounded RIFF list, preserving exact order and padding."""
    cursor, children = 0, []
    while cursor < len(body):
        need(len(children) < 8 and cursor + 8 <= len(body), "complete bounded RIFF child")
        tag = body[cursor:cursor + 4]
        length = int.from_bytes(body[cursor + 4:cursor + 8], "little")
        start, end = cursor + 8, cursor + 8 + length
        need(end + (length & 1) <= len(body), "RIFF exact child bounds")
        need(not length & 1 or body[end] == 0, "RIFF canonical odd-length padding")
        children.append((tag, body[start:end]))
        cursor = end + (length & 1)
    need(cursor == len(body), "no omitted RIFF suffix")
    return children


def decode_text(raw):
    if len(raw) > 63:
        return False, (), "missing EOS within 64 positions"
    try:
        raw.decode("utf-8", errors="strict")
    except UnicodeError:
        return False, (), "invalid UTF8"
    return True, tuple(raw), "ok"


def decode_image(raw):
    need(raw[:8] == b"\x89PNG\r\n\x1a\n", "PNG signature")
    cursor, bodies = 8, []
    for wanted in (b"IHDR", b"IDAT", b"IEND"):
        need(cursor + 12 <= len(raw), "PNG complete chunk header")
        length = int.from_bytes(raw[cursor:cursor + 4], "big")
        end = cursor + 8 + length
        need(end + 4 <= len(raw) and raw[cursor + 4:cursor + 8] == wanted, "PNG original chunk menu")
        body = raw[cursor + 8:end]
        check = int.from_bytes(raw[end:end + 4], "big")
        need(zlib.crc32(wanted + body) == check, "PNG CRC")
        bodies.append(body)
        cursor = end + 4
    need(cursor == len(raw) and bodies[2] == b"", "PNG original end and no suffix")
    need(len(bodies[0]) == 13 and struct.unpack(">IIBBBBB", bodies[0]) == (32, 32, 8, 2, 0, 0, 0),
         "original 32x32 RGB8 PNG format")
    inflater = zlib.decompressobj()
    scan = inflater.decompress(bodies[1], 3105)
    need(len(scan) == 3104 and inflater.eof and not inflater.unused_data and not inflater.unconsumed_tail,
         "bounded complete original PNG stream")
    result = []
    for row in range(32):
        start = 97 * row
        need(scan[start] == 0, "original PNG filter zero")
        result.extend(scan[start + 1:start + 97])
    need(len(result) == 3072, "complete PNG RGB bytes")
    return True, tuple(result), "ok"


def decode_audio(raw):
    need(raw[:4] == b"RIFF" and len(raw) >= 12 and raw[8:12] == b"WAVE"
         and int.from_bytes(raw[4:8], "little") + 8 == len(raw), "complete WAV RIFF outer")
    children = riff_children(raw[12:])
    need([x[0] for x in children] == [b"fmt ", b"data"], "original WAV child order")
    fmt, pcm = children[0][1], children[1][1]
    need(len(fmt) == 16 and struct.unpack("<HHIIHH", fmt) == (1, 1, 16000, 32000, 2, 16)
         and len(pcm) == 32000, "original mono16k PCM16 WAV")
    return True, struct.unpack("<16000h", pcm), "ok"


def decode_video(raw):
    need(raw[:4] == b"RIFF" and len(raw) >= 12 and raw[8:12] == b"AVI "
         and int.from_bytes(raw[4:8], "little") + 8 == len(raw), "complete AVI RIFF outer")
    outer = riff_children(raw[12:])
    need([x[0] for x in outer] == [b"LIST", b"LIST", b"idx1"], "original AVI list/index menu")
    header, movie, index = [x[1] for x in outer]
    need(header[:4] == b"hdrl" and movie[:4] == b"movi", "AVI list identities")
    header_parts = riff_children(header[4:])
    need([x[0] for x in header_parts] == [b"avih", b"LIST"], "AVI header children")
    avih, stream = header_parts[0][1], header_parts[1][1]
    need(len(avih) == 56 and struct.unpack("<14I", avih) ==
         (250000, 12288, 0, 16, 4, 0, 1, 3072, 32, 32, 0, 0, 0, 0), "original four-frame AVI timing/size")
    need(stream[:4] == b"strl", "AVI stream-list identity")
    stream_parts = riff_children(stream[4:])
    need([x[0] for x in stream_parts] == [b"strh", b"strf"], "AVI stream headers")
    strh, strf = [x[1] for x in stream_parts]
    need(len(strh) == 56 and struct.unpack("<4s4sIHHIIIIIIIIhhhh", strh) ==
         (b"vids", b"DIB ", 0, 0, 0, 0, 1, 4, 0, 4, 3072, 0xffffffff, 0, 0, 0, 32, 32),
         "original uncompressed AVI stream format")
    need(len(strf) == 40 and struct.unpack("<IiiHHIIiiII", strf) ==
         (40, 32, 32, 1, 24, 0, 3072, 0, 0, 0, 0), "original DIB dimensions")
    frames = riff_children(movie[4:])
    need(len(frames) == 4 and all(tag == b"00db" and len(body) == 3072 for tag, body in frames),
         "all four actual complete DIB frames")
    need(len(index) == 64, "original complete AVI index")
    for i, values in enumerate(struct.iter_unpack("<4sIII", index)):
        need(values == (b"00db", 16, 4 + i * 3080, 3072), "original frame offset/index")
    pixels = []
    for _tag, frame in frames:
        for y in range(31, -1, -1):
            row = frame[96 * y:96 * (y + 1)]
            for start in range(0, 96, 3):
                pixels.extend((row[start + 2], row[start + 1], row[start]))
    need(len(pixels) == 12288, "complete AVI bottom-up BGR to top-down RGB")
    return True, tuple(pixels), "ok"


def decode(mode, raw):
    need(type(mode) is int and 0 <= mode < 4 and type(raw) is bytes and len(raw) <= 32768,
         "original bounded media type")
    return (decode_text, decode_image, decode_audio, decode_video)[mode](raw)


def completion(mode, decoded):
    valid, values, _status = decoded
    if not valid:
        return False
    return 1 <= len(values) <= 63 if mode == 0 else len(values) == (64, 3072, 16000, 12288)[mode]


def text_distance(a, b):
    WORK["text_edit_cells"] += len(a) * len(b)
    need(WORK["text_edit_cells"] <= 912 * 63 * 63, "bounded original byte-edit menu")
    row = list(range(len(b) + 1))
    for i, left in enumerate(a):
        diagonal, row[0] = row[0], i + 1
        for j, right in enumerate(b):
            above = row[j + 1]
            row[j + 1] = min(row[j] + 1, above + 1, diagonal + int(left != right))
            diagonal = above
    return row[-1]


def quality(mode, decoded, target):
    valid, values, _status = decoded
    need(target[0] is True, "valid fixed decoded target")
    expected = target[1]
    if not valid:
        return F(0)
    if mode == 0:
        distance = text_distance(values, expected)
        return F(max(1, len(values), len(expected)) - distance, max(1, len(values), len(expected)))
    need(len(values) == len(expected) == (64, 3072, 16000, 12288)[mode], "actual target sample shape")
    square = 0
    for a, b in zip(values, expected):
        delta = a - b
        square += delta * delta
    WORK["numeric_quality_elements"] += len(values)
    need(WORK["numeric_quality_elements"] <= 28600320, "bounded exact sample scoring menu")
    span = 65535 if mode == 2 else 255
    denominator = len(values) * span * span
    need(0 <= square <= denominator, "original bounded squared score")
    return F(denominator - square, denominator)


def sum312(terms):
    """Explicit finite-float Neumaier order from CPython 3.12.3; no host sum()."""
    iterator = iter(terms)
    try:
        total = 0.0 + next(iterator)  # Original default integer-zero transition.
    except StopIteration:
        return 0.0
    correction = 0.0
    for value in iterator:
        candidate = total + value
        if abs(total) >= abs(value):
            residual = (total - candidate) + value
        else:
            residual = (value - candidate) + total
        correction = correction + residual
        total = candidate
    if correction != 0.0 and math.isfinite(correction):
        total = total + correction
    need(math.isfinite(total), "finite explicit original feedback reduction")
    return total


def feedback(mode, decoded):
    valid, values, _status = decoded
    if not valid:
        return [0.0] * 15 + [-1.0]
    if not values:
        return [0.0] * 15 + [1.0]
    scale, shift = (32768.0, 0.0) if mode == 2 else (127.5, -1.0)
    result = []
    for bin_index in range(15):
        left, right = len(values) * bin_index // 15, len(values) * (bin_index + 1) // 15
        count = right - left
        terms = (values[j] / scale + shift for j in range(left, right))
        result.append(sum312(terms) / count if count else 0.0)
    WORK["feedback_value_terms"] += len(values)
    need(WORK["feedback_value_terms"] <= 28657776, "bounded original feedback term menu")
    return result + [1.0]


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



def file_set(root):
    names = []
    for directory, directories, files in os.walk(root, followlinks=False):
        need(all(not (Path(directory) / d).is_symlink() for d in directories), "ordinary artifact directory")
        names.extend((Path(directory) / name).relative_to(root).as_posix() for name in files)
    need(len(names) == len(set(names)), "unique original paths")
    return set(names)


def bind_inputs(contract):
    original = parse(read(ACTUAL / "ARTIFACT_MANIFEST.json", contract["actual_manifest"]))
    need(original["scientific_status"] == "COMPLETE_FIXED_FULL_THETA_RECURSIVE_NDU_PAIR"
         and original["publication_complete"] is True and original["fixed_menu_completed"] is True
         and [p["name"] for p in original["files"]] == expected_names(), "normal exact original experiment publication")
    files = {safe_name(row["name"]): row for row in original["files"]}
    need(file_set(ACTUAL) == set(files) | {"ARTIFACT_MANIFEST.json"}, "whole 111-file actual set")
    total = 0
    for name, pin in files.items():
        read(ACTUAL / name, pin)
        total += pin["bytes"]
    need(total == original["payload_bytes"] and total + contract["actual_manifest"]["bytes"] == 119505796,
         "whole original output bytes")
    bank_receipt = parse(read(contract["original_bank_receipt"]["path"], contract["original_bank_receipt"]))
    transport = parse(read(contract["new_bank_transport_receipt"]["path"], contract["new_bank_transport_receipt"]))
    need(bank_receipt["normal"] is True and bank_receipt["file_count"] == 145
         and bank_receipt["total_bytes"] == 1789527, "original complete bank byte receipt")
    need(transport["normal"] is True and transport["metadata_only"] is True
         and transport["all_145_original_file_pins_match"] is True
         and transport["original_file_count"] == 145 and transport["original_total_bytes"] == 1789527
         and transport["local_root"] == str(BANK)
         and transport["codec_decode"] == transport["model_forward"] == transport["quality_recompute"] == 0,
         "new pure-transport bank receipt, no scientific scope invented")
    bank_files = {safe_name(row["path"]): row for row in bank_receipt["files"]}
    need(len(bank_files) == 145 and file_set(BANK) == set(bank_files), "whole original bank file set")
    bank_total = 0
    for name, pin in bank_files.items():
        read(BANK / name, pin, cap=1 << 20)
        bank_total += pin["bytes"]
    need(bank_total == 1789527, "all original bank payload bytes")
    bank_raw = read(BANK / "BANK_MANIFEST.json", contract["bank_manifest"])
    bank = parse(bank_raw)
    producer = parse(read(contract["producer_input"]["path"], contract["producer_input"]))
    need(len(bank["packets"]) == 16 and len({p["participant_id"] for p in bank["packets"]}) == 16,
         "original disjoint participant manifest")
    return files, bank_files, bank, producer


def target_data(bank, bank_files, producer):
    packets, targets, proof = {}, {}, []
    for split in SPLITS:
        packets[split] = [packet for packet in bank["packets"] if packet["split"] == split]
        need([p["video_id"] for p in packets[split]] == producer[split + "_ids"], "original fixed context order")
        for packet in packets[split]:
            need(packet["mask"] == [1, 1, 1, 1] and len(packet["targets"]) == 4, "complete fixed target modalities")
            values = []
            for mode, pin in enumerate(packet["targets"]):
                original_pin = bank_files[pin["name"]]
                need(pin["bytes"] == original_pin["bytes"] and pin["sha256"] == original_pin["sha256"],
                     "target is from original admitted bank")
                data = read(BANK / safe_name(pin["name"]), pin, cap=32768)
                decoded = decode(mode, data)
                WORK["bank_target_decodes"] += 1
                need(decoded[0] is True, "actual fixed target valid under original codec")
                values.append(decoded)
                proof.append({"video_id": packet["video_id"], "split": split, "mode": mode,
                              "source": pin, "decoded_values": len(decoded[1]), "valid": decoded[0], "status": decoded[2]})
            targets[(split, packet["video_id"])] = tuple(values)
    need(WORK["bank_target_decodes"] == 64, "exactly all 64 target payloads decoded")
    return packets, targets, proof


def archive_quality(raw, name, packet, targets, checkpoint_sha):
    budget()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        need(len(infos) == 78 and len(set(archive.namelist())) == 78
             and all(i.compress_type == zipfile.ZIP_STORED and i.file_size == i.compress_size <= 8 << 20 for i in infos),
             "original complete stored tree archive")
        record, calls = parse(archive.read("TREE.json")), parse(archive.read("CALLS.json"))
        payloads = record["payloads"]
        need(len(payloads) == 76 and record["video_id"] == packet["video_id"]
             and record["checkpoint_sha256"] == checkpoint_sha
             and record["targets_sha256"] == [x["sha256"] for x in packet["targets"]]
             and record["inputs_sha256"] == [x["sha256"] for x in packet["inputs"]],
             "original output checkpoint/context/target binding")
        members = ["TREE.json", "CALLS.json"] + [f"media/{i:03d}.{EXT[NAMES.index(p['mode'])]}"
                                                  for i, p in enumerate(payloads)]
        need(archive.namelist() == members and record["payloads_fully_saved"] is True, "all original media members")
        ordered = calls["calls"]
        observed_decode = [c for c in ordered if c["kind"] == "codec_decode"]
        observed_quality = [c for c in ordered if c["kind"] == "codec_quality"]
        observed_feedback = [c for c in ordered if c["kind"] == "codec_feedback"]
        need(len(ordered) == 398 and len(observed_decode) == len(observed_quality) == len(observed_feedback) == 76,
             "complete saved per-payload decode/quality/feedback observations")
        need(calls["model_input_targets"] is False, "saved targets only used by scoring")
        scores, completions, validities, feedback_bytes, mode_counts = [], [], [], [], [0] * 4
        for i, payload in enumerate(payloads):
            mode = NAMES.index(payload["mode"])
            mode_counts[mode] += 1
            data = archive.read(members[i + 2])
            need(len(data) == payload["bytes"] and sha(data) == payload["sha256"]
                 and record["payload_storage"][i] == {"name": members[i + 2], "bytes": len(data), "sha256": sha(data)},
                 "complete actual stored media bytes")
            decoded = decode(mode, data)
            WORK["actual_hot_payload_decodes"] += 1
            complete = completion(mode, decoded)
            need(payload["decoded_valid"] is decoded[0] and payload["decode_status"] == decoded[2]
                 and payload["structural_complete"] is complete, "independent actual decode and structural completion")
            need(observed_decode[i] == {"kind": "codec_decode", "mode": mode, "input_bytes": len(data),
                                        "input_sha256": sha(data), "valid": decoded[0], "status": decoded[2]},
                 "independent decode matches actual call record")
            score = quality(mode, decoded, targets[mode])
            WORK["exact_quality_recomputations"] += 1
            need(0 <= score <= 1 and payload["quality"] == exact_pair(score)
                 and observed_quality[i] == {"kind": "codec_quality", "mode": mode, "quality": exact_pair(score)},
                 "exact target-based quality agrees with tree and call record")
            vector = feedback(mode, decoded)
            encoded = struct.pack("<16d", *vector)
            WORK["feedback_recomputations"] += 1
            WORK["feedback_words_checked"] += 16
            need(encoded.hex() == payload["feedback_f64_hex"]
                 and observed_feedback[i] == {"kind": "codec_feedback", "mode": mode, "f64_hex": encoded.hex()},
                 "independent original binary64 feedback words")
            scores.append(exact_pair(score))
            completions.append(complete)
            validities.append(decoded[0])
            feedback_bytes.append(encoded)
            del decoded
        need(mode_counts == [19, 19, 19, 19], "original full four-mode emission menu")
    WORK["hot_archives"] += 1
    return {"name": name, "video_id": packet["video_id"], "checkpoint_sha256": checkpoint_sha,
            "target_sha256": [p["sha256"] for p in packet["targets"]], "media_members_checked": 76,
            "mode_counts": mode_counts, "qualities": scores, "structural_complete": completions,
            "decoded_valid": validities, "feedback_all_f64le_bytes": 76 * 128,
            "feedback_all_f64le_sha256": sha(b"".join(feedback_bytes)),
            "head_tensor_or_model_forward_recomputed": False}


def limit_signal(signum, _frame):
    raise RuntimeError("fixed media-reception resource signal " + str(signum))


def main(input_path):
    signal.signal(signal.SIGALRM, limit_signal)
    signal.signal(signal.SIGXCPU, limit_signal)
    resource.setrlimit(resource.RLIMIT_CPU, (95, 96))
    signal.alarm(155)
    contract_raw = read(input_path, cap=65536)
    contract = parse(contract_raw)
    need(contract["schema"] == "full-theta-media-reception-input.v1"
         and contract["actual_root"] == str(ACTUAL) and contract["bank_root"] == str(BANK)
         and contract["prepared_statically"] is True and contract["execute_now"] is False,
         "fixed prepared pure-data receiver")
    read(Path(__file__), contract["receiver_source"], cap=65536)
    need(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53 and sys.float_info.rounds == 1,
         "binary64 nearest primitive operations for explicit original feedback order")
    output = Path(contract["output_root"])
    need(output == BASE / "full_theta_media_receiver_v1/actual_one", "one new exclusive receipt identity")
    output.mkdir(parents=True, exist_ok=False)
    try:
        files, bank_files, bank, producer = bind_inputs(contract)
        def raw(name):
            return read(ACTUAL / name, files[name])
        runtime = parse(raw("RUNTIME.json"))
        need(runtime["python_version"].startswith("3.12.3 ")
             and runtime["python_binary_sha256"] == producer["runtime"]["python_executable"]["sha256"],
             "original recorded Python version bound to admitted binary")
        need(contract["feedback_reference"]["upstream_git_blob"] == "84fbc33a48ca61043f111f62946dea956b22c616",
             "fixed reviewed CPython 3.12.3 finite-float sum reference")
        packets, targets, target_proof = target_data(bank, bank_files, producer)
        hot, cold = {}, []
        for label in ("baseline", "mean", "ndu"):
            checkpoint_sha = files[f"checkpoints/{label}.f32le"]["sha256"]
            for split in SPLITS:
                for context, packet in enumerate(packets[split]):
                    name = f"trees/{label}/{split}/{context:02d}.zip"
                    hot[name] = archive_quality(raw(name), name, packet, targets[(split, packet["video_id"])], checkpoint_sha)
        # A pure decoder/quality/feedback function has the same result on the exact same bytes and target.
        # Prove all 32 cold identities independently; do not count them as fresh decoder calls.
        for label, arm in ARMS:
            for split in SPLITS:
                for context, packet in enumerate(packets[split]):
                    hot_name = f"trees/{label}/{split}/{context:02d}.zip"
                    cold_name = f"trees/cold_{label}/{split}/{context:02d}.zip"
                    need(raw(hot_name) == raw(cold_name), "whole cold archive equals verified hot archive byte-for-byte")
                    need(hot[hot_name]["video_id"] == packet["video_id"]
                         and hot[hot_name]["target_sha256"] == [p["sha256"] for p in packet["targets"]],
                         "same fixed target for cold proof reuse")
                    WORK["cold_full_archive_equalities"] += 1
                    WORK["cold_payload_results_inherited_by_exact_bytes"] += 76
                    cold.append({"arm": arm, "split": split, "context": context, "hot": files[hot_name],
                                 "cold": files[cold_name], "whole_archive_bytes_equal": True,
                                 "target_sha256": hot[hot_name]["target_sha256"], "payload_results_inherited": 76,
                                 "additional_decoder_calls": 0})
        expected = {"bank_target_decodes": 64, "actual_hot_payload_decodes": 3648,
                    "exact_quality_recomputations": 3648, "feedback_recomputations": 3648,
                    "feedback_words_checked": 58368, "hot_archives": 48,
                    "cold_full_archive_equalities": 32, "cold_payload_results_inherited_by_exact_bytes": 2432,
                    "numeric_quality_elements": 28600320}
        need(all(WORK[k] == n for k, n in expected.items()), "complete predeclared independent decoding/scoring menu")
        original = parse(raw("RESULT.json"))
        need(original["publication_complete"] is True and original["status"] == "COMPLETE_FIXED_FULL_THETA_RECURSIVE_NDU_PAIR"
             and original["input_sha256"] == contract["producer_input"]["sha256"]
             and original["deployment_accepted"] is False, "original normal publication and unchanged deployment status")
        for method in ("decode", "quality", "feedback"):
            need(original["counters"][f"codec_{method}_entered"] == original["counters"][f"codec_{method}_returned"] == 6080,
                 "original producer codec counts retained separately")
        for name, pin in files.items():
            read(ACTUAL / name, pin)
        read(ACTUAL / "ARTIFACT_MANIFEST.json", contract["actual_manifest"])
        for name, pin in bank_files.items():
            read(BANK / name, pin, cap=1 << 20)
        budget()
        result = {
            "schema": "independent-full-theta-media-reception.v1", "normal": True,
            "input_contract_sha256": sha(contract_raw), "receiver_source": contract["receiver_source"],
            "original_manifest": contract["actual_manifest"], "original_bank_receipt": contract["original_bank_receipt"],
            "new_bank_transport_receipt": contract["new_bank_transport_receipt"],
            "original_actual_files": 111, "original_bank_files": 145,
            "targets": target_proof, "hot": list(hot.values()), "cold_exact_byte_inheritance": cold,
            "independent_work": WORK, "producer_counters_unchanged": original["counters"],
            "feedback_reference": contract["feedback_reference"],
            "scope": {"total_original_payload_results_verified": 6080,
                      "fresh_media_decodes_including_targets": WORK["bank_target_decodes"] + WORK["actual_hot_payload_decodes"],
                      "cold_exact_input_proof_is_not_new_decode": True,
                      "all_quality_pairs_and_feedback_words_match_original_records": True,
                      "quality_meaning": "original UTF-8-byte edit score or normalized integer sample squared-error score",
                      "model_or_producer_imports": 0, "model_forward_calls": 0, "head_tensor_recomputations": 0,
                      "VJP_calls": 0, "optimization_steps": 0, "new_NDU_root_solves": 0, "new_encoder_forwards": 0,
                      "strict_CE_exp_log_recomputations": 0, "input_media_decodes": 0,
                      "semantic_or_population_quality_claimed": False, "deployment_accepted": False,
                      "remote_job_terminal_independently_observed_here": False},
            "independent_checks": CHECKS, "bytes_read": READ_BYTES,
            "cpu_seconds": time.process_time() - START_CPU, "wall_seconds": time.monotonic() - START_WALL}
        encoded = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        if len(encoded) > 2 << 20:
            raise ValueError("bounded new independent media receipt")
        with (output / "RESULT.json").open("xb") as handle:
            handle.write(encoded)
        print(json.dumps({"normal": True, "independent_checks": CHECKS, "bytes": len(encoded),
                          "sha256": sha(encoded), "output": str(output / "RESULT.json")}, sort_keys=True))
    except BaseException as error:
        failure = {"normal": False, "error_type": type(error).__name__, "error": str(error),
                   "independent_checks": CHECKS, "bytes_read": READ_BYTES, "work_completed": WORK,
                   "model_forward": 0, "producer_imports": 0, "science_reexecuted": False}
        with (output / "FAILURE.json").open("xb") as handle:
            handle.write((json.dumps(failure, sort_keys=True, indent=2) + "\n").encode())
        raise


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: receive_media.py INPUT.json")
    main(sys.argv[1])
