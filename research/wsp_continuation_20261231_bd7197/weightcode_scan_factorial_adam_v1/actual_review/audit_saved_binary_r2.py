"""Saved-artifact verification only; never imports the scientific program or NumPy.
No model forward, optimizer, label reconstruction, data generation or RNG.
"""
from __future__ import annotations
import argparse, ast, hashlib, io, json, math, os, struct, sys, time, zipfile
from pathlib import Path

EXPECTED_ARCHIVE = "647b3763c4506fbd070176e8b7a2961b96211392dae749fe2c0a8a0ca46f7a7b"
EXPECTED_RESULT = "ed9dae25984ddeee9f555bade92827d73ef48307ecf93997e79fb6fd0bf7885f"
EXPECTED_CONFIG = "075b1724a76d13e3c04c83cf9aa7f36ee3e931c8ad45f417a80f1204661f4f3d"
EXPECTED_REVIEW = "d9d360577ae7be8aa4839d16af6c45ba090af760f374f8bcc1f8317875ada2de"
checks = []
def check(name, condition):
    checks.append({"name": name, "pass": bool(condition)})
    if not condition:
        raise AssertionError(name)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def desc(raw):
    return {"bytes": len(raw), "sha256": digest(raw)}

def arrays(raw):
    answer = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        check("npz_unique_names", len(set(names)) == len(names))
        for name in names:
            check("plain_npy_name", name.endswith(".npy") and "/" not in name)
            data = archive.read(name)
            check("npy_magic", data[:6] == b"\x93NUMPY")
            version = tuple(data[6:8])
            check("npy_version", version in ((1, 0), (2, 0)))
            width = 2 if version == (1, 0) else 4
            length = int.from_bytes(data[8:8 + width], "little")
            start = 8 + width + length
            header = ast.literal_eval(data[8 + width:start].decode("ascii"))
            check("npy_header_keys", set(header) == {"descr", "fortran_order", "shape"})
            check("npy_c_order", header["fortran_order"] is False)
            shape = header["shape"]
            check("npy_positive_shape", isinstance(shape, tuple) and
                  all(type(n) is int and n > 0 for n in shape))
            dtype = header["descr"]
            check("npy_fixed_dtypes", dtype in ("<f4", "|i1"))
            size = math.prod(shape)
            payload = data[start:]
            check("npy_exact_payload", len(payload) == size * (4 if dtype == "<f4" else 1))
            answer[name[:-4]] = {"dtype": dtype, "shape": list(shape),
                                 "payload": payload, "payload_sha256": digest(payload)}
    return answer

