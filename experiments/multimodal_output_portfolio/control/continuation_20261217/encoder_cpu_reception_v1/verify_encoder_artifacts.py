"""Inspect fixed CPU encoder originals without importing or replaying the model."""
import argparse
from fractions import Fraction
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import struct
import time
import traceback
import zipfile

REV = "f9972ac22e696a105c482202646979e33e4b5a1e"
API_SHA = "b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b"
WORKER = {"bytes": 21234, "git": "addcc972aa8efa5e0e042fc5db1e13fa235c9ec8",
          "sha256": "46569018a9ccdcddcc55a42dfec2b4060d452852fddf550470738f67d47af500"}
TF_REV = "c4c4605f961877852b89b97478536bb3a26b6fd1"
TF_PINS = {
    "__init__.py": "49fb16f2b49313c6a11e1795ec14718e7b6707ae",
    "processing_utils.py": "56bc8bb06fbc3b9f8bdd5508bae9e09e647e5268",
    "audio_utils.py": "4f4cfdd6e41f151e1e0c9a122c79b6d33a310558",
    "video_utils.py": "c35a534eb47f4f9eb68a656b98900f8a609b6e30",
    "video_processing_utils.py": "578cad3a0c2803892b7e3813805098ba96cb1e4d",
    "models/embedding_gemma2/modeling_embedding_gemma2.py": "0a3a1b0ddfd79b8945a803484f438647774e7c9a",
    "models/embedding_gemma2/processing_embedding_gemma2.py": "bb8e30a10de574acd6f34f4fdd7b95f9d4f84866",
    "models/embedding_gemma2/video_processing_embedding_gemma2.py": "edd2c4011842e683ca8a1eab86bb7f3d40fd7f46",
    "models/gemma4/feature_extraction_gemma4.py": "e1259fea2cc92e6052491ef376717c34ef3792ce",
    "models/auto/feature_extraction_auto.py": "4634829adcbcae6d2c988020ec55e9644d746e2c",
}
MODES = ("text", "image", "audio", "video")
ORDER = [(m, 0, "base") for m in MODES] + [(m, 1, "control") for m in MODES]
ORDER += [(m, 0, "repeat") for m in reversed(MODES)]
MEDIA = {str(b)+e for b in (0, 1) for e in (".txt", ".png", ".wav", ".avi")}
MEMBERS = MEDIA | {"media.json", "vectors.f32le", "forwards.jsonl", "progress.json",
                   "result.json", "artifact_manifest.json"}
ROLES = {"science_zip", "worker_receipt", "model_api", "runtime_lock", "h_status", "stdout", "stderr"}
START = time.monotonic()
REPORT = {"schema": "hepta.encoder.cpu-artifact-reception.v1", "passed": False,
          "model_imports": 0, "model_forwards": 0, "new_samples": 0,
          "generation_accepted": False, "semantic_quality_accepted": False,
          "portfolio_policy_accepted": False, "training_performed": False}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "DUPLICATE_JSON_KEY:"+key)
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def bound_file(root, row, maximum):
    name = row["path"]
    need(isinstance(name, str) and Path(name).name == name and name not in ("", ".", ".."), "FLAT_PATH")
    p = root/name
    need(not p.is_symlink() and p.is_file() and p.resolve().parent == root, "REGULAR_INPUT")
    need(type(row["bytes"]) is int and 0 <= row["bytes"] <= maximum, "INPUT_SIZE_BOUND")
    with p.open("rb") as f:
        before = os.fstat(f.fileno())
        raw = f.read(maximum+1)
        after = os.fstat(f.fileno())
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stamp(before) == stamp(after), "INPUT_CHANGED_DURING_READ")
    got = identity(raw)
    need(got["bytes"] == row["bytes"] and got["sha256"] == row["sha256"], "INPUT_IDENTITY:"+name)
    return raw


