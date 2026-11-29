#!/usr/bin/env python3
"""One bounded, development-selected, post-hoc s4 deployment shrink.

This program does not fit a model. It reads the retained seed-137 GGN RAW
head, evaluates the eight frozen F64-operation/F32-cast deployment heads,
seals the least-shrunk qualifying candidate, and only then decodes held.
The original GGN fitting method used gradients/JVP/VJP/HVP. Historical held
was already seen. Neither global optimality nor a new blind test is claimed.
"""
import argparse
import ast
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import stat
import sys
import time
import zipfile

SCHEMA = "hepta.ggn.posthoc-s4-shrink.v2"
SEED = 137
STAGE = 4
ALPHAS = [(255, 1024), (127, 512), (63, 256), (31, 128),
          (15, 64), (7, 32), (3, 16), (1, 8)]
GROUPS = ("current", "past", "protected")
PARENT_COUNTS = {"current": 6, "past": 25, "protected": 127}
OLD_CANDIDATE_COUNTS = {"current": 10, "past": 30, "protected": 116}
DEV_GROUP_COUNTS = {"current": 83, "past": 476, "protected": 504}
MAX_CALLS = 11
MAX_DEV_CALLS = 9
MAX_HELD_CALLS = 2
MAX_QUERY_ROWS = 12945
MAX_PAIRS = 932040
COLUMNS = 72


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode("utf-8")


def json_strict(data):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(
                          ValueError("nonfinite JSON literal")))


def stable_file(pin, keep=False):
    path = Path(pin["path"])
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode), "regular input required")
        require(before.st_size == pin["bytes"], "input byte length differs")
        if "link_count" in pin:
            require(before.st_nlink == pin["link_count"], "input link count differs")
        hasher = hashlib.sha256()
        pieces = []
        total = 0
        while True:
            chunk = os.read(fd, 1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            require(total <= pin["bytes"], "input grew while read")
            hasher.update(chunk)
            if keep:
                pieces.append(chunk)
        after = os.fstat(fd)
        identity = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_size,
                              s.st_mtime_ns, s.st_ctime_ns, s.st_nlink)
        require(identity(before) == identity(after), "input changed while read")
        require(total == pin["bytes"], "input was truncated")
        require(hasher.hexdigest() == pin["sha256"], "input SHA256 differs")
        receipt = dict(pin)
        receipt.update(device=before.st_dev, inode=before.st_ino,
                       link_count_observed=before.st_nlink,
                       mtime_ns=before.st_mtime_ns, ctime_ns=before.st_ctime_ns,
                       stable_same_descriptor=True)
        return (b"".join(pieces) if keep else None), receipt
    finally:
        os.close(fd)


def fsync_directory(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create_file(directory, name, data):
    require("/" not in name and name not in ("", ".", ".."), "flat artifact name")
    path = directory / name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)
    fsync_directory(directory)
    return {"name": name, "bytes": len(data), "sha256": digest(data)}


def readback_created(directory, item):
    data, receipt = stable_file(
        {"path": str(directory / item["name"]), "bytes": item["bytes"],
         "sha256": item["sha256"], "link_count": 1}, keep=True)
    return data, receipt


def array_bytes(value):
    return value.detach().cpu().contiguous().numpy().tobytes(order="C")


def decode_selected(snapshot, specs, np, member_pins=None, numeric_pins=None):
    member_identities = {}
    with zipfile.ZipFile(io.BytesIO(snapshot), "r") as archive:
        members = archive.infolist()
        names = [item.filename for item in members]
        require(len(names) == len(set(names)), "duplicate NPZ member")
        require(all(not item.is_dir() and not item.flag_bits & 1
                    for item in members), "unsupported NPZ member")
        require(sum(item.file_size for item in members) <= 128 * 1024 * 1024,
                "NPZ expansion exceeds bound")
        require(all(name + ".npy" in names for name in specs),
                "required NPZ member absent")
        for name in specs:
            npy_bytes = archive.read(name + ".npy")
            npy_sha = digest(npy_bytes)
            if member_pins and name in member_pins:
                require(npy_sha == member_pins[name], "whole NPY member SHA differs")
            member_identities[name] = {"npy_member_bytes": len(npy_bytes),
                                       "npy_member_sha256": npy_sha}
    arrays = {}
    metadata = {}
    with np.load(io.BytesIO(snapshot), allow_pickle=False) as archive:
        for name, (dtype, shape) in specs.items():
            array = archive[name]
            require(array.dtype.str == dtype and list(array.shape) == shape,
                    "selected array dtype/shape differs: " + name)
            require(array.flags.c_contiguous, "selected array is not C order")
            require(bool(np.isfinite(array).all()), "nonfinite selected array")
            array = array.copy(order="C")
            payload = array.tobytes(order="C")
            payload_sha = digest(payload)
            if numeric_pins and name in numeric_pins:
                require(payload_sha == numeric_pins[name], "numeric data SHA differs")
            arrays[name] = array
            metadata[name] = {"dtype": dtype, "shape": shape, "fortran_order": False,
                              "numeric_data_bytes": len(payload), "numeric_data_sha256": payload_sha,
                              **member_identities[name]}
    return arrays, metadata


