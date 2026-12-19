"""One fixed train-only linear diagnostic; no training, eval, or encoder forward."""
import argparse
import array
import copy
import hashlib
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
import traceback
import types

START = time.monotonic()
WORK_END = START + 50
PUBLISH_END = START + 58
BASE = Path("/home/qian-qi/HeptaRuntimeTasks")
SELF = BASE / "ndu-three-root-linear-diagnostic-20261218-v1.py"
TASK = BASE / "ndu-three-root-linear-diagnostic-20261218-v1"
OUT = TASK / "run_01"
TRAIN = BASE / "ndu-neural-media-three-root-inequality-20261218-v1"
BANK = BASE / "ndu-epic16-natural-bank-assembly-20261218-v11/bank_01"
PYTHON = BASE / "ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python"
LOCK = BASE / "ndu-encoder-science-restore-missing-20261218-v3/evidence/runtime_lock.json"
INPUT_CAP, READ_CAP, OUTPUT_CAP = 262144, 16*1024*1024, 8*1024*1024
FILE_CAP, RESULT_CAP, FILES_CAP = 4*1024*1024, 262144, 48
ROLE_PATHS = {
    "run_plan": TRAIN / "RUN_BOUND.json",
    "parent": TRAIN / "run_01/parent_receipt.json",
    "manifest": TRAIN / "run_01/ARTIFACT_MANIFEST.json",
    "verification": TRAIN / "run_01/calculation/verification.json",
    "proposal": TRAIN / "run_01/calculation/joint_gated/round_01/proposal.json",
    "decision": TRAIN / "run_01/calculation/joint_gated/round_01/decision.json",
    "initial_checkpoint": TRAIN / "run_01/calculation/checkpoints/initial.f32le",
    "soft_checkpoint": TRAIN / "run_01/calculation/checkpoints/joint_gated_proposal_01.f32le",
    "model": TRAIN / "sources/neural_media_model.py",
    "codec": TRAIN / "sources/neural_media_codecs.py",
    "bank_manifest": BANK / "BANK_MANIFEST.json",
    "runtime_lock": LOCK,
    "python": PYTHON,
}
TRAIN_IDS = ("P06_02", "P09_01", "P14_03", "P08_25",
             "P15_11", "P16_02", "P12_05", "P22_105")
TEXT_LENGTHS = (10, 14, 13, 9, 24, 21, 13, 11)
OBSERVED, COMPLETE, RESERVED, READ_BYTES = {}, {}, {}, 0
R = {
    "schema": "hepta.three-root-linear-diagnostic.result.v1",
    "complete": False, "training_steps": 0, "encoder_forwards": 0,
    "evaluation_payload_files_read": 0, "tree_evaluations": 0,
    "model_checkpoint_committed": False, "original_result_modified": False,
    "automatic_retries": 0, "reconstruction_calls": 0,
    "historical_trial_words_saved_by_original_run": False,
    "reconstructed_trial_matches_original_commitments": False,
    "source_run_success_authenticated_here": False,
    "whole_input_set_atomic_snapshot_claimed": False,
    "rank_or_condition_proves_inequality_infeasibility": False,
    "external_H_memory_max_requested": 1073741824,
    "cgroup_memory_limit_revalidated_inside_this_script": False,
    "f64_dot_products_are_exact_real_arithmetic": False,
}
TORCH = None
MODEL = None
CODEC = None


def need(ok, message):
    if not ok:
        raise ValueError(message)


def check(publishing=False):
    if time.monotonic() >= (PUBLISH_END if publishing else WORK_END):
        raise TimeoutError("fixed diagnostic publication deadline" if publishing
                           else "fixed shared diagnostic work deadline")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False)+"\n").encode("utf-8")


def parse(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, "duplicate JSON member")
            result[key] = value
        return result
    def bad_constant(value):
        raise ValueError("nonfinite JSON constant "+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad_constant)


def fingerprint(s):
    return [str(s.st_dev), str(s.st_ino), s.st_size, str(s.st_mtime_ns),
            str(s.st_ctime_ns), s.st_mode, s.st_nlink]


