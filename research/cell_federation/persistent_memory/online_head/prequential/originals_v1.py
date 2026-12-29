"""Read original P01 frames and artifacts; never call a solver or model."""
import hashlib
import json
import re
import struct
from pathlib import Path

from execution_support_v1 import checked_file, file_record, write_json_new

Q = 4096
TEST = "memory_model::ridge::rank_one::tests::prequential::p01_actual_prequential_quantization_can_defeat_exact_ftrl_transfer"
MARKER = b"HEPTA_MEMORY_PREQUENTIAL_CONTROL_V1 "
ABORTED = (b"HEPTA_MEMORY_RIDGE_ABORTED_V1 ", b"HEPTA_MEMORY_RANK_ONE_ABORTED_V1 ")
IO = (b"HEPTA_PREQUENTIAL_IO_UNKNOWN_V1 ", b"HEPTA_PREQUENTIAL_ARTIFACT_IO_ERROR_V1 ",
      b"HEPTA_PREQUENTIAL_SECONDARY_JOURNAL_IO_ERROR_V1 ")


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def invalid_constant(value):
    raise ValueError("nonfinite JSON constant: " + value)


def decoded(raw):
    text = raw.decode("utf-8")
    value, end = json.JSONDecoder(object_pairs_hook=unique, parse_constant=invalid_constant).raw_decode(text)
    if end != len(text) or type(value) is not dict:
        raise ValueError("trailing content or non-object JSON")
    return value