def load_scoring_functions(source, torch, F):
    tree = ast.parse(source.decode("utf-8"), filename="PINNED_ORIGINAL_BETA.py")
    names = ("projected", "metrics", "slack")
    selected = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            require(node.name not in selected, "duplicate scoring function")
            require(not node.decorator_list and not node.args.defaults
                    and not any(node.args.kw_defaults), "unexpected function evaluation")
            selected[node.name] = node
    require(set(selected) == set(names), "original scoring functions absent")
    module = ast.Module(body=[selected[name] for name in names], type_ignores=[])
    environment = {"torch": torch, "F": F,
                   "__builtins__": {"float": float, "int": int, "min": min}}
    exec(compile(ast.fix_missing_locations(module), "PINNED_ORIGINAL_BETA.py", "exec"),
         environment)
    identities = {
        name: digest(ast.get_source_segment(source.decode("utf-8"), selected[name]).encode())
        for name in names}
    return environment["projected"], environment["metrics"], environment["slack"], identities


class Accounting:
    def __init__(self, out):
        self.out = out
        self.calls = []
        self.query_rows = 0
        self.pairs = 0
        self.dev_calls = 0
        self.held_calls = 0

    def debit(self, phase, name, rows):
        require(phase in ("dev", "held"), "unknown scoring phase")
        require(rows == (1147 if phase == "dev" else 1311), "query cohort changed")
        require(len(self.calls) < MAX_CALLS, "total head call budget exhausted")
        require(self.query_rows + rows <= MAX_QUERY_ROWS, "query row budget exhausted")
        require(self.pairs + rows * COLUMNS <= MAX_PAIRS, "score pair budget exhausted")
        if phase == "dev":
            require(self.dev_calls < MAX_DEV_CALLS, "DEV head call budget exhausted")
            self.dev_calls += 1
        else:
            require(self.held_calls < MAX_HELD_CALLS, "held head call budget exhausted")
            self.held_calls += 1
        self.query_rows += rows
        self.pairs += rows * COLUMNS
        record = {"ordinal": len(self.calls) + 1, "phase": phase, "name": name,
                  "query_rows": rows, "text_rows": COLUMNS,
                  "query_text_pairs": rows * COLUMNS,
                  "debit_before_forward": True, "refund_on_failure": False}
        create_file(self.out, "CHARGE_%02d.json" % record["ordinal"], json_bytes(record))
        self.calls.append(record)
        print(json.dumps({"head_call_debited": record}, sort_keys=True), flush=True)

    def record(self):
        return {"head_calls": len(self.calls), "dev_head_calls": self.dev_calls,
                "held_head_calls": self.held_calls, "query_rows": self.query_rows,
                "text_rows": COLUMNS * len(self.calls), "query_text_pairs": self.pairs,
                "calls": self.calls, "new_encoder_forwards": 0, "gradient_calls": 0,
                "new_optimizer_steps": 0, "train_arrays_decoded": 0,
                "raw_ggn_refits": 0, "old_quarter_head_scoring_calls": 0}