def read_exact(path, pin, cap=FILE_CAP, *, retain=True, recheck=False):
    global READ_BYTES
    check()
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical input path")
    need(type(pin) is dict and set(pin) <= {"bytes", "sha256", "git_blob"}
         and {"bytes", "sha256"} <= set(pin), "complete external byte identity")
    need(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= cap
         and type(pin["sha256"]) is str and len(pin["sha256"]) == 64
         and all(x in "0123456789abcdef" for x in pin["sha256"]), "identity bound")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_size == pin["bytes"], "ordinary single-link exact input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    h, blocks, size = hashlib.sha256(), [], 0
    try:
        need(fingerprint(os.fstat(fd)) == fingerprint(before), "input open version")
        while True:
            check()
            block = os.read(fd, 65536)
            if not block:
                break
            size += len(block)
            need(size <= pin["bytes"], "input grew")
            h.update(block)
            if retain:
                blocks.append(block)
        need(fingerprint(os.fstat(fd)) == fingerprint(before)
             == fingerprint(path.lstat()), "stable per-file input version")
    finally:
        os.close(fd)
    need(size == pin["bytes"] and h.hexdigest() == pin["sha256"], "complete input SHA")
    if "git_blob" in pin:
        need(retain, "Git identity requires retained raw bytes")
        raw = b"".join(blocks)
        need(hashlib.sha1(b"blob "+str(size).encode()+b"\0"+raw).hexdigest()
             == pin["git_blob"], "complete Git blob identity")
    key = str(path)
    current = {"identity": dict(pin), "version": fingerprint(before)}
    if recheck:
        need(OBSERVED.get(key) == current, "postcheck same input identity/version")
    else:
        need(key not in OBSERVED, "one planned initial read per path")
        READ_BYTES += size
        need(READ_BYTES <= READ_CAP, "aggregate unique input byte cap")
        OBSERVED[key] = current
    return b"".join(blocks) if retain else None


def save(name, raw, cap=FILE_CAP, *, publishing=False):
    check(publishing)
    need(type(name) is str and "/" not in name and name not in RESERVED
         and name not in ("", ".", ".."), "fresh flat evidence name")
    need(type(raw) is bytes and len(raw) <= min(cap, FILE_CAP), "evidence single-file cap")
    allowance = OUTPUT_CAP if name == "RESULT.json" else OUTPUT_CAP-RESULT_CAP
    need(sum(RESERVED.values())+len(raw) <= allowance
         and len(RESERVED) < FILES_CAP, "total evidence reserve/count")
    RESERVED[name] = len(raw)
    path = OUT / name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        at = 0
        while at < len(raw):
            check(publishing)
            written = os.write(fd, raw[at:at+65536])
            need(written > 0, "evidence write progress")
            at += written
        os.fsync(fd)
    finally:
        os.close(fd)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and before.st_size == len(raw), "evidence final identity")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    h, size = hashlib.sha256(), 0
    try:
        need(fingerprint(os.fstat(fd)) == fingerprint(before), "readback open identity")
        while True:
            check(publishing)
            block = os.read(fd, 65536)
            if not block:
                break
            size += len(block)
            h.update(block)
        need(fingerprint(os.fstat(fd)) == fingerprint(before)
             == fingerprint(path.lstat()), "readback stable evidence")
    finally:
        os.close(fd)
    need(size == len(raw) and h.hexdigest() == digest(raw), "whole independent output readback")
    COMPLETE[name] = {"bytes": size, "sha256": h.hexdigest(), "version": fingerprint(before)}
    return dict(COMPLETE[name])


def word64(value):
    need(math.isfinite(float(value)), "finite F64 diagnostic scalar")
    return struct.pack(">d", float(value)).hex()


def tensor_bytes(value, kind):
    value = value.detach().contiguous().view(-1)
    dtype = TORCH.float32 if kind == "f" else TORCH.float64
    need(value.dtype == dtype and value.device.type == "cpu"
         and bool(TORCH.isfinite(value).all()), "finite tensor export")
    data = array.array(kind, value.tolist())
    need(data.itemsize == (4 if kind == "f" else 8), "IEEE word width")
    if sys.byteorder != "little":
        data.byteswap()
    return data.tobytes()


def tighten(which, soft, hard):
    old = resource.getrlimit(which)
    finite = lambda x, cap: cap if x == resource.RLIM_INFINITY else min(x, cap)
    new_hard = finite(old[1], hard)
    new_soft = min(finite(old[0], soft), new_hard)
    resource.setrlimit(which, (new_soft, new_hard))
    return {"before": list(old), "after": list(resource.getrlimit(which))}


def deadline_signal(_number, _frame):
    raise TimeoutError("diagnostic absolute publication alarm")


def load_model(raw):
    need(len(raw) == 4*MODEL.PARAMETERS == 3308492, "fixed whole checkpoint bytes")
    model, offset = MODEL.NeuralMedia(static=False), 0
    for name, shape in MODEL.SHAPES:
        check()
        count = math.prod(shape)
        block = raw[offset:offset+4*count]
        need(len(block) == 4*count, "complete parameter slice")
        values = struct.unpack("<"+str(count)+"f", block)
        need(all(math.isfinite(x) and abs(x) <= 4 for x in values), "finite boxed checkpoint")
        model.weights[name].copy_(TORCH.tensor(values, dtype=TORCH.float32, device="cpu").reshape(shape))
        model.weights[name].requires_grad_(False)
        need(MODEL.tensor_words(model.weights[name]) == block, "loaded exact checkpoint words")
        offset += len(block)
    need(offset == len(raw), "complete checkpoint layout")
    return model


