"""One fixed train-only shared PCM residual search; no model or codec execution."""
import array
import hashlib
import json
import os
import resource
import signal
import stat
import struct
import sys
import time
from fractions import Fraction

SOURCE = "/home/qian-qi/HeptaRuntimeTasks/ndu-audio-zero-bin-residual-selector-20261218-v1.py"
OUT = "/home/qian-qi/HeptaRuntimeTasks/ndu-audio-zero-bin-residual-selector-20261218-v1"
RUN = "/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-memory-generator-law-floor-20261218-v1/run_01"
BANK = "/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-natural-bank-assembly-20261218-v11/bank_01"
TERMINAL = "/home/qian-qi/HeptaRuntimeTasks/ndu-memory-generator-law-floor-terminal-20261218-v1.native.json"
CHECKPOINT = "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2"
FUNCTIONAL = "6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664"
TRAIN = ("P06_02", "P09_01", "P14_03", "P08_25", "P15_11", "P16_02", "P12_05", "P22_105")
MODES = ("text", "image", "audio", "video")
DIFFERENCES = (1, 7, 31, 127, 257, 503)
BINS = tuple((16000*k//15, 16000*(k+1)//15) for k in range(15))
SAMPLES, OCCURRENCES, MENU_PAIRS, MAX_SELECTED = 16000, 152, 82110, 64
LOW, HIGH, MAX_D = -32767, 32767, 1024
QUALITY_DEN = 16000 * 65535 * 65535
CE_DEN = 8 * QUALITY_DEN
INPUT_CAP, INPUT_TOTAL_CAP = 65536, 16*1024*1024
CAPS = {
    "source.original.py": 65536, "input.original.json": 65536,
    "ADMISSION.json": 65536, "SEARCH.json": 131072,
    "SSE_DELTAS.json": 262144, "RESIDUAL.i16le": 32000,
    "RESULT.json": 65536, "ARTIFACT_MANIFEST.json": 65536,
}
WALL, CPU = time.monotonic(), time.process_time()
READS, WRITTEN = {}, {}
OUT_FD = None
SCAN_HASH = None
REPORT = {
    "schema": "train-audio-zero-bin-residual-search-result.v1",
    "complete": False, "status": "NOT_STARTED", "scientific_adoption": False,
    "model_calls": 0, "encoder_calls": 0, "codec_module_calls": 0,
    "actor_calls": 0, "autograd_calls": 0, "development_payloads_read": 0,
    "complete_pairs": 0, "occurrence_checks": 0, "eligible_pairs": 0,
    "selected_pairs": 0, "scan_complete": False, "postread_complete": False,
    "head_weight_realization": None, "new_full_tree_acceptance": None,
    "checkpoint_rehashed_here": False,
}


class BudgetExceeded(RuntimeError):
    pass


def need(ok, why):
    if not ok:
        raise ValueError(why)


def check(publication=False):
    wall, cpu = time.monotonic()-WALL, time.process_time()-CPU
    if wall > (109.5 if publication else 105) or cpu > (100.8 if publication else 100):
        raise BudgetExceeded("bounded publication" if publication else "shared search budget")


def alarm(signum, frame):
    raise BudgetExceeded("normal process signal budget")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode("ascii")


def parse(raw):
    def unique(rows):
        value = {}
        for key, item in rows:
            need(key not in value, "duplicate JSON key")
            value[key] = item
        return value
    def reject(word):
        raise ValueError("nonfinite JSON constant")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject)


def qpair(q):
    return [str(q.numerator), str(q.denominator)]


def stamp(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink)


def directory(path):
    need(type(path) is str and path.startswith("/") and "//" not in path,
         "canonical absolute directory")
    parts = path.split("/")[1:]
    need(all(p and p not in (".", "..") for p in parts), "directory components")
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in parts:
            new = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = new
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_fixed(path, count, expected_sha, cap, publication=False):
    check(publication)
    need(type(path) is str and path.startswith("/") and "//" not in path, "absolute input")
    parent, name = path.rsplit("/", 1)
    need(name and name not in (".", ".."), "regular filename")
    parent_fd, fd = directory(parent), None
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent_fd)
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, "bounded regular input with nlink1")
        if count is not None:
            need(type(count) is int and before.st_size == count, "exact input length")
        chunks, total = [], 0
        while True:
            check(publication)
            block = os.read(fd, min(65536, cap+1-total))
            if not block:
                break
            chunks.append(block)
            total += len(block)
            need(total <= cap, "input read cap")
        raw = b"".join(chunks)
        after = os.fstat(fd)
        current = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        need(stamp(before) == stamp(after) == stamp(current) and len(raw) == before.st_size,
             "single-file version stable during full read")
        need(type(expected_sha) is str and len(expected_sha) == 64 and sha(raw) == expected_sha,
             "full input SHA256")
        return raw, stamp(before)
    finally:
        if fd is not None:
            os.close(fd)
        os.close(parent_fd)