def coordinate_digest(items):
    h = hashlib.sha256()
    for key in sorted(items):
        a = items[key]
        for v in (key.encode(), a["dtype"].encode(),
                  ",".join(str(n) for n in a["shape"]).encode()):
            h.update(v); h.update(b"\0")
        h.update(a["payload"])
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    started = time.monotonic()
    root = Path(args.root)
    raw = (root / "EVIDENCE_ACTUAL_FACTORIAL_ADAM_v1.zip").read_bytes()
    check("archive_original_identity", len(raw) == 358629 and digest(raw) == EXPECTED_ARCHIVE)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        check("archive_unique_50_members", len(names) == len(set(names)) == 50)
        check("archive_plain_relative_members", all(not n.startswith("/") and
              ".." not in n.split("/") for n in names))
        # read() verifies the ZIP CRC for every member.
        members = {n: archive.read(n) for n in names}
    result = json.loads(members["outputs/RESULT.json"])
    check("result_original_identity", digest(members["outputs/RESULT.json"]) == EXPECTED_RESULT)
    manifest = json.loads(members["ARTIFACT_MANIFEST.json"])
    table = {x["relative_path"]: x for x in manifest["files"]}
    check("manifest_exact_48_members", len(table) == len(manifest["files"]) == 48 and
          set(table) == set(members) - {"ARTIFACT_MANIFEST.json", "OWNER_TERMINAL.json"})
    for name, item in table.items():
        check("manifest_bytes:" + name, desc(members[name]) ==
              {"bytes": item["bytes"], "sha256": item["sha256"]})
    config_raw = (root / "ACTUAL_RUN_CONFIG.json").read_bytes()
    review_raw = (root / "ACTUAL_FINAL_SOURCE_REVIEW.json").read_bytes()
    provider_raw = (root / "ACTUAL_PROVIDER_TERMINAL.json").read_bytes()
    check("config_original_identity", len(config_raw) == 2767 and digest(config_raw) == EXPECTED_CONFIG)
    check("final_review_original_identity", len(review_raw) == 4170 and digest(review_raw) == EXPECTED_REVIEW)
    config, final_review, provider = map(json.loads, (config_raw, review_raw, provider_raw))
    check("root_admission", config["execution_admitted"] is True and
          final_review["scientific_execution_admitted"] is True and final_review["review_pass"] is True)
    check("admission_result_bindings", result["config"]["sha256"] == EXPECTED_CONFIG and
          result["final_review"]["sha256"] == EXPECTED_REVIEW and
          result["source_freeze"]["sha256"] == final_review["source_freeze_sha256"] and
          result["input_freeze"]["sha256"] == final_review["input_freeze_sha256"])
    check("source_independent_review", final_review["independent_review_sha256"] ==
          "32a8a1cbc983c0a7dc9dde5d649979c773ba260aa1f019d0baad80e0ec0f0249")
    check("provider_terminal_projection", provider["job_id"] == "1a2d0b2fb2b-5600-1b1" and
          provider["state"] == "succeeded" and provider["exit_code"] == 0 and
          all(provider[k] is True for k in ("output_complete", "output_durable",
                  "terminal_publication_confirmed", "audit_recorded")) and
          provider["timed_out"] is False and provider["cancelled"] is False and
          provider["automatic_retry"] is False and
          all(provider["log_synced"].values()) and not any(provider["log_truncated"].values()) and
          all(v is None for v in provider["log_errors"].values()))
    check("provider_owner_job", provider["job_id"] in json.loads(members["OWNER_TERMINAL.json"])
          ["actual_cgroup"]["path"])
    policies = result["factorial"] + result["adam"]
    check("16_fixed_policy_records", len(policies) == 16 and len({x["tag"] for x in policies}) == 16)
    coordinates = {}
    coordinate_summary = []
    fields = {"tok_emb_jump": [128], "head_jump": [128], "bias_jump": [1]}
    for row in policies:
        tag = row["tag"]; name = "outputs/" + tag + ".coordinates.npz"
        item = arrays(members[name]); coordinates[tag] = item
        check("coordinate_schema:" + tag, set(item) == set(fields) and all(
            item[k]["dtype"] == "<f4" and item[k]["shape"] == fields[k] for k in item))
        check("coordinate_finite:" + tag, all(
            ((u >> 23) & 255) != 255 for a in item.values()
            for (u,) in struct.iter_unpack("<I", a["payload"])))
        check("coordinate_canonical_hash:" + tag,
              coordinate_digest(item) == row["coordinate_archive"]["coordinate_content_sha256"])
        check("coordinate_archive_binding:" + tag,
              desc(members[name]) == {k: row["coordinate_archive"]["file"][k] for k in ("bytes", "sha256")})
    base = coordinates["factorial_000"]
    child = coordinates["factorial_111"]
    for row in policies:
        tag = row["tag"]; item = coordinates[tag]
        words_changed = 0; numerical_changed = 0
        for key in fields:
            current_bytes = item[key]["payload"]; original_bytes = base[key]["payload"]
            words_changed += sum(a != b for a, b in zip(
                struct.iter_unpack("<I", current_bytes), struct.iter_unpack("<I", original_bytes)))
            numerical_changed += sum(a != b for a, b in zip(
                struct.iter_unpack("<f", current_bytes), struct.iter_unpack("<f", original_bytes)))
        check("changed_coordinate_count:" + tag,
              words_changed == numerical_changed == row["changed_coordinates"])
        if tag.startswith("factorial_"):
            bits = row["bits_EHB"]
            for j, key in enumerate(("tok_emb_jump", "head_jump", "bias_jump")):
                check("factorial_exact_substitution:" + tag + ":" + key,
                      item[key]["payload"] == (child if bits[j] == "1" else base)[key]["payload"])
        coordinate_summary.append({"tag": tag, "changed_f32_words": words_changed,
              "changed_numerical_coordinates": numerical_changed, "canonical_coordinate_sha256": coordinate_digest(item)})
    prediction = arrays(members["outputs/predictions.npz"])
    tags = ["base"] + [x["tag"] for x in policies if x["tag"] != "factorial_000"]
    expected_names = {tag + "_" + part for tag in tags for part in ("new", "old")}
    check("prediction_32_array_schema", set(prediction) == expected_names and len(prediction) == 32)
    prediction_summary = []
    for tag in tags:
        for part, n in (("new", 2568), ("old", 1000)):
            key = tag + "_" + part; a = prediction[key]
            check("prediction_shape:" + key, a["dtype"] == "|i1" and a["shape"] == [n, 59])
            values = a["payload"]; base_values = prediction["base_" + part]["payload"]
            check("prediction_range:" + key, all(v < 7 for v in values))
            diff_tokens = sum(x != y for x, y in zip(values, base_values))
            diff_rows = sum(values[i:i+59] != base_values[i:i+59] for i in range(0, len(values), 59))
            prediction_summary.append({"name": key, "rows": n, "positions_including_ignored": n*59,
               "changed_positions_vs_base_including_ignored": diff_tokens,
               "changed_rows_vs_base_including_ignored": diff_rows,
               "payload_sha256": a["payload_sha256"]})
    check("prediction_archive_binding", desc(members["outputs/predictions.npz"]) ==
          {k: result["prediction_archive"]["file"][k] for k in ("bytes", "sha256")})
    check("prediction_canonical_hash", coordinate_digest(prediction) ==
          result["prediction_archive"]["canonical_sha256"])
    output = {"schema": "hepta.weightcode.scan.saved-binary-review-checks.v1",
       "all_checks_pass": True, "checks": checks,
       "archive": desc(raw), "all_50_member_descriptors": {n: desc(v) for n,v in members.items()},
       "manifest_members_checked": 48, "original_text_members": 33,
       "npz_members_decoded": 17, "coordinate_arrays_decoded": 48,
       "coordinate_f32_words_decoded": 4112, "prediction_arrays_decoded": 32,
       "prediction_positions_decoded": 3368192,
       "coordinate_summaries": coordinate_summary, "prediction_bit_summaries": prediction_summary,
       "config": desc(config_raw), "final_source_review": desc(review_raw),
       "provider_terminal_projection": desc(provider_raw),
       "provider_receipt_scope": "root-preserved projection of authoritative provider result; launch_nonce omitted; no fresh H query",
       "not_revalidated": [
          "Full803975-word checkpoints and fixed-coordinate equality outside the257 archived words: source/actual worker assertions, not reconstructed here.",
          "Gold labels/masks are absent from predictions.npz; EM/token accuracy remain source-and-saved-text checked, not recomputed against labels.",
          "Changed prediction positions include ignored/padding positions and must not be read as changed correct or incorrect labels.",
          "No rerun of forward, original loss, gradient, Adam, official test_rows or parity."
       ],
       "review_execution": {"python": sys.version, "stdlib_only": True,
           "elapsed_before_output_fsync_s": time.monotonic()-started,
           "new_model_forwards": 0, "new_fits": 0, "new_backward": 0,
           "new_optimizer_updates": 0, "new_RNG_calls": 0, "H_calls": 0}}
    target = Path(args.output); target.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(output, ensure_ascii=False, indent=2) + "\n").encode()
    with target.open("xb") as f:
        f.write(encoded); f.flush(); os.fsync(f.fileno())
    check_bytes = target.read_bytes()
    if check_bytes != encoded: raise RuntimeError("output readback mismatch")
    print(json.dumps({"status": "passed", "checks": len(checks), "output": str(target), **desc(encoded),
        "new_model_or_training_calls": 0}))
if __name__ == "__main__":
    main()