def combined_text(model):
    return TORCH.cat((model.weights["head0_w"].reshape(64, 257, 16),
                      model.weights["head0_b"].reshape(64, 257, 1)), dim=2)


def make_views(model, packets):
    roots, views, zrows = [], [], []
    for index, packet in enumerate(packets):
        check()
        h = model.initial(packet["embedding"], packet["mask"]).detach()
        need(tuple(h.shape) == (16,) and bool(TORCH.isfinite(h).all()), "finite public root")
        roots.append(h)
        delta = h.new_tensor([(2*i-15)/240 for i in range(16)])
        for sigma in (0, -1, 1):
            private = h if sigma == 0 else TORCH.tanh(h+sigma*delta)
            need(bool(TORCH.isfinite(private).all()), "finite private root feature")
            views.append((index, sigma, h, private.detach()))
            zrows.append(TORCH.cat((private, private.new_ones(1))))
    return TORCH.stack(roots), views, TORCH.stack(zrows)


def target_table(targets):
    groups = []
    for position in range(25):
        for view in range(24):
            target = targets[view//3]
            if position <= len(target):
                token = target[position] if position < len(target) else 256
                allowed = CODEC.utf8_allowed(position, (0, 0, 0))
                need(token in allowed, "fixed ASCII target legal prefix")
                groups.append((position, view, token, tuple(x for x in allowed if x != token)))
    need(len(groups) == 369 and sum(len(x[3]) for x in groups) == 66027,
         "unchanged complete target-prefix constraints")
    return groups


def actual_probe(model, views, targets):
    rows, prefixes, all_passed = [], [], True
    for view_index, (packet, sigma, h, _private) in enumerate(views):
        check()
        logits = model.head(h, 0, sigma)
        need(tuple(logits.shape) == (64, 257) and logits.dtype == TORCH.float32
             and bool(TORCH.isfinite(logits).all()), "whole finite F32 head")
        raw = MODEL.tensor_words(logits)
        words = struct.unpack("<16448I", raw)
        target, minimum = targets[packet], None
        for position, token in enumerate((*target, 256)):
            allowed = CODEC.utf8_allowed(position, (0, 0, 0))
            own = MODEL.f32_units(words[257*position+token])
            highest = max(MODEL.f32_units(words[257*position+j])
                          for j in allowed if j != token)
            gap = own-highest
            minimum = gap if minimum is None else min(minimum, gap)
        tokens = CODEC.utf8_tokens(row.tolist() for row in logits)
        payload = CODEC.emit(0, tokens)
        decoded = CODEC.decode(0, payload)
        need(CODEC.output_complete(0, decoded), "actual complete UTF-8 decoding")
        rows.append([view_index, digest(raw), payload.hex(), digest(payload),
                     str(minimum), payload == target])
        prefixes.append(logits[:25].detach().clone())
        all_passed = all_passed and minimum >= (1 << 141) and payload == target
    return rows, TORCH.stack(prefixes), all_passed


def svd_report(z, groups):
    records = []
    for position in [-1]+list(range(25)):
        check()
        active = list(range(24)) if position < 0 else [v for p, v, _t, _a in groups if p == position]
        matrix = z[active].double()
        singular = TORCH.linalg.svdvals(matrix)
        values = [float(x) for x in singular]
        need(values and all(math.isfinite(x) and x >= 0 for x in values), "finite singular values")
        threshold = max(matrix.shape)*(2.0**-52)*values[0]
        rank = sum(x > threshold for x in values)
        ratio = values[0]/values[-1] if values[-1] > 0 else None
        records.append({"position": position, "active_views": active, "shape": list(matrix.shape),
                        "singular_values_f64_bits": [word64(x) for x in values],
                        "threshold_f64_bits": word64(threshold), "numerical_rank": rank,
                        "condition_f64_bits": word64(ratio) if ratio is not None and math.isfinite(ratio) else None,
                        "condition_finite": ratio is not None and math.isfinite(ratio)})
    return records


def f64_prefix(parameters, z):
    values = []
    for row in z:
        check()
        values.append(TORCH.mv(parameters.reshape(25*257, 17), row.double()).reshape(25, 257))
    result = TORCH.stack(values)
    need(result.dtype == TORCH.float64 and bool(TORCH.isfinite(result).all()), "finite F64 dot diagnostics")
    return result


def prefix_decodes(logits, targets):
    rows = []
    for view, matrix in enumerate(logits):
        check()
        state, payload, ended = (0, 0, 0), bytearray(), False
        for position, tensor_row in enumerate(matrix):
            values = [float(x) for x in tensor_row]
            need(len(values) == 257 and all(math.isfinite(x) for x in values), "finite prefix logits")
            allowed = CODEC.utf8_allowed(position, state)
            token = min(allowed, key=lambda j: (-values[j], j))
            if token == 256:
                ended = True
                break
            payload.append(token)
            state = CODEC.utf8_step(state, token)
        rows.append({"view": view, "eos_within_exported_25_slots": ended,
                     "payload_or_unfinished_prefix_hex": payload.hex(),
                     "target_equal": ended and bytes(payload) == targets[view//3]})
    return rows


def compare_precision(generated_logits, cast_logits, actual_logits, groups):
    rows = []
    actual_words = struct.unpack("<"+str(actual_logits.numel())+"I", tensor_bytes(actual_logits, "f"))
    for position, view, token, others in groups:
        check()
        a, b = generated_logits[view, position], cast_logits[view, position]
        ag = [float(x) for x in a]
        bg = [float(x) for x in b]
        ai = max(others, key=lambda j: (ag[j], -j))
        bi = max(others, key=lambda j: (bg[j], -j))
        offset = (view*25+position)*257
        integers = [MODEL.f32_units(x) for x in actual_words[offset:offset+257]]
        ci = max(others, key=lambda j: (integers[j], -j))
        gap = integers[token]-integers[ci]
        parameter_effect = max(abs(ag[j]-bg[j]) for j in range(257))
        arithmetic_effect = max(abs(bg[j]-float(actual_logits[view, position, j])) for j in range(257))
        rows.append([position, view, token, ai, word64(ag[token]-ag[ai]),
                     bi, word64(bg[token]-bg[bi]), ci, str(gap),
                     word64(parameter_effect), word64(arithmetic_effect)])
    return {"columns": ["position", "view", "target", "generated_f64_rival", "generated_gap_f64_bits",
                        "cast_parameters_f64_rival", "cast_gap_f64_bits", "actual_f32_rival",
                        "actual_gap_integer_units_2pow_minus149", "max_parameter_cast_effect_f64_bits",
                        "max_f64_dot_to_actual_f32_effect_f64_bits"],
            "rows": rows, "f64_gap_is_a_point_diagnostic_not_rigorous_real_enclosure": True,
            "f32_margin_threshold_integer_units": str(1 << 141)}


def admit(plan):
    need(set(plan) == {"schema", "task_root", "output_root", "source_run", "files",
                      "train_packets", "settings"}, "exact diagnostic input keys")
    need(plan["schema"] == "hepta.three-root-linear-diagnostic.input.v1"
         and plan["task_root"] == str(TASK) and plan["output_root"] == str(OUT),
         "new fixed diagnostic paths")
    need(plan["source_run"] == {"job_id": "1a28de0c911-774e-83f3",
                               "arm": "joint_gated", "round": 1,
                               "normal_H_provenance_owner": "ROOT"},
         "one historical proposal only")
    need(plan["settings"] == {
        "views": [0, -1, 1], "slots": 25, "gamma": "1/256",
        "radius": "8", "reconstruction_calls": 1, "sweeps": 64,
        "solver_cpu_seconds": 4, "solver_wall_seconds": 8,
        "whole_seconds": 60, "work_seconds": 50, "publication_seconds": 58,
        "cpu_soft_seconds": 55, "cpu_hard_seconds": 56,
        "memory_max_bytes": 1073741824, "output_bytes": OUTPUT_CAP},
         "unchanged reconstruction and finite diagnostic budget")
    need(set(plan["files"]) == set(ROLE_PATHS), "exact original role set")
    raw = {}
    for role, path in ROLE_PATHS.items():
        entry = plan["files"][role]
        need(set(entry) == {"path", "identity"} and entry["path"] == str(path), "fixed role path")
        raw[role] = read_exact(path, entry["identity"], 8*1024*1024 if role == "python" else FILE_CAP,
                               retain=role != "python")
    run, parent, manifest, verification, proposal, decision, bank = (
        parse(raw[k]) for k in ("run_plan", "parent", "manifest", "verification",
                                "proposal", "decision", "bank_manifest"))
    need(parent["passed"] is True and parent["child_started"] is True
         and parent["group_absent"] is True and parent["child_result"]["child_files"] == 485,
         "source parent reports complete original run")
    need(parent["plan_identity"] == {"bytes": len(raw["run_plan"]), "sha256": digest(raw["run_plan"])}
         and parent["child_result"]["verification"]
         == {"bytes": len(raw["verification"]), "sha256": digest(raw["verification"])},
         "parent-plan-verification linkage")
    for role in ("proposal", "decision", "verification", "initial_checkpoint", "soft_checkpoint"):
        relative = str(ROLE_PATHS[role].relative_to(TRAIN / "run_01"))
        need(manifest["files"][relative]
             == {"bytes": len(raw[role]), "sha256": digest(raw[role])}, "actual manifest role linkage")
    need(decision == next(x for x in verification["rounds"] if x["arm"] == "joint_gated" and x["round"] == 1),
         "complete decision equals verification")
    need(proposal["old_checkpoint_sha256"] == digest(raw["initial_checkpoint"])
         == decision["old_checkpoint_sha256"]
         and proposal["candidate_checkpoint_sha256"] == digest(raw["soft_checkpoint"])
         == decision["proposed_checkpoint_sha256"], "full checkpoint lineage")
    repair = proposal["root_text_repair"]
    need(repair["applied"] is False
         and repair["rejection"] == "actual F32 legal margin or decoded target mismatch"
         and repair["solver_stop"] == "completed_fixed_sweeps"
         and repair["fallback"] == "unchanged soft candidate", "saved proposed model is soft fallback")
    need(digest(raw["model"]) == "739e5586cc18e4747626c7cb633cfc8bc723a3d8440392215d7af8ce6ecbb288"
         and digest(raw["codec"]) == "628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36",
         "unchanged exact model and codec")
    need(run["bank_root"] == str(BANK)
         and run["bank_manifest"] == {"bytes": len(raw["bank_manifest"]), "sha256": digest(raw["bank_manifest"])}
         and run["runtime_lock"]["identity"] == {"bytes": len(raw["runtime_lock"]), "sha256": digest(raw["runtime_lock"])}
         and run["python"]["path"] == str(PYTHON), "bank/runtime source linkage")
    need(bank["schema"] == "epic16-neural-media-bank-v1" and len(bank["packets"]) == 16
         and bank["model_parameters_changed"] is False, "frozen original bank metadata")
    need(len(plan["train_packets"]) == 8, "exact eight train payload selections")
    payloads, bank_binary, input_rows = [], bytearray(), []
    for i, entry in enumerate(plan["train_packets"]):
        record = bank["packets"][i+8]
        need(set(entry) == {"bank_index", "video_id", "embedding", "text_target"}
             and entry["bank_index"] == i+8 and entry["video_id"] == TRAIN_IDS[i]
             and entry["embedding"] == record["embedding"]
             and entry["text_target"] == record["targets"][0]
             and record["video_id"] == TRAIN_IDS[i] and record["split"] == "train"
             and record["participant_id"] == TRAIN_IDS[i].split("_")[0]
             and record["mask"] == [1, 1, 1, 1], "manifest-selected train only")
        e, t = entry["embedding"], entry["text_target"]
        need(e["name"] == f"packets/{i+8:02d}/unit4x768.f32le"
             and t["name"] == f"packets/{i+8:02d}/targets.text.txt", "fixed train filenames")
        emb = read_exact(BANK/e["name"], {"bytes": e["bytes"], "sha256": e["sha256"]}, 12288)
        target = read_exact(BANK/t["name"], {"bytes": t["bytes"], "sha256": t["sha256"]}, 24)
        need(len(emb) == 12288 and len(target) == TEXT_LENGTHS[i]
             and all(x < 128 for x in target), "original train shapes")
        values = struct.unpack("<3072f", emb)
        need(all(math.isfinite(x) for x in values), "finite original embedding words")
        need([r["modality"] for r in record["encoder_rows"]] == ["text", "image", "audio", "video"],
             "same four-vector ordering")
        for mode in range(4):
            block = emb[3072*mode:3072*(mode+1)]
            need(digest(block) == record["encoder_rows"][mode]["unit_f32_sha256"]
                 and abs(sum(x*x for x in values[768*mode:768*(mode+1)])-1) <= 1e-4,
                 "original unit-vector identity")
        offset = len(bank_binary)
        bank_binary.extend(emb)
        bank_binary.extend(target)
        input_rows.append({"bank_index": i+8, "video_id": TRAIN_IDS[i], "embedding": dict(e),
                           "text_target": dict(t), "embedding_offset": offset,
                           "target_offset": offset+12288, "target_hex": target.hex()})
        payloads.append((values, target))
    for role in ("run_plan", "parent", "manifest", "verification", "proposal", "decision",
                 "bank_manifest", "runtime_lock", "model", "codec"):
        save(role+".original", raw[role])
    save("train_bank_inputs.bin", bytes(bank_binary), 128*1024)
    save("train_inputs.json", encode(input_rows), 16384)
    R["original_source_run"] = dict(plan["source_run"])
    R["historical_rejection"] = repair["rejection"]
    R["original_checkpoint_identities"] = {k: dict(plan["files"][k]["identity"])
                                           for k in ("initial_checkpoint", "soft_checkpoint")}
    return raw, repair, payloads


def compute(raw, repair, payloads):
    global TORCH, MODEL, CODEC
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["HF_HUB_OFFLINE"] = "1"
    import torch
    TORCH = torch
    need(torch.__version__ == "2.14.1+cpu" and sys.version_info[:3] == (3, 12, 3),
         "unchanged actual CPU/Python environment")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    need(torch.get_default_dtype() == torch.float32, "default original F32 dtype")
    for name, role in (("neural_media_codecs", "codec"), ("neural_media_model", "model")):
        module = types.ModuleType(name)
        module.__file__ = str(ROLE_PATHS[role])
        sys.modules[name] = module
        exec(compile(raw[role], module.__file__, "exec"), module.__dict__)
    CODEC, MODEL = sys.modules["neural_media_codecs"], sys.modules["neural_media_model"]
    need(MODEL.PARAMETERS == 827123 and MODEL.TEXT_SWEEPS == 64
         and MODEL.TEXT_SOLVER_CPU_SECONDS == 4 and MODEL.TEXT_SOLVER_WALL_SECONDS == 8
         and MODEL.TEXT_MARGIN == 1/256 and MODEL.TEXT_EDIT_RADIUS == 8
         and MODEL.TEXT_GENERATION_MARGIN == 1/128 and MODEL.TEXT_GENERATION_RADIUS == 8191/1024,
         "frozen method constants")
    packets = [{"video_id": TRAIN_IDS[i], "split": "train",
                "embedding": torch.tensor(values, dtype=torch.float32, device="cpu").reshape(4, 768),
                "mask": torch.ones(4, dtype=torch.float32, device="cpu")}
               for i, (values, _target) in enumerate(payloads)]
    targets = [target for _values, target in payloads]
    with torch.no_grad():
        initial, soft = load_model(raw["initial_checkpoint"]), load_model(raw["soft_checkpoint"])
        h_old, old_views, z_old = make_views(initial, packets)
        h_soft, soft_views, z_soft = make_views(soft, packets)
        R["initial_calls"] = 16
        R["private_feature_views_constructed"] = 48
        roots = [[p["video_id"], digest(MODEL.tensor_words(h_soft[i])), digest(targets[i]), len(targets[i])]
                 for i, p in enumerate(packets)]
        view_commitments = [[i, s, digest(MODEL.tensor_words(v))] for i, s, _h, v in soft_views]
        need(roots == repair["roots"] and view_commitments == repair["views"], "historical full feature commitments")
        old_parameters, soft_parameters = combined_text(initial), combined_text(soft)
        need(digest(MODEL.tensor_words(soft_parameters)) == repair["soft_text_parameter_sha256"], "historical soft text words")
        for label, h, z, parameters in (("initial", h_old, z_old, old_parameters), ("soft", h_soft, z_soft, soft_parameters)):
            save(label+"_public_roots.f32le", tensor_bytes(h, "f"), 512)
            save(label+"_features_Z.f32le", tensor_bytes(z, "f"), 1632)
            save(label+"_head25_parameters.f32le", tensor_bytes(parameters[:25], "f"), 436900)
        groups = target_table(targets)
        constraints = {"order": "position, packet, innovation (0,-1,+1)",
                       "groups_columns": ["position", "view", "target_token"],
                       "groups": [[p, v, t] for p, v, t, _a in groups],
                       "legal_first": list(CODEC.utf8_allowed(0, (0, 0, 0))),
                       "legal_other": list(CODEC.utf8_allowed(1, (0, 0, 0))),
                       "competitors_exclude_target": True, "competitor_count": 66027}
        save("constraints.json", encode(constraints), 16384)
        old_probe, old_logits, _ = actual_probe(initial, old_views, targets)
        soft_probe, soft_logits, _ = actual_probe(soft, soft_views, targets)
        need(soft_probe == repair["before"], "24 complete historical before head/byte/margin rows")
        R["actual_f32_head_calls"] = 48
        R["actual_byte_decodes"] = 48
        save("initial_logits25.f32le", tensor_bytes(old_logits, "f"), 616800)
        save("soft_logits25.f32le", tensor_bytes(soft_logits, "f"), 616800)
        geometry = {"rank_threshold": "max(rows,columns) * 2^-52 * largest singular value",
                    "rank_is_numerical_not_exact": True,
                    "inequality_infeasibility_inferred_from_row_rank": False,
                    "initial": svd_report(z_old, groups), "soft": svd_report(z_soft, groups)}
        save("geometry.json", encode(geometry), 65536)
        R["svd_calls"] = 52
        info = {}
        R["reconstruction_calls"] = 1
        generated = MODEL.sparse_text_candidate(soft_parameters[:25], soft_views, targets, info, check)
        R["reconstruction_observations"] = info
        save("reconstruction.json", encode(info), 16384)
        need(generated is not None, "one reconstruction did not complete: "+info.get("solver_stop", "unknown"))
        save("generated_head25_parameters.f64le", tensor_bytes(generated, "d"), 873800)
        tentative = soft_parameters.clone()
        tentative[:25] = generated.to(torch.float32)
        save("reconstructed_trial_head25_parameters.f32le", tensor_bytes(tentative[:25], "f"), 436900)
        trial_sha = digest(MODEL.tensor_words(tentative))
        R["reconstructed_combined_text_sha256"] = trial_sha
        need(trial_sha == repair["trial_text_parameter_sha256"], "reconstruction differs from historical full text commitment")
        for key in ("sweeps_completed", "groups_visited", "constraints_scanned", "halfspace_updates",
                    "box_projection_calls", "ball_checks", "ball_rescales", "solver_stop",
                    "solver_slots", "generation_edit_norm_f64_bits"):
            need(info[key] == repair[key], "reconstructed solver observation mismatch: "+key)
        need(torch.equal(tentative[25:], soft_parameters[25:])
             and bool(torch.isfinite(tentative).all()) and float(tentative.abs().max()) <= 4,
             "actual finite box and unchanged tail")
        squared, count = 0, 0
        for left, right in zip(struct.iter_unpack("<I", MODEL.tensor_words(soft_parameters[:25])),
                               struct.iter_unpack("<I", MODEL.tensor_words(tentative[:25]))):
            if count % 4096 == 0:
                check()
            difference = MODEL.f32_units(left[0])-MODEL.f32_units(right[0])
            squared += difference*difference
            count += 1
        need(count == 109225 and squared <= (64 << 298)
             and str(squared) == repair["edit_squared_integer_units_2pow_minus298"], "exact historical actual F32 norm")
        trial = copy.deepcopy(soft)
        trial.weights["head0_w"].copy_(tentative[:, :, :16].reshape(16448, 16))
        trial.weights["head0_b"].copy_(tentative[:, :, 16].reshape(16448))
        need(all(MODEL.tensor_words(trial.weights[name]) == MODEL.tensor_words(soft.weights[name])
                 for name, _shape in MODEL.SHAPES if name not in ("head0_w", "head0_b")),
             "unchanged non-text model parameters")
        after, trial_logits, actual_passed = actual_probe(trial, soft_views, targets)
        need(after == repair["after"], "24 complete historical after head/byte/margin rows")
        R["actual_f32_head_calls"] = 72
        R["actual_byte_decodes"] = 72
        R["reconstructed_trial_matches_original_commitments"] = True
        R["historical_f64_generator_words_authenticated"] = False
        R["actual_reconstructed_trial_margin_passed"] = actual_passed
        R["actual_reconstructed_f32_edit_squared_units_2pow_minus298"] = str(squared)
        save("reconstructed_trial_logits25.f32le", tensor_bytes(trial_logits, "f"), 616800)
        generated_logits = f64_prefix(generated, z_soft)
        cast_logits = f64_prefix(tentative[:25].double(), z_soft)
        R["f64_matrix_vector_calls"] = 48
        save("generated_logits25.f64le", tensor_bytes(generated_logits, "d"), 1233600)
        save("cast_parameters_logits25.f64le", tensor_bytes(cast_logits, "d"), 1233600)
        precision = compare_precision(generated_logits, cast_logits, trial_logits, groups)
        precision["generated_prefix_decodes"] = prefix_decodes(generated_logits, targets)
        precision["cast_parameters_prefix_decodes"] = prefix_decodes(cast_logits, targets)
        save("precision.json", encode(precision), 262144)
        save("actual_probes.json", encode({"columns": repair["probe_columns"], "initial": old_probe,
                                         "soft": soft_probe, "reconstructed_trial": after,
                                         "prefix_logits_contain_first_25_slots_only": True,
                                         "complete_64x257_head_hashes_are_retained_in_rows": True}), 65536)
    R["torch_version"] = torch.__version__
    R["torch_threads"] = torch.get_num_threads()
    R["initialization_rng_calls"] = 0
    R["autograd_or_training_loss_calls"] = 0
    R["original_generator_invoked_once"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    created, code = False, 1
    try:
        need(sys.platform == "linux" and Path(__file__) == SELF
             and Path(sys.executable).resolve(strict=True) == PYTHON,
             "fixed Linux source/interpreter")
        affinity = sorted(os.sched_getaffinity(0))
        need(affinity, "nonempty inherited affinity")
        os.sched_setaffinity(0, {affinity[0]})
        R["affinity_before"] = affinity
        R["affinity_after"] = sorted(os.sched_getaffinity(0))
        R["nice"] = os.getpriority(os.PRIO_PROCESS, 0)
        R["rlimits"] = {"cpu": tighten(resource.RLIMIT_CPU, 55, 56),
                        "file": tighten(resource.RLIMIT_FSIZE, FILE_CAP, FILE_CAP),
                        "core": tighten(resource.RLIMIT_CORE, 0, 0),
                        "address_space_unchanged": list(resource.getrlimit(resource.RLIMIT_AS))}
        signal.signal(signal.SIGALRM, deadline_signal)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, WORK_END-time.monotonic()))
        own = read_exact(SELF, {"bytes": SELF.lstat().st_size,
                               "sha256": args.source_sha256}, 65536)
        raw_input = sys.stdin.buffer.read(INPUT_CAP+1)
        need(len(raw_input) <= INPUT_CAP and digest(raw_input) == args.input_sha256,
             "complete externally frozen stdin")
        plan = parse(raw_input)
        need(BASE.resolve(strict=True) == BASE and TASK.resolve() == TASK
             and OUT.resolve() == OUT and TASK.parent == BASE and OUT.parent == TASK,
             "independent canonical output ancestry")
        TASK.mkdir(exist_ok=True)
        OUT.mkdir(exist_ok=False)
        created = True
        save("diagnostic_source.original.py", own, 65536)
        save("input.original.json", raw_input, INPUT_CAP)
        raw, repair, payloads = admit(plan)
        compute(raw, repair, payloads)
        for path, observed in list(OBSERVED.items()):
            pin = observed["identity"]
            read_exact(Path(path), pin, max(FILE_CAP, pin["bytes"]),
                       retain="git_blob" in pin, recheck=True)
        R["all_original_inputs_postchecked"] = True
        R["input_unique_complete_bytes"] = READ_BYTES
        R["input_postcheck_bytes"] = sum(x["identity"]["bytes"] for x in OBSERVED.values())
        R["input_observations"] = OBSERVED
        check()
        R["complete"] = True
        code = 0
    except BaseException as error:
        R["failure"] = {"type": type(error).__name__, "message": str(error)[:2000],
                        "traceback": traceback.format_exc()[-4000:]}
        R["complete"] = False
    finally:
        signal.setitimer(signal.ITIMER_REAL, max(0.001, PUBLISH_END-time.monotonic()))
        try:
            if created:
                check(True)
                actual = {}
                for path in OUT.iterdir():
                    check(True)
                    s = path.lstat()
                    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, "ordinary output inventory")
                    actual[path.name] = s.st_size
                need(set(actual) == set(RESERVED) and len(actual) < FILES_CAP
                     and sum(actual.values()) <= OUTPUT_CAP-RESULT_CAP, "actual retained prefix bound")
                need(not R["complete"] or set(COMPLETE) == set(actual), "complete output records")
                usage = resource.getrusage(resource.RUSAGE_SELF)
                R["usage_before_publication"] = {
                    "wall_seconds": time.monotonic()-START,
                    "cpu_seconds": usage.ru_utime+usage.ru_stime,
                    "peak_rss_bytes": usage.ru_maxrss*1024}
                R["completed_files"] = dict(COMPLETE)
                R["actual_retained_prefix_sizes"] = actual
                R["actual_retained_bytes_before_result"] = sum(actual.values())
                R["result_excludes_itself_from_completed_files"] = True
                R["directory_output_cap_including_result"] = OUTPUT_CAP
                R["input_observations"] = OBSERVED
                R["complete_output_files_with_result"] = len(actual)+1 if R["complete"] else None
                result = encode(R)
                need(len(result) <= RESULT_CAP
                     and sum(actual.values())+len(result) <= OUTPUT_CAP, "final result-inclusive byte cap")
                result_pin = save("RESULT.json", result, RESULT_CAP, publishing=True)
                print(json.dumps({"complete": R["complete"], "result": result_pin,
                                  "output": str(OUT), "reconstruction_calls": R["reconstruction_calls"]},
                                 sort_keys=True, separators=(",", ":")), flush=True)
            else:
                print(json.dumps({"complete": False, "output_created": False,
                                  "failure": R.get("failure")}, sort_keys=True), flush=True)
        except BaseException as error:
            code = 2
            print(json.dumps({"complete": False, "publication_error": type(error).__name__,
                              "message": str(error)[:600]}, sort_keys=True), flush=True)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
