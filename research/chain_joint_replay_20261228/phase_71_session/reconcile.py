"""Join the physical byte projection to the native session and the prior replay evidence."""
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "phase_68_checkpoint"


def check(ok, label):
    if not ok:
        raise ValueError(label)


def read(name):
    return json.loads((HERE / name).read_bytes())


def verify():
    t = PRIOR / "transfer.json"
    c = PRIOR / "compare.json"
    check(t.is_file() and c.is_file(), "need phase 68 transfer and comparison")
    child = subprocess.check_output(
        [sys.executable, "-IBO" if sys.flags.optimize else "-IB", str(HERE / "verify.py"),
         "--transfer", str(t), "--comparison", str(c)], cwd=HERE)
    report = json.loads(child)
    check(report["prior_records_rehashed"] and not report["model_run_by_verifier"], "offline report")
    evidence = read("receipt.json")
    delivery = evidence["delivery"]
    worker = evidence["result"]["worker"]
    projection = read("projection.json")
    check(projection["both_projections_agree"] and not projection["original_weights_copied"], "scope")
    for filename in ("cell_bytes.py", "bytes.json"):
        check(hashlib.sha256((HERE / filename).read_bytes()).hexdigest()
              == projection["reader_artifacts"][filename], filename)
    for stage in ("cell68dry", "cell68final"):
        row = projection["receipt_projection"][stage]
        check(row["exit_code"] == 0 and row["output_complete"] and row["output_durable"]
              and not row["reused"] and not row["automatic_retry"], stage)
    x = read("bytes.json")
    check(x["commit"] == evidence["pinned_source_sha1"], "source")
    check(x["original_manifest_sha256"] == evidence["result"]["manifest_sha256"], "source weights")
    check(x["execution_sha256"] == "1ffc1ae837f5de8e94928f2c8ae818a0c2b9117033019ab78bf49917311a167e", "run")
    check(x["before_identity_exact"] and x["reverse_identity_exact"] and x["after_identity_exact"]
          and x["after_identity_sha256"] == worker["session_identity_sha256"], "session")
    check(x["generations"] == [7, worker["generation"]] and x["cursor"] == worker["cursor"][0], "start")
    check(x["prior_binding_must_be_retained"] and not x["projected_chunk_hashes_are_authoritative"],
          "prior base still required")
    for key in ("applied_update", "executed_model", "generated_checkpoint", "network_experiment",
                "production_authorized", "rollback_executed", "additional_evaluation_tasks"):
        check(not x[key], key)
    lengths = json.loads(t.read_bytes())["lengths"]
    check(x["file_count"] == worker["parameter_tensors"] == len(lengths) == 208, "tensors")
    check(x["chunk_payload_bytes"] == 4 * worker["assigned_scalars"], "F32 payload")
    changed = x["changed_chunks"]
    check([(p["index"], p["name"], p["shape"]) for p in changed] ==
          [(204, "heads.ACT.weight", [4, 1024]), (205, "heads.ACT.bias", [4])], "ACT axes")
    for p in changed:
        check(p["payload_bytes"] == 4 * math.prod(p["shape"]) and
              p["npy_bytes"] == lengths[p["index"]] == p["payload_bytes"] + 128, "NPY shape")
        check(0 < p["changed_float32_words"] <= p["payload_bytes"] // 4 and
              p["changed_float32_words"] <= p["changed_byte_positions"] <= 4 * p["changed_float32_words"],
              "changed words")
    def total(key):
        return sum(a[key] for a in changed)
    check(total("npy_bytes") == x["projected_two_flat_npy_bytes"] == 16656, "framed bytes")
    check(total("payload_bytes") == x["projected_two_payload_bytes"] == 16400, "tensor bytes")
    check(4 * total("changed_float32_words") == x["changed_float32_word_bytes"] == 4100, "changed words")
    check(total("changed_byte_positions") == x["changed_byte_positions"] == 2909, "changed positions")
    check(x["unchanged_base_tensor_files"] + len(changed) == len(lengths)
          and x["unchanged_physical_bytes"] + total("npy_bytes") == sum(lengths)
          == x["chunk_physical_bytes"], "unchanged inventory")
    sizes = delivery["file_sizes"]
    check(sizes == x["cold_session_file_bytes"] and sum(sizes.values()) == delivery["bytes"]
          == x["cold_session_increment_bytes"] == 239985, "session packet")
    hot = sizes["head_edit.json"] + sizes["head_edit.npz"]
    check(hot == x["prepared_edit_bytes"] == 35380 and x["hot_edit_included_in_cold_total"], "nested edit")
    check(sum(sizes.values()) - hot == x["cold_session_additional_to_edit_bytes"] == 204605, "other files")
    full = sum(lengths) + x["manifest_bytes"]
    check(full == x["full_base_bytes"] and full + delivery["bytes"] == x["full_base_plus_cold_session_bytes"]
          == 403720803, "retain prior base plus session")
    return dict(verified_session=report, f32_words_changed=total("changed_float32_words"),
                byte_positions_changed=total("changed_byte_positions"), npy_bytes=total("npy_bytes"),
                hot_edit_included_bytes=hot, packet_bytes=delivery["bytes"], retained_total_bytes=full + delivery["bytes"],
                new_operating_domains=0, new_adoptions=0, production_enabled=False)


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True, separators=(",", ":"), allow_nan=False))