def read_role(roles, name):
    item = roles[name]
    raw, version = read_fixed(item["path"], item["bytes"], item["sha256"], 4*1024*1024)
    READS[name] = {"path": item["path"], "bytes": len(raw), "sha256": sha(raw),
                   "before_after_version": list(map(str, version))}
    return raw


def save(name, raw, publication=False):
    check(publication)
    need(name in CAPS and name not in WRITTEN and type(raw) is bytes
         and len(raw) <= CAPS[name], "bounded create-only output")
    need(sum(v["bytes"] for v in WRITTEN.values())+len(raw) <= 2*1024*1024, "total output cap")
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=OUT_FD)
    try:
        at = 0
        while at < len(raw):
            check(publication)
            wrote = os.write(fd, raw[at:at+65536])
            need(wrote > 0, "output progress")
            at += wrote
        os.fsync(fd)
    finally:
        os.close(fd)
    back, version = read_fixed(OUT+"/"+name, len(raw), sha(raw), CAPS[name], publication)
    need(back == raw, "complete output readback")
    WRITTEN[name] = {"bytes": len(raw), "sha256": sha(raw)}
    return dict(WRITTEN[name])


def limits():
    need(sys.version_info[:3] == (3, 12, 3) and sys.byteorder == "little",
         "fixed desktop CPython 3.12.3 little-endian")
    need(array.array("h").itemsize == 2 and array.array("i").itemsize == 4, "integer array widths")
    for key, wanted in (
        (resource.RLIMIT_AS, (256*1024*1024, 256*1024*1024)),
        (resource.RLIMIT_CPU, (100, 101)), (resource.RLIMIT_FSIZE, (1024*1024, 1024*1024)),
        (resource.RLIMIT_NOFILE, (64, 64)), (resource.RLIMIT_CORE, (0, 0)),
    ):
        old = resource.getrlimit(key)
        new = tuple(w if a == resource.RLIM_INFINITY else min(a, w) for a, w in zip(old, wanted))
        need(new[0] <= new[1], "only tighten inherited rlimit")
        resource.setrlimit(key, new)
    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGXCPU, alarm)
    signal.alarm(110)


def wav_pcm(raw):
    header = (b"RIFF"+struct.pack("<I", 32036)+b"WAVEfmt "
              +struct.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16)
              +b"data"+struct.pack("<I", 32000))
    need(len(raw) == 32044 and raw[:44] == header, "exact fixed 44-byte mono PCM16 WAV")
    values = array.array("h")
    values.frombytes(raw[44:])
    need(len(values) == SAMPLES, "exact 16000 PCM words")
    return values


def feedback_hex(values):
    # All scaled terms and sums are exactly dyadic in F64: at most 1067 int16 terms.
    return struct.pack("<16d", *(sum(values[a:b])/32768.0/(b-a) for a, b in BINS), 1.0).hex()


