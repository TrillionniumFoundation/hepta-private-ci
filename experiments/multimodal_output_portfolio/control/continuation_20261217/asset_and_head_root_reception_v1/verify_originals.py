"""Independent original-data reception checks; no network, model or candidate execution."""
import hashlib, json
from pathlib import Path

BASE = Path("/dev/shm/hepta-ndu-runtime-publication")
OUT = Path("/dev/shm/hepta-ndu-environment-publication")
checks = 0

def need(ok, label):
    global checks
    checks += 1
    if not ok:
        raise ValueError(label)

def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def pins(root, rows, name_key="path"):
    for row in rows:
        name = row[name_key]
        need(not Path(name).is_absolute() and ".." not in Path(name).parts, "safe original name")
        raw = (root / name).read_bytes()
        need(all(ident(raw)[k] == row[k] for k in ("bytes", "sha256", "git")), "original identity " + name)

def original_read(path, stdout, stderr, job):
    x = json.loads(path.read_bytes())
    need(x["job_id"] == job, "actual read job")
    for name, raw in (("stdout", stdout), ("stderr", stderr)):
        r = x[name]
        need(r["offset"] == 0 and r["next_offset"] == len(raw) and r["size"] == len(raw) and r["eof"] is True, "complete original log")
        need(bytes.fromhex(r["bytes_hex"]) == raw == r["text"].encode(), "raw hex/text identity")

a = BASE / "asset_v6_failure_actual_1a28a3e2d7b"
ad = json.loads((a / "DELIVERY.json").read_bytes())
pins(a, ad["files"])
need(len(ad["files"]) == 35 and sum(x["bytes"] for x in ad["files"]) == 160687, "35 original payloads")
raw = (a / "asset_stage_v1/asset_receipt.json").read_bytes()
ar = json.loads(raw)
original_read(a / "raw_h/readonly_v6_asset_after_fence_read_001.original.txt", raw, b"", "1a28a3e2d7b-774e-5fc8")
st = json.loads((a / "raw_h/readonly_v6_asset_after_fence_status_003.original.txt").read_bytes())
need(st["job_id"] == "1a28a3e2d7b-774e-5fc8" and st["state"] == "failed" and st["exit_code"] == 1, "actual failure")
need(all(st[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed")), "durable terminal")
need(st["timed_out"] is False and st["cancelled"] is False and st["log_bytes"]["stdout"] == {"seen":7696,"stored":7696}, "original terminal counts")
need(len(ar["assets"]) == 8 and sum(x["complete"] is True for x in ar["assets"]) == 7, "attempted/completed distinction")
need(ar["assets_verified"] is False and ar["model_loaded"] is False and ar["encoder_accepted"] is False, "no false model admission")
w = ar["assets"][-1]
need(w["expected_bytes"] == 1488915288 and w["streamed_bytes_before_exception"] == 524178767 and w["retained_partial_identity_verified"] is False, "short body not verified partial")
api = json.loads((a / "asset_stage_v1/model_api.original.json").read_bytes())
apirows = {x["rfilename"]: x for x in api["siblings"]}
need(api["sha"] == ar["revision"] == "f9972ac22e696a105c482202646979e33e4b5a1e", "fixed model revision")
for n, row in enumerate(ar["assets"], 1):
    need(json.loads((a / ("asset_stage_v1/asset_%02d.json" % n)).read_bytes()) == row, "per-asset original")
    if row["complete"]:
        x = ident((a / "model" / row["file"]).read_bytes())
        need(all(x[k] == row[k] for k in x), "completed asset original")
        need(x["git"] == apirows[row["file"]]["blobId"] and x["bytes"] == apirows[row["file"]]["size"], "fixed API asset")
for name in ("original_files", "completed_small_files"):
    r = json.loads((a / ("raw_h/readonly_v6_asset_after_fence_" + name + ".original.txt")).read_bytes())
    need(r["truncated"] is False and r["atomic_snapshot"] is False, "accurate read scope")
    for f in r["files"]:
        rel = f["path"].split("/ndu-embeddinggemma2-cpu-20261218-v6/", 1)[1]
        actual = (a / rel).read_bytes()
        need(f["eof"] is True and f["text"].encode() == actual and f["size"] == len(actual) and f["sha256"] == ident(actual)["sha256"], "complete file transport")

h = BASE / "epic16_head_final_terminal"
hd = json.loads((h / "DELIVERY.json").read_bytes())
pins(h, hd["additional_files"])
old = BASE / "epic16_video_head_v1/actual_1a28a215fe3"
od = json.loads((old / "RECEPTION_DELIVERY.json").read_bytes())
pins(old, od["raw_objects"], "name")
hr = (old / "STDOUT.original.json").read_bytes()
original_read(old / "PROCESS_READ_000.original.json", hr, b"", "1a28a215fe3-774e-5ed0")
exraw = (h / "records/exit.json").read_bytes()
ex, witness, started = json.loads(exraw), json.loads((h / "records/exit.witness.json").read_bytes()), json.loads((h / "records/started.json").read_bytes())
need(witness["exit_sha256"] == ident(exraw)["sha256"], "exact exit witness")
need(all(x["job_id"] == "1a28a215fe3-774e-5ed0" and x["launch_nonce"] == "9960aa3b4ed975143759b306b326cee1" for x in (ex, witness, started)), "same original launch")
need(ex["exit_code"] == 0 and ex["timed_out"] is False and ex["cancelled"] is False and ex["output_complete"] is True and ex["output_durable"] is True, "HEAD terminal success")
need(ex["log_bytes"] == {"stderr":{"seen":0,"stored":0},"stdout":{"seen":14206,"stored":14206}}, "HEAD complete logs")
hb = json.loads(hr)
need(len(hb["responses"]) == 16 and hb["metadata_gate_passed"] is True and hb["http_body_read_calls"] == 0, "metadata only")
need(sum(x["content_length_bytes"] for x in hb["responses"]) == 1956384776, "fixed advertised total")
need(all(x["status"] == 200 and x["final_url"] == x["original_url"] and x["redirects"] == [] and x["response_body_read"] is False for x in hb["responses"]), "actual fixed HEAD responses")
result = {"schema":"hepta.root.asset-failure-and-head-reception.v1","checks_passed":checks,"asset_original_files":35,"asset_failure_confirmed":True,"model_assets_verified":False,"partial_read_or_hashed":False,"HEAD_additional_original_files":19,"HEAD_previous_raw_objects":7,"HEAD_metadata_and_terminal_verified":True,"GET_result_inferred":False,"candidate_model_or_science_executed":False,"atomic_remote_snapshot_claimed":False}
(OUT / "asset_v6_failure_and_head_root_verification.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
print(json.dumps(result, sort_keys=True))