def summarize_scores(scores, labels, torch, metrics):
    result = metrics(scores, labels, STAGE)
    tasks = labels // 6
    remapped = torch.where(tasks <= STAGE, 6 * tasks + (labels % 6 + 1) % 6, labels)
    good = scores.argmax(1) == remapped
    masks = {"current": tasks == STAGE, "past": tasks < STAGE, "protected": tasks >= 6}
    require(set(result) == set(GROUPS), "empty or changed quality group")
    for group in GROUPS:
        row = result[group]
        count = int(good[masks[group]].sum())
        require(row["n"] == int(masks[group].sum()), "mask count inconsistency")
        require(all(math.isfinite(row[field]) for field in ("nll", "top1")), "bad metrics")
        row["correct"] = count
        row["integer_top1_fraction"] = [count, row["n"]]
        row["mask_sha256_u8_in_original_row_order"] = digest(
            masks[group].to(torch.uint8).numpy().tobytes())
    return {"groups": result, "total_query_rows": len(labels),
            "excluded_future_edit_rows": int((tasks == 5).sum()),
            "label_payload_sha256_i64le": digest(labels.numpy().tobytes()),
            "target_payload_sha256_i64le": digest(remapped.numpy().tobytes()),
            "predicted_class_sha256_i64le": digest(scores.argmax(1).numpy().tobytes())}


def quality_gate(candidate, parent, slack, phase):
    c = candidate["groups"]
    p = parent["groups"]
    pieces = {
        "current_nll_gain_minus_0p10": p["current"]["nll"] - c["current"]["nll"] - .10,
        "past_nll_gain_minus_0p05": p["past"]["nll"] - c["past"]["nll"] - .05,
        "protected_0p10_minus_nll_increase": .10 + p["protected"]["nll"] - c["protected"]["nll"],
        "protected_0p02_minus_top1_loss": .02 + c["protected"]["top1"] - p["protected"]["top1"]}
    original_slack = float(slack(c, p))
    require(original_slack == min(pieces.values()), "original gate inconsistency")
    correct_loss = p["protected"]["correct"] - c["protected"]["correct"]
    count_gate = (correct_loss <= 10) if phase == "dev" else True
    return {"passed": bool(original_slack >= 0 and count_gate),
            "original_beta_slack": original_slack, "components": pieces,
            "protected_correct_loss": correct_loss,
            "protected_n": p["protected"]["n"],
            "dev_integer_loss_max_10_additional_check": count_gate if phase == "dev" else None,
            "held_uses_original_float32_top1_gate": phase == "held"}