def unpack(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        items = archive.infolist()
        need(len(items) == len(MEMBERS) and {x.filename for x in items} == MEMBERS, "EXACT_ZIP_MEMBERS")
        need(all(not x.is_dir() and not x.flag_bits & 1 and x.compress_type == zipfile.ZIP_STORED
                 and 0 <= x.file_size <= 262144 for x in items), "FIXED_ZIP_FORMAT")
        need(sum(x.file_size for x in items) <= 1310720, "ZIP_EXPANSION_LIMIT")
        files = {x.filename: archive.read(x) for x in items}
    manifest = decode(files["artifact_manifest.json"])
    need(set(manifest) == MEMBERS-{"artifact_manifest.json"}, "EXACT_ARTIFACT_MANIFEST")
    for name, expected in manifest.items():
        need(identity(files[name]) == expected, "MEMBER_IDENTITY:"+name)
    need(sum(x["bytes"] for x in manifest.values()) <= 1048576, "WORKER_RAW_TOTAL")
    return files, manifest


def check_assets(result, api):
    rows = api["siblings"]
    need(api["sha"] == REV and api["private"] is False and api["gated"] is False, "PUBLIC_FIXED_MODEL")
    need(len(rows) == 15 and len({x["rfilename"] for x in rows}) == 15, "FIFTEEN_ASSETS")
    need(sum(x["size"] for x in rows) == 1525810627 and max(x["size"] for x in rows) == 1488915288, "COMPLETE_MODEL_SIZE")
    before, after = result["assets_before"], result["assets_after"]
    need(before == after and set(before) == {x["rfilename"] for x in rows}, "UNCHANGED_ASSET_MANIFEST")
    for expected in rows:
        got = before[expected["rfilename"]]
        need(set(got) == {"bytes", "sha256", "git"} and got["bytes"] == expected["size"], "ASSET_SIZE")
        need(got["sha256"] == expected["lfs"]["sha256"] if "lfs" in expected
             else got["git"] == expected["blobId"], "FIXED_ASSET_DIGEST")
    REPORT.update(asset_manifest_binding=before, large_asset_bodies_read_by_receiver=False)


def check_vectors(files):
    raw = files["vectors.f32le"]
    need(len(raw) == 12*6144, "EXACT_VECTOR_BYTES")
    lines = files["forwards.jsonl"].splitlines()
    need(len(lines) == 12 and files["forwards.jsonl"].endswith(b"\n"), "TWELVE_COMPLETE_ROWS")
    rows, vectors, norms = [], [], []
    norm_eps = Fraction.from_float(1e-5)
    for i, ((mode, bit, case), line) in enumerate(zip(ORDER, lines)):
        row = decode(line)
        need(row["index"] == i and row["modality"] == mode and row["case"] == case, "FORWARD_ORDER")
        media_name = str(bit)+{"text": ".txt", "image": ".png", "audio": ".wav", "video": ".avi"}[mode]
        need(row["media"]["file"] == media_name, "MEDIA_SELECTION")
        need(all(row["media"].get(k) == v for k, v in identity(files[media_name]).items()), "MEDIA_BINDING")
        ids, mask = row["input_ids"], row["attention_mask"]
        need(len(ids) == len(mask) == 1 and 1 <= len(ids[0]) <= 1024
             and len(mask[0]) == len(ids[0]) and all(type(v) is int and v >= 0 for v in ids[0])
             and set(mask[0]) <= {0, 1} and sum(mask[0]) > 0, "INPUT_IDS_MASK")
        need(row["hidden_shape"] == [1, len(ids[0]), 768], "HIDDEN_SHAPE")
        special = {"text": set(), "image": {"pixel_values", "image_position_ids"},
                   "audio": {"input_features", "input_features_mask"},
                   "video": {"pixel_values_videos", "video_position_ids", "num_frames_per_video"}}[mode]
        need(special <= set(row["inputs"]) and len({"pixel_values", "pixel_values_videos", "input_features"}
             & set(row["inputs"])) == int(mode != "text"), "MODALITY_INPUT")
        need(row["tower_calls"] == {"vision": int(mode in ("image", "video")),
             "audio": int(mode == "audio"), "language": 1}, "TOWER_COUNTS")
        if mode == "video":
            need(row["video_metadata_returned"] is True and row["media"]["fps"] == 2.0
                 and row["media"]["pts_seconds"] == [0, .5, 1, 1.5], "VIDEO_TIME")
        if mode == "audio":
            need(row["media"]["sampling_rate"] == row["media"]["samples"] == 16000, "AUDIO_TIME")
        need(row["vector_offset"] == i*6144 and row["vector_bytes"] == 6144, "VECTOR_RANGE")
        block = raw[i*6144:(i+1)*6144]
        need(hashlib.sha256(block).hexdigest() == row["vector_sha256"], "VECTOR_ROW_SHA")
        floats = struct.unpack("<1536f", block)
        need(all(math.isfinite(x) for x in floats) and any(x != 0 for x in floats[:768]), "FINITE_NONZERO_VECTORS")
        exact = tuple(Fraction.from_float(x) for x in floats[768:])
        squared_norm = sum((x*x for x in exact), Fraction())
        need((1-norm_eps)**2 <= squared_norm <= (1+norm_eps)**2, "EXACT_UNIT_NORM_BOUND")
        norms.append(rational(squared_norm))
        rows.append(row)
        vectors.append(exact)
    comparisons = {}
    for mode in MODES:
        a, b, c = [next(i for i, (m, _, t) in enumerate(ORDER) if m == mode and t == case)
                   for case in ("base", "repeat", "control")]
        repeat = max(abs(x-y) for x, y in zip(vectors[a], vectors[b]))
        need(repeat <= Fraction.from_float(1e-6), "EXACT_REPEAT_TOLERANCE")
        need(rows[a]["media"] == rows[b]["media"] and rows[a]["inputs"] == rows[b]["inputs"], "REPEAT_INPUT_IDENTITY")
        need(rows[a]["media"]["sha256"] != rows[c]["media"]["sha256"] and rows[a]["inputs"] != rows[c]["inputs"], "CONTROL_INPUT_CHANGED")
        distance2 = sum(((x-y)**2 for x, y in zip(vectors[a], vectors[c])), Fraction())
        cosine = sum((x*y for x, y in zip(vectors[a], vectors[c])), Fraction())
        comparisons[mode] = {"repeat_max_abs_exact": rational(repeat),
                             "control_squared_distance_exact": rational(distance2),
                             "control_dot_exact": rational(cosine), "control_separation_required": False}
    REPORT.update(forward_rows=12, vector_bytes=len(raw), unit_squared_norms_exact=norms,
                  comparisons=comparisons, raw_tensor_bodies_received=False,
                  hidden_state_bodies_received=False, raw_media_decoded_independently=False)


def main(args):
    root = args.manifest.parent.resolve()
    raw = args.manifest.read_bytes()
    need(len(raw) <= 65536 and hashlib.sha256(raw).hexdigest() == args.manifest_sha256, "FROZEN_INPUT_MANIFEST")
    manifest = decode(raw)
    need(manifest["schema"] == "hepta.encoder.reception-inputs.v1" and set(manifest["files"]) == ROLES, "RECEPTION_ROLES")
    inputs = {role: bound_file(root, row, 1572864 if role == "science_zip" else 2097152)
              for role, row in manifest["files"].items()}
    need(sum(map(len, inputs.values())) <= 6291456, "ALL_INPUTS_BOUND")
    status, receipt = decode(inputs["h_status"]), decode(inputs["worker_receipt"])
    need(status["job_id"] == manifest["job_id"] and status["state"] == "succeeded"
         and status["exit_code"] == 0 and status["timed_out"] is False
         and status["output_complete"] is True and status["terminal_publication_confirmed"] is True, "ACTUAL_OUTER_SUCCESS")
    for name in ("stdout", "stderr"):
        need(status["log_bytes"][name] == {"seen": len(inputs[name]), "stored": len(inputs[name])}
             and status["log_synced"][name] is True and status["log_truncated"][name] is False
             and status["log_errors"][name] is None, "COMPLETE_LOG:"+name)
    need(decode(inputs["stdout"].splitlines()[-1]) == {"exit_code": 0, "forwards": 12,
         "encoder_numerical_gate_passed": True}, "WORKER_FINAL_LINE")
    need(receipt["exit_code"] == 0 and receipt["forwards"] == 12
         and receipt["encoder_numerical_gate_passed"] is True
         and receipt["bundle"] == identity(inputs["science_zip"]), "WORKER_BUNDLE_BINDING")
    flags = ("generation_accepted", "semantic_quality_accepted", "portfolio_policy_accepted")
    need(all(receipt.get(k) is False for k in flags), "NO_EXPANDED_ACCEPTANCE")
    files, member_manifest = unpack(inputs["science_zip"])
    result, lock = decode(files["result.json"]), decode(inputs["runtime_lock"])
    need(result["schema"] == "hepta.encoder.four-input-cpu-science.v1" and result["source"] == WORKER
         and result["revision"] == REV and result["forwards"] == 12
         and result["encoder_numerical_gate_passed"] is True, "FIXED_COMPLETED_SCIENCE")
    need(all(result.get(k) is False for k in flags+("training_performed", "model_downloaded")), "FIXED_SCIENCE_SCOPE")
    need(hashlib.sha256(inputs["model_api"]).hexdigest() == API_SHA and len(inputs["model_api"]) == 6684, "FIXED_API_BYTES")
    check_assets(result, decode(inputs["model_api"]))
    need(lock["schema"] == "hepta.encoder.environment-lock.v1" and result["environment"] == lock["packages"]
         and result["runtime_lock_sha256"] == hashlib.sha256(inputs["runtime_lock"]).hexdigest(), "ENVIRONMENT_BINDING")
    need(lock["transformers_commit"] == TF_REV and lock["packages"]["transformers"] == "5.19.0"
         and set(result["transformers_sources"]) == set(TF_PINS)
         and all(result["transformers_sources"][name]["git"] == expected for name, expected in TF_PINS.items()), "FIXED_TRANSFORMERS_SOURCES")
    backend = result["backend"]
    need(backend["device"] == "cpu" and backend["cuda"] is None and backend["gpu_operations"] == 0
         and backend["cpu_threads"] == backend["interop_threads"] == 1
         and result["environment"]["torch"] == "2.14.1+cpu"
         and result["environment"]["torchvision"] == "0.29.2+cpu", "CPU_ONLY_BACKEND")
    media = decode(files["media.json"])
    need(set(media) == MEDIA and all(identity(files[n]) == media[n] for n in MEDIA), "EIGHT_ORIGINAL_MEDIA")
    check_vectors(files)
    REPORT.update(passed=True, job_id=manifest["job_id"], input_manifest=identity(raw),
                  original_inputs=manifest["files"], science_members=member_manifest,
                  worker_resource_observations={k: result[k] for k in ("cpu_seconds", "elapsed_seconds", "maxrss_bytes_linux")},
                  scope="Fixed twelve CPU forward originals; no natural semantic or portfolio acceptance.",
                  provenance="Root pins original tool records; this reader checks bytes, not remote service authentication.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    code = 1
    try:
        need(args.manifest.is_absolute() and args.report.is_absolute() and not args.report.exists(), "FRESH_ABSOLUTE_RECEPTION")
        main(args)
        code = 0
    except BaseException as exc:
        REPORT.update(error=repr(exc), traceback=traceback.format_exc())
    finally:
        use = resource.getrusage(resource.RUSAGE_SELF)
        REPORT.update(receiver_cpu_seconds=use.ru_utime+use.ru_stime,
                      receiver_wall_seconds=time.monotonic()-START,
                      receiver_maxrss_bytes_linux=use.ru_maxrss*1024)
        raw = (json.dumps(REPORT, sort_keys=True, ensure_ascii=False, allow_nan=False)+"\n").encode()
        need(len(raw) <= 262144, "RECEPTION_REPORT_LIMIT")
        with args.report.open("xb") as f:
            f.write(raw)
        print(json.dumps({"passed": REPORT["passed"], "exit_code": code, "report": identity(raw)}))
    raise SystemExit(code)