def admit(spec):
    need(spec["schema"] == "hepta.audio-zero-bin-residual-selection.input.v1"
         and spec["run_root"] == RUN and spec["bank_root"] == BANK
         and spec["output_root"] == OUT and tuple(spec["train_contexts"]) == TRAIN
         and spec["accepted_checkpoint_sha256"] == CHECKPOINT
         and spec["accepted_functional_id"] == FUNCTIONAL, "fixed training identity")
    need(spec["menu"] == {
        "differences": list(DIFFERENCES), "feedback_bins": 15, "pair_count": MENU_PAIRS,
        "max_occurrences": OCCURRENCES, "max_selected_disjoint_pairs": MAX_SELECTED,
        "max_d": MAX_D, "generated_pcm_bounds": [LOW, HIGH], "target_pcm_bounds": [-32768, 32767],
        "ranking": ["score_desc", "i_asc", "j_asc", "sign_asc"],
    }, "predeclared fixed search menu")
    roles = spec["roles"]
    paths = {"outer_manifest": RUN+"/ARTIFACT_MANIFEST.json", "parent_receipt": RUN+"/parent_receipt.json",
             "normal_terminal": TERMINAL, "bank_manifest": BANK+"/BANK_MANIFEST.json"}
    for k in range(8):
        paths[f"tree_{k:02d}"] = RUN+f"/calculation/train_baseline/tree_{k:02d}.json"
        paths[f"bundle_{k:02d}"] = RUN+f"/calculation/train_baseline/tree_{k:02d}.payloads.bin"
        paths[f"target_{k:02d}"] = BANK+f"/packets/{k+8:02d}/targets.audio.wav"
    need(set(roles) == set(paths) and len(roles) == 28, "28 exact original roles")
    for name, item in roles.items():
        need(set(item) == {"path", "bytes", "sha256", "git_blob"} and item["path"] == paths[name]
             and type(item["bytes"]) is int and 0 < item["bytes"] <= 4*1024*1024,
             "fixed role path and count")
    need(sum(x["bytes"] for x in roles.values()) == 8434328 <= INPUT_TOTAL_CAP, "exact input raw sum")
    terminal = parse(read_role(roles, "normal_terminal"))
    need(terminal["job_id"] == "1a28ff2e54b-774e-9a10" and terminal["state"] == "succeeded"
         and terminal["exit_code"] == 0 and terminal["output_complete"] is True
         and terminal["output_durable"] is True and terminal["terminal_publication_confirmed"] is True
         and not terminal["timed_out"] and not terminal["cancelled"] and not terminal["automatic_retry"],
         "original normal completed job record")
    parent = parse(read_role(roles, "parent_receipt"))
    need(parent["passed"] is True and parent["child_started"] is True
         and parent["group_absent"] is True and parent["all_admitted_originals_after_verified"] is True,
         "original parent data admission")
    models = parent["child_result"]["complete_functional_models"]
    need(parent["child_result"]["committed"] is False and models["incumbent"] == models["retained"]
         and models["incumbent"]["identity_sha256"] == FUNCTIONAL
         and models["incumbent"]["checkpoint_sha256"] == CHECKPOINT
         and models["incumbent"]["route"] == "text-initial-memory-v1",
         "latest actual HOLD retains the fixed incumbent")
    outer = parse(read_role(roles, "outer_manifest"))
    need(outer["schema"] == "hepta.neural-media.memory-generator-law-floor.parent-artifacts.v1"
         and outer["manifest_excludes_itself"] is True and len(outer["files"]) == 100,
         "original full101 manifest")
    need(outer["files"]["parent_receipt.json"] ==
         {"bytes": roles["parent_receipt"]["bytes"], "sha256": roles["parent_receipt"]["sha256"]},
         "parent original bound by manifest")
    bank = parse(read_role(roles, "bank_manifest"))
    need(bank["schema"] == "epic16-neural-media-bank-v1" and len(bank["packets"]) == 16
         and bank["model_parameters_changed"] is False, "fixed bank metadata only")
    pcm, errors, observations, targets, contexts = [], [], [], [], []
    minimum, maximum = array.array("i", [HIGH])*SAMPLES, array.array("i", [LOW])*SAMPLES
    for k, video in enumerate(TRAIN):
        check()
        packet = bank["packets"][k+8]
        need(packet["video_id"] == video and packet["split"] == "train"
             and packet["participant_id"] == video.split("_")[0] and packet["mask"] == [1]*4,
             "train-only ordered bank entry")
        target_role = roles[f"target_{k:02d}"]
        target = packet["targets"][2]
        need(target == {"name": target_role["path"][len(BANK)+1:], "bytes": target_role["bytes"],
                        "sha256": target_role["sha256"]}, "original audio target identity")
        target_words = wav_pcm(read_role(roles, f"target_{k:02d}"))
        targets.append(target_words)
        for role in (f"tree_{k:02d}", f"bundle_{k:02d}"):
            item = roles[role]
            need(outer["files"][item["path"][len(RUN)+1:]] ==
                 {"bytes": item["bytes"], "sha256": item["sha256"]}, "actual tree/bundle pin")
        tree = parse(read_role(roles, f"tree_{k:02d}"))
        bundle = read_role(roles, f"bundle_{k:02d}")
        need(tree["schema"] == "neural-media-complete-tree-payload-v1"
             and tree["source_record_schema"] == "neural-media-actual-tree-text-initial-memory-v1"
             and tree["video_id"] == video and tree["targets_sha256"] == [x["sha256"] for x in packet["targets"]]
             and tree["requested_modalities"] == [True]*4 and tree["payloads_fully_saved"] is True
             and len(tree["payloads"]) == 76 and len(tree["policy_nodes"]) == 9
             and len(tree["leaves"]) == 73 and len(tree["first_branches"]) == 8,
             "full actual fixed baseline tree")
        storage = tree["payload_storage"]
        need(storage["schema"] == "concatenated-codec-bytes.v1" and storage["count"] == 76
             and storage["deduplicated"] is False and len(storage["offsets"]) == 76
             and storage["bundle"] == {"name": f"train_baseline/tree_{k:02d}.payloads.bin",
                 "bytes": len(bundle), "sha256": sha(bundle)}, "complete non-deduplicated bundle")
        expected_modes = list(MODES)
        for branch in range(8):
            expected_modes += [MODES[branch//2]]+[m for m in MODES for unused in range(2)]
        cursor, audio_indices = 0, []

        for index, payload in enumerate(tree["payloads"]):
            need(payload["mode"] == expected_modes[index] and type(payload["bytes"]) is int
                 and 0 < payload["bytes"] <= 32768 and storage["offsets"][index] == cursor
                 and payload["decoded_valid"] is True and payload["structural_complete"] is True,
                 "all76 complete canonical payload fields")
            body = bundle[cursor:cursor+payload["bytes"]]
            need(len(body) == payload["bytes"] and sha(body) == payload["sha256"], "every original slice SHA")
            cursor += len(body)
            if payload["mode"] != "audio":
                continue
            values = wav_pcm(body)
            residual, old_sse = array.array("i"), 0
            for i, (y, t) in enumerate(zip(values, target_words)):
                need(LOW <= y <= HIGH, "old generated PCM is in the original codec range")
                e = t-y
                residual.append(e)
                old_sse += e*e
                minimum[i], maximum[i] = min(minimum[i], y), max(maximum[i], y)
            need(Fraction(*map(int, payload["quality"])) == 1-Fraction(old_sse, QUALITY_DEN),
                 "exact stored audio quality agrees with original PCM SSE")
            need(payload["feedback_f64_hex"] == feedback_hex(values), "original15-bin feedback words")
            audio_indices.append(index)
            pcm.append(values)
            errors.append(residual)
            observations.append({"context_index": k, "video_id": video, "payload_index": index,
                "old_wav_sha256": payload["sha256"], "target_wav_sha256": target["sha256"],
                "old_sse": old_sse, "feedback_f64_hex": payload["feedback_f64_hex"],
                "header_hex": body[:44].hex(), "old_bin_sums": [sum(values[a:b]) for a, b in BINS]})
        need(cursor == len(bundle) and len(audio_indices) == 19, "19audio, full bundle, no tail")
        for node in tree["policy_nodes"]:
            need(node["legal_actions"] == [0, 1, 2, 3, 4]
                 and len(node["integer_counts"]) == 5
                 and all(type(n) is int and 1 <= n <= 12 for n in node["integer_counts"])
                 and sum(node["integer_counts"]) == 16, "original complete positive D16 menu")
        root_counts = tree["policy_nodes"][0]["integer_counts"]
        template = [([0, 1, 2, 3], ["STOP"], 0, 64*root_counts[4])]
        for branch in range(8):
            a, s, first = branch//2, (-1, 1)[branch%2], 4+9*branch
            ell = tree["policy_nodes"][branch+1]["integer_counts"]
            current = [0, 1, 2, 3]
            current[a] = first
            template.append((current, [a, s, "STOP"], 1, 2*root_counts[a]*ell[4]))
            for b in range(4):
                for j, t in enumerate((-1, 1)):
                    terminal_ids = list(current)
                    terminal_ids[b] = first+1+2*b+j
                    template.append((terminal_ids, [a, s, b, t], 2, root_counts[a]*ell[b]))
        for leaf, (ids, path, depth, count) in zip(tree["leaves"], template):
            need(leaf["payload_ids"] == ids and leaf["path"] == path and leaf["depth"] == depth
                 and leaf["count"] == count and leaf["structural_complete"] is True
                 and leaf["terminal_status"] == "complete", "all73 complete original paths/counts")
        need(sum(x["count"] for x in tree["leaves"]) == 1024
             and tree["integer_total"] == 1024 and tree["failure_probability_count"] == 0,
             "complete original context law")
        contexts.append({"video_id": video, "audio_payload_indices": audio_indices,
                         "tree_sha256": roles[f"tree_{k:02d}"]["sha256"],
                         "bundle_sha256": roles[f"bundle_{k:02d}"]["sha256"],
                         "target_sha256": target["sha256"]})
    need(len(pcm) == len(errors) == len(observations) == OCCURRENCES, "all152 training occurrences")
    admission = {"schema": "train-audio-zero-bin-residual-admission.v1",
                 "source_map_git": spec["source_map_git"], "roles": READS,
                 "contexts": contexts, "accepted_checkpoint_sha256": CHECKPOINT,
                 "accepted_functional_id": FUNCTIONAL, "complete_original_paths": 584,
                 "actual_input_bytes": sum(x["bytes"] for x in roles.values()),
                 "raw_source_job_provenance_authenticated_here": False,
                 "checkpoint_rehashed_here": False, "development_payloads_read": 0,
                 "input_set_atomic_snapshot_claimed": False}
    save("ADMISSION.json", canonical(admission))
    return roles, pcm, errors, observations, targets, minimum, maximum


def select_pairs(errors, minimum, maximum, input_sha):
    global SCAN_HASH
    SCAN_HASH = hashlib.sha256(b"audio-zero-bin-scan-v1\0"+bytes.fromhex(input_sha))
    candidates, counts = [], [0, 0, 0, 0]
    REPORT["status"] = "SCANNING"
    for bin_index, (start, stop) in enumerate(BINS):
        for gap in DIFFERENCES:
            for i in range(start, stop-gap):
                check()
                j, sign, minimum_g, seen, status = i+gap, 0, 131071, 0, 0
                for error in errors:
                    g = error[i]-error[j]
                    seen += 1
                    REPORT["occurrence_checks"] += 1
                    current_sign = 1 if g > 0 else -1 if g < 0 else 0
                    minimum_g = min(minimum_g, abs(g))
                    if current_sign == 0 or (sign and current_sign != sign):
                        status = 1
                        break
                    sign = current_sign
                cap = d = score = 0
                if status == 0 and minimum_g < 2:
                    status = 2
                if status == 0:
                    need(seen == OCCURRENCES and sign in (-1, 1), "whole occurrence constraint")
                    cap = min(HIGH-maximum[i], minimum[j]-LOW) if sign == 1 else min(minimum[i]-LOW, HIGH-maximum[j])
                    d = min(MAX_D, minimum_g//2, cap)
                    if d < 1:
                        status = 3
                    else:
                        score = 2*d*(minimum_g-d)
                        need(score > 0, "strict all-occurrence pair gain")
                        candidates.append((-score, i, j, sign, d, minimum_g, cap, bin_index,
                                           REPORT["complete_pairs"]))
                counts[status] += 1
                # Hash every completed scan row. Rows are not all retained as an artifact.
                SCAN_HASH.update(struct.pack("<9q", i, j, status, sign, seen, minimum_g, cap, d, score))
                REPORT["complete_pairs"] += 1
                REPORT["eligible_pairs"] = len(candidates)
    need(REPORT["complete_pairs"] == MENU_PAIRS and REPORT["occurrence_checks"] <= MENU_PAIRS*OCCURRENCES,
         "exact fixed finite menu")
    check()
    candidates.sort()
    check()
    selected, used = [], set()
    for rank, (minus_score, i, j, sign, d, minimum_g, cap, bin_index, ordinal) in enumerate(candidates):
        check()
        if i in used or j in used:
            continue
        selected.append({"i": i, "j": j, "sign": sign, "d": d, "score": -minus_score,
                         "min_abs_G": minimum_g, "no_clip_cap": cap, "bin": bin_index,
                         "scan_ordinal": ordinal, "eligible_rank": rank})
        used.update((i, j))
        if len(selected) == MAX_SELECTED:
            break
    need(bool(selected) == bool(candidates), "only a complete empty menu reports no pair")
    REPORT.update(scan_complete=True, selected_pairs=len(selected), scan_prefix_sha256=SCAN_HASH.hexdigest())
    search = {
        "schema": "train-audio-zero-bin-residual-selection.v1",
        "status": "SELECTED_RESIDUAL_PENDING_MODEL_REALIZATION" if selected else "NO_FEASIBLE_IN_THIS_MENU",
        "complete_scan": True, "menu_pairs": MENU_PAIRS, "occurrence_count": OCCURRENCES,
        "occurrence_checks": REPORT["occurrence_checks"], "eligible_pairs": len(candidates),
        "status_counts": {"eligible": counts[0], "zero_or_mixed_sign": counts[1],
                          "uniform_magnitude_below_2": counts[2], "no_clip_cap_zero": counts[3]},
        "scan_record_hash": SCAN_HASH.hexdigest(), "scan_record_format": "little-endian 9 signed int64",
        "scan_record_columns": ["i", "j", "status", "sign", "checked_occurrences", "prefix_min_abs_G",
                                "no_clip_cap", "d", "score"],
        "scan_hash_prefix": "ASCII audio-zero-bin-scan-v1 plus NUL plus32 original input-SHA bytes",
        "scan_order": "bin ascending; differences (1,7,31,127,257,503); i ascending",
        "ranking": ["score_desc", "i_asc", "j_asc", "sign_asc"],
        "selection": "one greedy pass, at most64 coordinate-disjoint pairs; not a global matching optimum",
        "selected": selected, "normalized_pairs": [{k: p[k] for k in ("i", "j", "sign", "d")} for p in selected],
        "complete_scan_rows_saved": False, "head_weight_realization": None,
        "scientific_adoption": False, "development_used": False,
    }
    save("SEARCH.json", canonical(search))
    return selected, search


def verify_residual(selected, pcm, errors, observations, targets):
    z = array.array("h", [0])*SAMPLES
    for pair in selected:
        i, j, sign, d = (pair[k] for k in ("i", "j", "sign", "d"))
        need(i < j and z[i] == z[j] == 0 and 1 <= d <= MAX_D and sign in (-1, 1),
             "coordinate-disjoint bounded signed pair")
        z[i], z[j] = sign*d, -sign*d
    need(all(sum(z[a:b]) == 0 for a, b in BINS), "all15 residual bin sums exactly zero")
    support, norm_squared = sum(v != 0 for v in z), sum(v*v for v in z)
    need(support == 2*len(selected) <= 128 and norm_squared == 2*sum(p["d"]**2 for p in selected)
         and norm_squared <= (1 << 27), "PCM residual size, not a head-parameter norm")
    rows, gains, score_sum = [], [], sum(p["score"] for p in selected)
    for s, (values, error, observation) in enumerate(zip(pcm, errors, observations)):
        check()
        target = targets[observation["context_index"]]
        new_values, new_sse = array.array("h"), 0
        for y, delta, t in zip(values, z, target):
            value = y+delta
            need(LOW <= value <= HIGH, "edited output remains in original reachable PCM range")
            new_values.append(value)
            new_sse += (t-value)**2
        pair_gains = [2*p["d"]*(p["sign"]*(error[p["i"]]-error[p["j"]])-p["d"]) for p in selected]
        need(all(g >= p["score"] > 0 for g, p in zip(pair_gains, selected)), "each pair improves every occurrence")
        gain = observation["old_sse"]-new_sse
        need(gain == sum(pair_gains) >= score_sum and gain % 2 == 0 and (not selected or gain > 0),
             "exact additive complete even SSE gain")
        need([sum(new_values[a:b]) for a, b in BINS] == observation["old_bin_sums"]
             and feedback_hex(new_values) == observation["feedback_f64_hex"], "unchanged actual15-bin F64 feedback")
        body = bytes.fromhex(observation["header_hex"])+new_values.tobytes()
        rows.append({
            "occurrence": s, "context_index": observation["context_index"], "video_id": observation["video_id"],
            "payload_index": observation["payload_index"], "old_wav_sha256": observation["old_wav_sha256"],
            "target_wav_sha256": observation["target_wav_sha256"], "residual_wav_sha256": sha(body),
            "old_sse": observation["old_sse"], "new_sse": new_sse, "old_minus_new_sse": gain,
            "quality_before": qpair(1-Fraction(observation["old_sse"], QUALITY_DEN)),
            "quality_after": qpair(1-Fraction(new_sse, QUALITY_DEN)),
            "bin_sums_identical": True, "feedback_f64_words_identical": True,
        })
        gains.append(gain)
    need(len(rows) == OCCURRENCES, "complete152 exact SSE checks")
    minimum_gain = min(gains)
    delta = Fraction(minimum_gain, CE_DEN)
    ideal = minimum_gain*(1 << 31) > CE_DEN
    first_integer = CE_DEN//(1 << 31)+1
    result = {
        "schema": "train-audio-zero-bin-residual-exact-SSE.v1", "rows": rows,
        "selected_pair_min_gain_sum": score_sum, "D_min": minimum_gain,
        "pair_min_sum_le_D_min": score_sum <= minimum_gain, "pcm_quality_denominator": QUALITY_DEN,
        "conditional_unquantized_CE_gain_lower": qpair(delta),
        "conditional_Q32_CE_gain_lower": qpair(delta-Fraction(1, 1 << 32)),
        "ideal_zero_width_preflight": ideal, "zero_width_even_D_min_threshold": 2*((first_integer+1)//2),
        "actual_old_interval_width": None, "actual_new_interval_width": None,
        "actual_width_adjusted_sufficient_preflight": None,
        "future_sufficient_inequality": "delta > 2^-31 + old_enclosure_width + new_enclosure_width",
        "preflight_conditions": "complete fixed paths; same residual on every audio; other qualities/count law/fees unchanged",
        "future_model_and_full_tree_acceptance_still_required": True,
        "raw_history_digests_unchanged_claimed": False,
        "head_weight_realization": None, "scientific_adoption": False,
    }
    save("RESIDUAL.i16le", z.tobytes())
    save("SSE_DELTAS.json", canonical(result))
    REPORT.update(D_min=minimum_gain, selected_pair_min_gain_sum=score_sum,
                  ideal_zero_width_preflight=ideal, residual_support=support,
                  residual_pcm_norm_squared=norm_squared, exact_SSE_occurrences=len(rows),
                  exact_post_SSE_samples=OCCURRENCES*SAMPLES,
                  conditional_unquantized_CE_gain_lower=qpair(delta),
                  conditional_Q32_CE_gain_lower=qpair(delta-Fraction(1, 1 << 32)))
    return result


def main():
    global OUT_FD
    exit_code, source_raw, input_raw = 1, b"", b""
    try:
        limits()
        need(len(sys.argv) == 3 and sys.argv[0] == SOURCE, "source SHA and input SHA arguments")
        source_raw, source_version = read_fixed(SOURCE, None, sys.argv[1], 65536)
        input_raw = sys.stdin.buffer.read(INPUT_CAP+1)
        need(len(input_raw) <= INPUT_CAP and sha(input_raw) == sys.argv[2], "whole frozen stdin")
        spec = parse(input_raw)
        parent, name = OUT.rsplit("/", 1)
        parent_fd = directory(parent)
        try:
            os.mkdir(name, 0o700, dir_fd=parent_fd)
            OUT_FD = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent_fd)
        finally:
            os.close(parent_fd)
        save("source.original.py", source_raw)
        save("input.original.json", input_raw)
        roles, pcm, errors, observations, targets, minimum, maximum = admit(spec)
        selected, search = select_pairs(errors, minimum, maximum, sys.argv[2])
        verify_residual(selected, pcm, errors, observations, targets)
        for name, expected in roles.items():
            raw, version = read_fixed(expected["path"], expected["bytes"], expected["sha256"], 4*1024*1024)
            need(list(map(str, version)) == READS[name]["before_after_version"], "same input version on final full reread")
        source_after, version_after = read_fixed(SOURCE, len(source_raw), sha(source_raw), 65536)
        need(source_after == source_raw and version_after == source_version, "whole source unchanged")
        REPORT.update(complete=True, status=search["status"], postread_complete=True,
                      exact_original_input_files=28, exact_original_input_bytes=8434328,
                      source_sha256=sha(source_raw), input_sha256=sha(input_raw),
                      generated_pcm_bounds=[LOW, HIGH], raw_targets_may_include_minus32768=True,
                      old_accepted_checkpoint_sha256=CHECKPOINT, old_accepted_functional_id=FUNCTIONAL,
                      accepted_state_changed=False, actual_old_interval_width=None,
                      actual_new_interval_width=None, actual_width_adjusted_sufficient_preflight=None)
        exit_code = 0
    except BaseException as error:
        REPORT.update(complete=False,
                      status="UNKNOWN_BUDGET" if isinstance(error, BudgetExceeded) else "FAILED_INPUT_OR_INVARIANT",
                      failure={"type": type(error).__name__, "message": str(error)[:2048]})
        exit_code = 2 if isinstance(error, BudgetExceeded) else 1
    finally:
        REPORT.update(cpu_seconds=time.process_time()-CPU, wall_seconds=time.monotonic()-WALL,
                      peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                      scan_prefix_sha256=SCAN_HASH.hexdigest() if SCAN_HASH is not None else None,
                      completed_artifacts=dict(WRITTEN),
                      incomplete_disk_files_may_exist_on_failure=True,
                      complete_scan_rows_saved=False, accepted_state_changed=False)
        try:
            if OUT_FD is not None:
                result_pin = save("RESULT.json", canonical(REPORT), publication=True)
                if REPORT["complete"]:
                    need(set(os.listdir(OUT_FD)) == set(WRITTEN), "exact completed output namespace")
                manifest = {"schema": "train-audio-zero-bin-residual-artifacts.v1",
                            "complete": REPORT["complete"], "files": dict(WRITTEN),
                            "manifest_excludes_itself": True, "scientific_adoption": False}
                manifest_pin = save("ARTIFACT_MANIFEST.json", canonical(manifest), publication=True)
                if REPORT["complete"]:
                    need(set(WRITTEN) == set(CAPS) and len(WRITTEN) == 8
                         and set(os.listdir(OUT_FD)) == set(WRITTEN), "all8 complete output files")
                print(json.dumps({"complete": REPORT["complete"], "status": REPORT["status"],
                                  "result": result_pin, "manifest": manifest_pin,
                                  "scientific_adoption": False}, sort_keys=True, separators=(",", ":")), flush=True)
            else:
                print(json.dumps({"complete": False, "status": REPORT["status"],
                                  "failure": REPORT.get("failure"), "scientific_adoption": False},
                                 sort_keys=True, separators=(",", ":")), flush=True)
        except BaseException as publication_error:
            exit_code = 2
            print(json.dumps({"complete": False, "publication_error": str(publication_error)[:1024],
                              "scientific_adoption": False}, separators=(",", ":")), flush=True)
        if OUT_FD is not None:
            os.close(OUT_FD)
        signal.alarm(0)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
