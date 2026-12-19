"""ROOT inspection of complete originals. No candidate imports or execution."""
import base64
import hashlib
import json
import math
from pathlib import Path
import struct
import zipfile

P = Path("/dev/shm/hepta-ndu-repo-audit-publication/first12_v2_actual_1a28af3f5d1")
O = Path("/tmp/hepta-ndu-root-20261218-recovered")
checks = []
def need(ok, label):
    if not ok:
        raise AssertionError(label)
    checks.append(label)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def git(b):
    return hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest()
def ident(b):
    return {"bytes": len(b), "sha256": sha(b), "git": git(b)}
def unwrap(r):
    need(not r.get("isError"), "normal tool read not error")
    return json.loads(r["content"][0]["text"])

d = json.loads((P / "DELIVERY.json").read_bytes())
need(git((P / "DELIVERY.json").read_bytes()) == "23b194b4f3eed6ab3f0718842701c082dbb51d7b", "exact delivery")
bundle = (P / "encoder_bundle.zip").read_bytes()
need(ident(bundle) == {"bytes": 211272, "sha256": "dd872a5759bff4989e279e5ed537f09f3323d175596ce77f19b34bbd90ed9e3a", "git": "29ecf6db2b8c8c01e9f05fc378d555dab30cadc0"}, "complete original ZIP")
with zipfile.ZipFile(P / "encoder_bundle.zip") as z:
    need(len(z.namelist()) == len(set(z.namelist())) == 14, "14 unique members")
    need(z.testzip() is None, "every member CRC")
    mem = {n: z.read(n) for n in z.namelist()}
need(sum(map(len, mem.values())) == 209940, "complete uncompressed bytes")
manifest = json.loads(mem["artifact_manifest.json"])
need(set(manifest) == set(mem) - {"artifact_manifest.json"}, "13 manifest entries exhaustive")
for n, r in manifest.items():
    need(ident(mem[n]) == r, "ZIP identity " + n)
payload = {}
for r in d["files"]:
    n = r["name"]
    b = mem[n[10:]] if n.startswith("originals/") else (P / n).read_bytes()
    need(len(b) == r["bytes"] and sha(b) == r["sha256"] and git(b) == r["git_blob_sha"], "complete delivered bytes " + n)
    payload[n] = b