def score_once(accounting, phase, name, keys, text, head, labels,
               torch, projected, metrics, out):
    accounting.debit(phase, name, len(keys))
    began = time.perf_counter()
    logits = projected(keys, text, head)
    elapsed = time.perf_counter() - began
    require(logits.dtype == torch.float32 and list(logits.shape) == [len(keys), COLUMNS],
            "score output dtype/shape")
    require(bool(torch.isfinite(logits).all()), "nonfinite logits")
    summary = summarize_scores(logits, labels, torch, metrics)
    item = create_file(out, name + "_LOGITS.f32le", array_bytes(logits))
    summary.update(logits=item, projection_seconds=elapsed,
                   operation="original pinned beta.projected",
                   dtype="float32", device=str(logits.device))
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    began = time.perf_counter()
    cpu_began = time.process_time()
    require(sys.byteorder == "little", "little-endian host required")
    require(sys.version.split()[0] == "3.14.4", "Python version differs")
    protocol_bytes = args.protocol.read_bytes()
    require(digest(protocol_bytes) == args.protocol_sha256, "protocol pin differs")
    protocol = json_strict(protocol_bytes)
    require(protocol["schema"] == SCHEMA, "wrong protocol schema")
    require(protocol["worker_sha256"] == digest(Path(__file__).read_bytes()), "worker pin differs")
    require(protocol["candidate_fractions"] == [list(x) for x in ALPHAS], "candidate grid differs")
    require(protocol["seed"] == SEED and protocol["stage"] == STAGE, "target differs")
    require(args.out.is_dir() and not args.out.is_symlink(), "prepared output directory required")
    require((args.out / "CONTROL_INTENT.json").is_file(), "supervisor intent absent")
    intent = json_strict((args.out / "CONTROL_INTENT.json").read_bytes())
    require(intent["protocol_sha256"] == args.protocol_sha256
            and intent["worker_sha256"] == protocol["worker_sha256"], "intent identity differs")
    create_file(args.out, "WORKER_STARTED.json", json_bytes({
        "schema": SCHEMA, "pid": os.getpid(), "protocol_sha256": args.protocol_sha256,
        "single_use_claim": True, "training_or_forward_before_claim": False}))
    accounting = Accounting(args.out)
    inputs = {}
    runtime_files = []
    for pin in protocol["runtime_files"]:
        _, receipt = stable_file(pin, keep=False)
        runtime_files.append(receipt)
    require(str(Path(sys.executable).resolve()) == "/usr/bin/python3.14",
            "interpreter real path differs")
    import numpy as np
    import torch
    from torch.nn import functional as F
    require(np.__version__ == "2.5.2" and torch.__version__ == "2.13.0+rocm10.0.0",
            "numerical library version differs")
    require(Path(np.__file__).resolve().parent == Path(protocol["numpy_package"]),
            "NumPy package path differs")
    require(Path(torch.__file__).resolve().parent == Path(protocol["torch_package"]),
            "Torch package path differs")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_grad_enabled(False)
    require(torch.get_num_threads() == 1 and torch.get_num_interop_threads() == 1,
            "thread budget differs")
    require(torch.get_default_dtype() == torch.float32, "default dtype differs")
    require(not torch.is_grad_enabled(), "autograd enabled")
    source_bytes = {}
    for name, pin in protocol["source_inputs"].items():
        source_bytes[name], inputs[name] = stable_file(pin, keep=True)
    projected, metrics, slack, scoring_identities = load_scoring_functions(
        source_bytes["beta"], torch, F)
    original_protocol = json_strict(source_bytes["original_protocol"])
    require(original_protocol["quality_gate"] == protocol["original_quality_gate"],
            "quality gate source drift")
    fit_snapshot, inputs["fit"] = stable_file(protocol["data_inputs"]["fit"], keep=True)
    fit = json_strict(fit_snapshot)
    historical = [row for row in fit["traces"] if row["stage"] == STAGE]
    require(len(historical) == 1, "ambiguous original stage trace")
    historical = historical[0]
    require(historical["gain"] == .25 and historical["dev_gate"] is False,
            "original failing stage identity differs")
    require(historical["parent"] == protocol["historical_parent_dev"],
            "original parent DEV record differs")
    require(historical["metrics"] == protocol["historical_quarter_dev"],
            "original quarter DEV record differs")
    for group in GROUPS:
        require(historical["parent"][group]["n"] == DEV_GROUP_COUNTS[group],
                "historical denominator differs")
        require(abs(historical["parent"][group]["top1"] * DEV_GROUP_COUNTS[group]
                    - PARENT_COUNTS[group]) < 1e-4, "parent count reference differs")
        require(abs(historical["metrics"][group]["top1"] * DEV_GROUP_COUNTS[group]
                    - OLD_CANDIDATE_COUNTS[group]) < 1e-4, "quarter count reference differs")
    basis_snapshot, inputs["basis"] = stable_file(protocol["data_inputs"]["basis"], keep=True)
    basis, basis_metadata = decode_selected(basis_snapshot, {
        "dev": ("<f4", [1147, 96]), "dev_y": ("<i8", [1147]),
        "text": ("<f4", [72, 96]), "W0": ("<f4", [96, 256])}, np)
    del basis_snapshot
    require(bool(((basis["dev_y"] >= 0) & (basis["dev_y"] < 72)).all()),
            "DEV labels outside frozen 72 classes")
    raw_snapshot, inputs["raw"] = stable_file(protocol["data_inputs"]["raw"], keep=True)
    raw, raw_metadata = decode_selected(raw_snapshot, {"s4": ("<f8", [96, 256])}, np,
                                       member_pins={"s4": protocol["raw_s4_member_sha256"]},
                                       numeric_pins={"s4": protocol["raw_s4_numeric_data_sha256"]})
    del raw_snapshot
    heads_snapshot, inputs["heads"] = stable_file(protocol["data_inputs"]["heads"], keep=True)
    heads, head_metadata = decode_selected(heads_snapshot, {"s4": ("<f4", [96, 256])}, np,
                                          member_pins={"s4": protocol["quarter_s4_member_sha256"]},
                                          numeric_pins={"s4": protocol["quarter_s4_numeric_data_sha256"]})
    del heads_snapshot
    w0 = torch.from_numpy(basis["W0"].copy()).double()
    raw_weight = torch.from_numpy(raw["s4"].copy())
    # Match the executed source's F64 subtract, multiply, add, then F32 cast.
    original_quarter = (w0 + 0.25 * (raw_weight - w0)).float()
    require(array_bytes(original_quarter) == heads["s4"].tobytes(order="C"),
            "original F64-operation/F32-cast .25 head differs bitwise")
    require(digest(array_bytes(original_quarter)) == protocol["quarter_s4_numeric_data_sha256"],
            "quarter head numeric data pin differs")
    del original_quarter, heads
    keys = torch.from_numpy(basis["dev"].copy())
    text = torch.from_numpy(basis["text"].copy())
    labels = torch.from_numpy(basis["dev_y"].copy())
    parent = score_once(accounting, "dev", "DEV_PARENT", keys, text, w0, labels,
                        torch, projected, metrics, args.out)
    parity = {}
    for group in GROUPS:
        current = parent["groups"][group]
        old = historical["parent"][group]
        require(current["n"] == DEV_GROUP_COUNTS[group]
                and current["correct"] == PARENT_COUNTS[group],
                "fresh parent DEV integer count parity failed")
        parity[group] = {key: abs(current[key] - old[key]) for key in ("nll", "top1")}
        require(max(parity[group].values()) <= protocol["parent_metric_abs_tolerance"],
                "fresh parent DEV metric parity failed")
    require(parent["excluded_future_edit_rows"] == 84, "future-task exclusion differs")
    create_file(args.out, "PARENT_DEV_PARITY.json", json_bytes({
        "passed": True, "fresh_parent": parent, "historical_parent": historical["parent"],
        "absolute_error": parity, "tolerance": protocol["parent_metric_abs_tolerance"],
        "quarter_head_bitwise_match": True, "quarter_head_scoring_repeated": False,
        "quarter_metrics": {"status": "HISTORICAL_REFERENCE_ONLY",
                            "groups": historical["metrics"],
                            "integer_correct": OLD_CANDIDATE_COUNTS}}))
    candidates = []
    selected_index = None
    for index, (numerator, denominator) in enumerate(ALPHAS):
        alpha = numerator / denominator
        head = (w0 + alpha * (raw_weight - w0)).float()
        require(bool(torch.isfinite(head).all()), "nonfinite candidate head")
        name = "CANDIDATE_%02d" % index
        item = create_file(args.out, name + "_HEAD.f32le", array_bytes(head))
        summary = score_once(accounting, "dev", name + "_DEV", keys, text, head, labels,
                             torch, projected, metrics, args.out)
        gate = quality_gate(summary, parent, slack, "dev")
        record = {"index": index, "fraction": [numerator, denominator], "alpha": alpha,
                  "head": item, "head_shape": [96, 256], "head_dtype": "<f4",
                  "dev": summary, "dev_gate": gate}
        candidates.append(record)
        create_file(args.out, name + "_DEV.json", json_bytes(record))
        if gate["passed"] and selected_index is None:
            selected_index = index
    require(accounting.dev_calls == 9 and accounting.held_calls == 0,
            "all-eight DEV completion required before selection")
    runtime = {"executable": sys.executable, "executable_realpath": str(Path(sys.executable).resolve()),
               "python": sys.version, "torch": torch.__version__, "numpy": np.__version__,
               "device": "cpu", "torch_threads": torch.get_num_threads(),
               "torch_interop_threads": torch.get_num_interop_threads(),
               "gradient_enabled": torch.is_grad_enabled(), "runtime_files": runtime_files,
               "full_transitive_dynamic_link_closure_attested": False,
               "process_status_threads": [line for line in Path("/proc/self/status").read_text().splitlines()
                                          if line.startswith("Threads:")]}
    evidence = {"schema": SCHEMA, "seed": SEED, "stage": STAGE, "stage_indexing": "original zero-based s4",
                "protocol_sha256": args.protocol_sha256, "worker_sha256": protocol["worker_sha256"],
                "source_inputs_and_data_read_before_seal": inputs,
                "selected_array_metadata": {"basis": basis_metadata, "raw": raw_metadata,
                                            "quarter": head_metadata},
                "scoring_function_source_sha256": scoring_identities, "runtime": runtime,
                "parent_dev": parent, "candidates": candidates, "selected_index": selected_index,
                "selection_rule": "largest alpha among all eight gate-passing candidates",
                "scope": "least shrink among this finite grid, not maximum benefit or global optimum",
                "all_eight_evaluated_before_seal": True, "held_arrays_decoded_before_seal": 0,
                "historical_held_already_seen": True, "new_blind_test": False,
                "original_ggn_uses_gradients": True, "new_patch_uses_gradients": False,
                "original_17_of_18_result_unchanged": True,
                "other_17_joint_gates_reexecuted": 0,
                "other_five_seed137_heads_modified": False,
                "subsequent_transport_state_or_fit_modified": False,
                "accounting_at_seal": accounting.record()}
    if selected_index is None:
        evidence["status"] = "ABSTAIN_NO_DEV_CANDIDATE"
        seal = create_file(args.out, "SELECTION_ABSTAIN.json", json_bytes(evidence))
        final = {"schema": SCHEMA, "status": evidence["status"], "passed": False,
                 "selection": seal, "held_arrays_decoded": 0, "accounting": accounting.record(),
                 "worker_wall_seconds": time.perf_counter() - began,
                 "worker_cpu_seconds": time.process_time() - cpu_began,
                 "worker_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        create_file(args.out, "RESULT.json", json_bytes(final))
        print(json.dumps(final, sort_keys=True), flush=True)
        return
    evidence["status"] = "SEALED_CANDIDATE_BEFORE_HELD"
    selected = candidates[selected_index]
    head_bytes, _ = readback_created(args.out, selected["head"])
    seal = create_file(args.out, "SELECTION_SEALED.json", json_bytes(evidence))
    seal_bytes, _ = readback_created(args.out, seal)
    require(json_strict(seal_bytes)["selected_index"] == selected_index, "seal readback failed")
    # First semantic held access occurs strictly after the durable seal/readback.
    create_file(args.out, "HELD_ACCESS_STARTED.json", json_bytes({
        "selection": seal, "selected_head": selected["head"],
        "held_round": 1, "further_candidate_selection_allowed": False}))
    held_snapshot, held_input = stable_file(protocol["data_inputs"]["held"], keep=True)
    held, held_metadata = decode_selected(held_snapshot, {
        "held": ("<f4", [1311, 96]), "held_y": ("<i8", [1311]),
        "text": ("<f4", [72, 96]), "W0": ("<f4", [96, 256])}, np)
    del held_snapshot
    require(held["text"].tobytes() == basis["text"].tobytes()
            and held["W0"].tobytes() == basis["W0"].tobytes(),
            "held text-column order or parent identity differs")
    require(bool(((held["held_y"] >= 0) & (held["held_y"] < 72)).all()),
            "held labels outside frozen 72 classes")
    held_keys = torch.from_numpy(held["held"].copy())
    held_labels = torch.from_numpy(held["held_y"].copy())
    selected_head = torch.from_numpy(np.frombuffer(head_bytes, dtype="<f4").reshape(96, 256).copy())
    held_parent = score_once(accounting, "held", "HELD_PARENT", held_keys, text, w0,
                             held_labels, torch, projected, metrics, args.out)
    held_candidate = score_once(accounting, "held", "HELD_SELECTED", held_keys, text,
                                selected_head, held_labels, torch, projected, metrics, args.out)
    held_gate = quality_gate(held_candidate, held_parent, slack, "held")
    final = {"schema": SCHEMA,
             "status": "PASS_POSTHOC_S4_JOINT_GATE" if held_gate["passed"] else "FAIL_POSTHOC_S4_HELD_GATE",
             "passed": held_gate["passed"], "selection": seal, "selected": selected,
             "held": {"input": held_input, "selected_array_metadata": held_metadata,
                      "parent": held_parent, "candidate": held_candidate, "gate": held_gate},
             "held_arrays_decoded": 4, "held_rounds": 1,
             "accounting": accounting.record(), "historical_held_already_seen": True,
             "new_blind_test": False, "original_17_of_18_result_unchanged": True,
             "new_composite_18_case_status": "17_HISTORICAL_PLUS_1_NEW_PASS" if held_gate["passed"]
                                             else "17_HISTORICAL_PLUS_1_NEW_FAIL",
             "newly_evaluated_joint_cases": 1, "old_17_joint_cases_rerun": 0,
             "equal_quality_speedup_claimed": False, "new_training_steps": 0,
             "worker_wall_seconds": time.perf_counter() - began,
             "worker_cpu_seconds": time.process_time() - cpu_began,
             "worker_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    create_file(args.out, "RESULT.json", json_bytes(final))
    print(json.dumps({"status": final["status"], "selected_alpha": selected["alpha"],
                      "accounting": final["accounting"]}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