def identity(raw, number, offset):
    return {"line_number": number, "byte_offset": offset, "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(), "raw_line_utf8": raw.decode("utf-8")}


def collect_logs(directory, command):
    completed, aborted, io_errors, statuses, malformed = [], [], [], [], []
    for stream in ("stdout", "stderr"):
        raw = checked_file(directory / "command" / (stream + ".log"), command[stream])
        offset = 0
        for number, line in enumerate(raw.splitlines(keepends=True), 1):
            for prefix, output in ((MARKER, completed), *((p, aborted) for p in ABORTED)):
                if prefix in line:
                    item = {"stream": stream, **identity(line, number, offset)}
                    try:
                        if not line.startswith(prefix) or not line.endswith(b"\n"):
                            raise ValueError("expected exact zero-indent LF marker")
                        item["value"] = decoded(line[len(prefix):-1])
                        output.append(item)
                    except Exception as error:
                        malformed.append({**item, "error": repr(error)})
            if any(prefix in line for prefix in IO):
                io_errors.append({"stream": stream, **identity(line, number, offset)})
            if (TEST.encode() in line or any(token in line for token in
                    (b"Summary", b" PASS ", b" SKIP ", b"TRY ", b"FLAKY", b"FAIL", b"TIMEOUT"))):
                statuses.append({"stream": stream, **identity(line, number, offset)})
            offset += len(line)
    result = {"completed": completed, "aborted": aborted, "io_errors": io_errors,
              "statuses": statuses, "malformed_markers": malformed}
    write_json_new(directory / "ORIGINAL_LOG_FRAMES.json", result)
    return result


def inventory(directory):
    root = directory / "originals" / "P01"
    result = {"root": str(root), "files": [], "records": [], "issues": [], "exists": root.exists()}
    if root.is_symlink():
        result["issues"].append("control directory is a symlink")
    elif root.is_dir():
        for path in sorted(root.iterdir()):
            if path.is_symlink() or not path.is_file():
                result["issues"].append("non-regular original: " + str(path))
            else:
                result["files"].append(file_record(path))
        journal = root / "ORIGINAL.jsonl"
        if journal.is_file() and not journal.is_symlink():
            raw = journal.read_bytes()
            offset = 0
            for number, line in enumerate(raw.splitlines(keepends=True), 1):
                row = identity(line, number, offset)
                try:
                    if not line.endswith(b"\n"):
                        raise ValueError("incomplete journal tail")
                    row["value"] = decoded(line[:-1])
                except Exception as error:
                    row["error"] = repr(error)
                    result["issues"].append("undecodable original journal line " + str(number))
                result["records"].append(row)
                offset += len(line)
    else:
        result["issues"].append("original control directory absent")
    write_json_new(directory / "ORIGINAL_JOURNAL_INVENTORY.json", result)
    return result


def artifact(path, expected_word):
    data = path.read_bytes()
    expected = (b"HMCELL3\0" + struct.pack("<4H2I4h", 1, 1, 1, 1, Q, 4,
                                          0, 0, 0, expected_word))
    if data != expected:
        raise ValueError("original HMCELL3 bytes differ from registered complete artifact")
    return hashlib.sha256(data).hexdigest()


def assert_equal(actual, expected, label):
    if actual != expected:
        raise ValueError(label + ": actual=" + repr(actual) + " expected=" + repr(expected))


def trace_counts(value, keys):
    assert_equal(value["control"], "P01", "trace control")
    assert_equal(set(value["counts"]), set(keys), "trace operations")
    for counts in value["counts"].values():
        assert_equal(set(counts), {"entered", "completed", "refused_or_unwound"}, "counter fields")
        if any(type(number) is not int or number < 0 for number in counts.values()):
            raise ValueError("invalid counter")
        assert_equal(counts["entered"], counts["completed"] + counts["refused_or_unwound"], "balanced call")
        assert_equal(counts["refused_or_unwound"], 0, "successful P01 refusal count")
    return value["counts"]

def verify_originals(directory, inv, frame, executable):
    if inv["issues"]:
        raise ValueError("original inventory contains unknown or non-regular input")
    root = directory / "originals" / "P01"
    expected_files = {"ORIGINAL.jsonl"} | {
        f"step-{step:02}-{role}.hmcell3" for step in range(1, 9) for role in ("before", "candidate")}
    assert_equal({Path(row["path"]).name for row in inv["files"]}, expected_files, "original file roster")
    records = [row["value"] for row in inv["records"]]
    assert_equal(len(records), 90, "complete journal length")
    assert_equal([row["sequence"] for row in records], list(range(90)), "journal sequence")
    times = [int(row["elapsed_wall_ns"]) for row in records]
    if times != sorted(times) or any(t < 0 for t in times):
        raise ValueError("journal clocks are not monotone")
    stages = ["artifact_persisted", "prediction_request", "prediction_return", "label_observed",
              "observe_request", "observe_return", "proposal_request", "proposal_return",
              "artifact_persisted", "harness_replace", "step_complete"]
    assert_equal([row["stage"] for row in records], ["started"] + stages * 8 + ["complete"], "event order")
    started = records[0]["actual"]
    assert_equal(started["control"], "P01", "started control")
    assert_equal(started["test_executable"], executable["path"], "actual executed binary")
    if type(started["test_process_id"]) is not int or started["test_process_id"] <= 0:
        raise ValueError("actual test PID missing")
    assert_equal(started["initial_generation"], 1, "initial generation")
    assert_equal(started["predeclared_labels_are_synthetic_not_blinded"], True, "synthetic scope")
    for field in ("production_owner_adoptions", "bp_training_runs"):
        assert_equal(started[field], 0, "started " + field)
    anchor_digest = artifact(root / "step-01-before.hmcell3", 0)
    assert_equal(started["anchor_digest"], anchor_digest, "fixed anchor")
    fixed_epoch = started["fixed_epoch"]
    if re.fullmatch(r"[0-9a-f]{64}", fixed_epoch) is None:
        raise ValueError("missing fixed epoch binding")
    assert_equal(frame["control"], "P01", "final control")
    assert_equal(len(frame["steps"]), 8, "final step count")
    losses, zero_losses, targets = 0, 0, []
    analytical = []
    prior_candidate = anchor_digest
    for step in range(1, 9):
        block = [row["actual"] for row in records[1 + (step - 1) * 11:1 + step * 11]]
        if any(row.get("step") != step for row in block):
            raise ValueError("cross-step journal event")
        before_word = 0 if step % 2 else 1
        candidate_word = 1 - before_word
        before_path = root / f"step-{step:02}-before.hmcell3"
        candidate_path = root / f"step-{step:02}-candidate.hmcell3"
        before_digest = artifact(before_path, before_word)
        candidate_digest = artifact(candidate_path, candidate_word)
        assert_equal(before_digest, prior_candidate, "actual next-step artifact")
        for event, role, path, digest in ((block[0], "before", before_path, before_digest),
                                          (block[8], "candidate", candidate_path, candidate_digest)):
            assert_equal(event["role"], role, "artifact role")
            assert_equal(event["path"], str(path), "artifact path")
            assert_equal(event["bytes"], 32, "artifact bytes")
            assert_equal(event["artifact_digest"], digest, "artifact digest")
        assert_equal(block[1], {"step":step, "generation":step,
                               "active_digest":before_digest, "input_q12":[0]}, "prediction request")
        prediction = before_word * Q
        assert_equal(block[2]["actual"],
            f"Ok(MemoryCellReadoutV1 {{ value: 1, logits_q24: [{prediction}] }})", "actual prediction return")
        if not block[2]["call_wall_ns"].isdigit():
            raise ValueError("actual call wall time missing")
        target = 5 * Q // 4 if step % 2 else -Q // 4
        targets.append(target)
        assert_equal(block[3], {"step":step, "target_logits_q24":[target], "synthetic":True}, "observed label")
        assert_equal(block[4]["expected_epoch"], fixed_epoch, "observe epoch")
        assert_equal(block[4]["expected_revision"], step - 1, "observe prior revision")
        for text in ("input_q12: [0]", f"target_logits_q24: [{target}]", "weight: 1"):
            if text not in block[4]["row"]:
                raise ValueError("original observation debug fields differ")
        if not block[5]["actual"].startswith("Ok(MemoryCellRidgeRankOneMutationReceiptV1 { mutation: Applied,"):
            raise ValueError("actual observe was not Applied")
        if not block[7]["actual"].startswith("Ok(Candidate {"):
            raise ValueError("actual proposal was not a candidate")
        assert_equal(block[9], {"step":step, "generation":step + 1,
                                "active_digest":candidate_digest, "production_owner_adoption":False},
                     "harness replacement")
        losses += (target - prediction) ** 2
        zero_losses += target ** 2
        active_objective = Q * Q * before_word ** 2 + sum((before_word * Q - y) ** 2 for y in targets)
        candidate_objective = Q * Q * candidate_word ** 2 + sum((candidate_word * Q - y) ** 2 for y in targets)
        improvement = Q * Q // (2 if step % 2 else 1)
        assert_equal(active_objective - candidate_objective, improvement, "registered integer improvement")
        expected = {"step":step, "prediction_q24":prediction, "target_q24":target,
            "active_generation":step, "active_digest":before_digest, "candidate_digest":candidate_digest,
            "head_word":candidate_word, "anchor_digest":anchor_digest,
            "active_objective":str(active_objective), "candidate_objective":str(candidate_objective),
            "integer_objective_improvement":str(improvement), "deployed_loss_so_far":str(losses),
            "zero_comparator_loss_so_far":str(zero_losses)}
        assert_equal(block[10], expected, "actual step summary")
        assert_equal(frame["steps"][step-1], expected, "stdout/journal actual step agreement")
        analytical.append(expected)
        prior_candidate = candidate_digest

    assert_equal(prior_candidate, anchor_digest, "final artifact equals original anchor")
    assert_equal(losses, 209715200, "registered cumulative loss")
    assert_equal(zero_losses, 109051904, "registered comparator loss")
    assert_equal(records[-1]["actual"], {"steps":8, "deployed_loss":str(losses),
        "zero_comparator_loss":str(zero_losses), "deployed_regret":str(losses-zero_losses),
        "production_owner_adoptions":0, "bp_training_runs":0}, "journal complete")
    for name, expected in {"actual_prelabel_predictions":8, "controlled_harness_replacements":8,
            "production_owner_adoptions":0, "bp_training_runs":0, "journal_records":90,
            "deployed_loss":str(losses), "zero_comparator_loss":str(zero_losses),
            "deployed_regret":str(losses-zero_losses)}.items():
        assert_equal(frame[name], expected, "final " + name)
    counts = trace_counts(frame["trace"], ("artifact_decode", "hidden_features", "cached_readout",
                                          "full_predict", "head_quantize", "ridge_solve"))
    rank_counts = trace_counts(frame["rank_trace"], ("initialize", "fresh_factor", "rank_update"))
    assert_equal(counts["full_predict"]["completed"], 8, "actual direct complete predictions")
    assert_equal(rank_counts["rank_update"]["completed"], 8, "actual rank updates")
    result = {"accepted":True, "journal_records":90, "artifact_files":16,
        "actual_prelabel_predictions":8, "controlled_harness_replacements":8,
        "production_owner_adoptions":0, "bp_training_runs":0, "deployed_loss":str(losses),
        "zero_comparator_loss":str(zero_losses), "deployed_regret":str(losses-zero_losses),
        "trace_counts":counts, "rank_trace_counts":rank_counts, "steps":analytical,
        "validation_scope":"original bytes/events plus registered integer arithmetic; no new model or solver call",
        "debug_receipts":"complete original debug strings retained; production checks are asserted by the frozen Rust test"}
    write_json_new(directory / "ORIGINAL_CONTROL_READBACK.json", result)
    return result