need(len(payload) == d["payload_count"] == 30 and sum(map(len, payload.values())) == d["payload_bytes"] == 943754, "30 delivered files byte total")
h = json.loads(payload["H_READ_ORIGINALS.json"])["raw_tool_outputs"]
status = unwrap(h["status2"])
need(status["job_id"] == "1a28af3f5d1-774e-6582" and status["state"] == "succeeded" and status["exit_code"] == 0, "authoritative job success")
need(all(status[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed")), "complete durable terminal")
need(all(status[k] is False for k in ("automatic_retry", "cancelled", "timed_out")), "no timeout cancellation retry")
info = unwrap(h["info_zip"])
need(info["size"] == len(bundle) and info["sha256"] == sha(bundle), "remote complete ZIP info")
chunks = []
for off, label in [(0, "zip_raw_0"), (65536, "zip_raw_65536"), (131072, "zip_raw_131072"), (196608, "zip_raw_196608_followup")]:
    r = unwrap(h[label]); b = base64.b64decode(r["data_base64"], validate=True)
    need(r["version"] == info["version"] and r["path"] == info["path"] and r["size"] == len(bundle), "same immutable ZIP version " + str(off))
    need(r["offset"] == off and r["next_offset"] == off + len(b) and sha(b) == r["chunk_sha256"], "page cursor digest " + str(off))
    need(b == bundle[off:off + len(b)] and r["eof"] == (off + len(b) == len(bundle)), "full page bytes " + str(off))
    chunks.append(b)
need(b"".join(chunks) == bundle, "all original pages reconstruct ZIP")
need(h["zip_raw_196608"].get("isError") is True, "failed tail transport retained")
for il, bl, n in [("info_receipt", "binary_receipt", "encoder_receipt.json"), ("info_result", "binary_result", "originals/result.json"), ("info_worker.py", "binary_worker.py", "worker.py"), ("info_model_api.original.json", "binary_model_api.original.json_followup", "model_api.original.json"), ("info_runtime_lock.original.json", "binary_runtime_lock.original.json", "runtime_lock.original.json")]:
    meta = unwrap(h[il]); r = unwrap(h[bl]); b = base64.b64decode(r["data_base64"], validate=True)
    need(r["version"] == meta["version"] and r["path"] == meta["path"] and r["size"] == meta["size"], "normal immutable source/result " + n)
    need(r["offset"] == 0 and r["next_offset"] == len(b) == meta["size"] and r["eof"], "whole source/result read " + n)
    need(b == payload[n] and sha(b) == meta["sha256"] == r["chunk_sha256"], "normal source/result bytes " + n)
for stream in ("stdout", "stderr"):
    target = payload[stream + ".original"]; covered = bytearray(len(target))
    for label in ("logs0", "logs1", "logs2"):
        r = unwrap(h[label]); need(r["job_id"] == status["job_id"], "logs same job " + label)
        part = r[stream]; b = bytes.fromhex(part["bytes_hex"]); off = part["offset"]
        need(part["next_offset"] == off + len(b) and b == target[off:off + len(b)], "lossless log range " + label + "/" + stream)
        covered[off:off + len(b)] = bytes([1]) * len(b)
    need(all(covered) and len(target) == status["log_bytes"][stream]["stored"] == status["log_bytes"][stream]["seen"], "full original log " + stream)
    need(not status["log_truncated"][stream] and status["log_synced"][stream] and status["log_errors"][stream] is None, "durable log " + stream)
r = json.loads(mem["result.json"]); receipt = json.loads(payload["encoder_receipt.json"])
bound = json.loads(payload["BOUND.original.json"]); req = json.loads(payload["PROCESS.original.json"])
lock = json.loads(payload["runtime_lock.original.json"]); api = json.loads(payload["model_api.original.json"])
need(bound["process"] == req and req["timeout_seconds"] == 600 and req["memory_max_bytes"] == 12884901888 and req["cpu_quota_percent"] == 100 and req["nice"] == 5, "original admitted request resources")
need(receipt["bundle"] == ident(bundle) and r["source"] == ident(payload["worker.py"]), "result source and receipt ZIP")
need(r["runtime_lock_sha256"] == sha(payload["runtime_lock.original.json"]), "actual runtime lock")
need(r["environment"] == lock["packages"] and r["transformers_sources"] == lock["transformers_sources"], "39 packages and ten source pins")
need(api["sha"] == r["revision"] == "f9972ac22e696a105c482202646979e33e4b5a1e", "fixed model revision")
objects = {x["relative_path"]: {"bytes": x["bytes"], "sha256": x["sha256"], "git": x["git_blob"]} for x in bound["assembly"]["objects"]}
need(r["assets_before"] == r["assets_after"] == objects and len(objects) == 15, "15 model identities stable")
need(r["backend"]["device"] == "cpu" and r["backend"]["cpu_threads"] == r["backend"]["interop_threads"] == 1 and r["gpu_operations"] == 0, "CPU single-thread reported")
for k in ("generation_accepted", "semantic_quality_accepted", "portfolio_policy_accepted"):
    need(r[k] is receipt[k] is False, "acceptance remains false " + k)
need(r["training_performed"] is False and r["model_downloaded"] is False, "no training or download claim")
need(r["forwards"] == receipt["forwards"] == 12 and r["encoder_numerical_gate_passed"] is receipt["encoder_numerical_gate_passed"] is True, "12 actual successful numerical forwards")
need(json.loads(payload["stdout.original"]) == {"exit_code": 0, "forwards": 12, "encoder_numerical_gate_passed": True}, "actual stdout")
rows = [json.loads(x) for x in mem["forwards.jsonl"].splitlines()]
need(len(rows) == 12 and len(mem["vectors.f32le"]) == 73728, "12 raw vector records")
expected = [(m, "base") for m in ("text", "image", "audio", "video")] + [(m, "control") for m in ("text", "image", "audio", "video")] + [(m, "repeat") for m in ("video", "audio", "image", "text")]
vectors = {}
for i, row in enumerate(rows):
    need(row["index"] == i and (row["modality"], row["case"]) == expected[i], "fixed forward order " + str(i))
    need(row["vector_offset"] == i * 6144 and row["vector_bytes"] == 6144, "vector range " + str(i))
    b = mem["vectors.f32le"][i * 6144:(i + 1) * 6144]
    need(sha(b) == row["vector_sha256"], "vector whole digest " + str(i))
    vals = struct.unpack("<1536f", b)
    need(all(math.isfinite(x) for x in vals), "all F32 finite " + str(i))
    pool, unit = vals[:768], vals[768:]; norm = math.sqrt(math.fsum(x*x for x in pool))
    need(norm > 0 and abs(math.sqrt(math.fsum(x*x for x in unit)) - 1) <= 1e-5, "positive pool unit norm " + str(i))
    need(max(abs(x/norm-y) for x,y in zip(pool,unit)) < 2e-7, "normalization record consistent " + str(i))
    med = row["media"]; need(ident(mem[med["file"]]) == {k: med[k] for k in ("bytes", "sha256", "git")}, "media full bytes " + str(i))
    m = row["modality"]; need(row["tower_calls"] == {"vision": int(m in ("image","video")), "audio": int(m=="audio"), "language": 1}, "physical tower calls " + str(i))
    need(row["hidden_shape"] == [1,len(row["input_ids"][0]),768] and row["video_metadata_returned"] == (m=="video"), "hidden shape video metadata " + str(i))
    for k in ("input_ids","attention_mask"):
        v = row[k][0]; binput = struct.pack("<"+"q"*len(v),*v); desc=row["inputs"][k]
        need(desc["dtype"]=="torch.int64" and desc["shape"]==[1,len(v)] and sha(binput)==desc["sha256"], "recorded integer tensor " + k+"/"+str(i))
    vectors[(m,row["case"])] = (row,b,unit)
derived=[]
for m in ("text","image","audio","video"):
    rb,bb,ub=vectors[(m,"base")]; rr,br,ur=vectors[(m,"repeat")]; rc,bc,uc=vectors[(m,"control")]
    need(bb==br and rb["inputs"]==rr["inputs"] and rb["media"]==rr["media"], "full 6144-byte bit repeat "+m)
    need(bb!=bc and rb["inputs"]!=rc["inputs"] and rb["media"]["sha256"]!=rc["media"]["sha256"], "distinct control "+m)
    cosine=math.fsum(x*y for x,y in zip(ub,uc)); l2=math.sqrt(math.fsum((x-y)**2 for x,y in zip(ub,uc)))
    need(abs(cosine-r["comparisons"][m]["control_cosine"])<1e-12 and abs(l2-r["comparisons"][m]["control_l2"])<1e-7 and r["comparisons"][m]["repeat_max_abs"]==0,"comparison arithmetic "+m)
    derived.append({"modality":m,"forward_seconds":[a["elapsed_seconds"] for a in rows if a["modality"]==m],"control_cosine_float64":cosine,"control_l2_float64":l2})
forward_sum=math.fsum(a["elapsed_seconds"] for a in rows)
need(0<forward_sum<r["elapsed_seconds"]<540<req["timeout_seconds"],"actual elapsed within deadline")
need(r["cpu_seconds"]==111.485997 and r["maxrss_bytes_linux"]==5148684288,"original CPU and peak RSS retained")
report={"schema":"hepta.root.first12-v2.original-byte-reception.v1","all_checks_passed":True,"checks_count":len(checks),"checks":checks,"original_delivery_git":"23b194b4f3eed6ab3f0718842701c082dbb51d7b","job_id":status["job_id"],"payload_files":len(payload),"payload_bytes":sum(map(len,payload.values())),"zip":ident(bundle),"members":len(mem),"uncompressed_bytes":sum(map(len,mem.values())),"actual_forward_count":12,"modalities":derived,"cpu_seconds":r["cpu_seconds"],"elapsed_seconds":r["elapsed_seconds"],"maxrss_bytes_linux":r["maxrss_bytes_linux"],"receipt_elapsed_seconds":receipt["elapsed_seconds"],"forward_interval_sum_seconds":forward_sum,"other_elapsed_seconds":r["elapsed_seconds"]-forward_sum,"isolated_model_load_seconds":None,"semantic_quality_accepted":False,"generation_accepted":False,"portfolio_policy_accepted":False,"natural64_bank_accepted":False,"scope":"Original-byte, ZIP, JSON and F32 record arithmetic only; no candidate receiver, AST, imports, model, decoder, training or RNG executed. Remote full model hashes admitted, not 1.5 GB weights locally rehashed. Only recorded integer input tensors reconstructed; hidden states and pixel arrays not reconstructed. Synthetic12 timings do not guarantee natural64 completion; other elapsed is not isolated model-load time."}
(O/"first12_v2_ROOT_RECEPTION.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({k:v for k,v in report.items() if k!="checks"},ensure_ascii=False,indent=2))
