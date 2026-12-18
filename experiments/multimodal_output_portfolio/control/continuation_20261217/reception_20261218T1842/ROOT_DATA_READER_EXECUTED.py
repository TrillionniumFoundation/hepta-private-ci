"""Pure-data receipt verification; never imports or executes research candidates."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(sys.argv[1])
started = time.monotonic()
packet = json.loads((ROOT / "packet.json").read_bytes())
checks = []

def need(ok, name):
    checks.append({"name": name, "passed": bool(ok)})
    if not ok:
        raise ValueError(name)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def git(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def save(group, name, raw):
    p = Path(name)
    need(not p.is_absolute() and ".." not in p.parts, "relative path " + group + "/" + name)
    dest = ROOT / group / p
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("xb") as out:
        out.write(raw)

result = {"schema": "root-natural-source-and-epic-failed-get-reception-v1",
          "candidate_execution": False, "physical_media_body_received": False,
          "natural_bank_or_model_accepted": False, "checks": checks}
for group in ("natural", "epic"):
    item = packet[group]
    raw = item["delivery_raw"].encode()
    need(sha(raw) == item["delivery_sha256"] and git(raw) == item["delivery_git"],
         group + " delivery full bytes")
    save(group, "DELIVERY_FINAL.original.json", raw)
    if group == "natural":
        files = item["files"]
        for name, identity in files.items():
            raw = identity["content"].encode()
            need(len(raw) == identity["bytes"] and sha(raw) == identity["sha256"] and
                 git(raw) == identity["git_blob"] and len(raw.splitlines()) == identity["lines"],
                 "natural identity " + name)
            save(group, name, raw)
        closure = json.loads(files["SOURCE_MANIFEST.json"]["content"])
        for name, expected in closure["sources"].items():
            identity = files[name]
            need(expected["bytes"] == identity["bytes"] and expected["sha256"] == identity["sha256"],
                 "natural closure " + name)
        need(sum(v["bytes"] for n,v in files.items() if n.endswith(".py")) == 57760,
             "five source bytes")
        need(sum(v["lines"] for n,v in files.items() if n.endswith(".py")) == 1135,
             "five source lines")
        need(not json.loads(item["delivery_raw"])["ready_for_launch"],
             "natural launch remains pending")
        continue
    files, blobs = item["files"], item["blobs"]
    paths = {}
    for identity in files:
        name = identity["path"]
        raw = blobs[identity["git_blob"]].encode()
        need(name not in paths and len(raw) == identity["bytes"] and
             sha(raw) == identity["sha256"] and git(raw) == identity["git_blob"],
             "EPIC original identity " + name)
        paths[name] = raw
        save(group, name, raw)
    status = json.loads(paths["raw_h/readonly_epic16_get_status_002.original.txt"])
    need(status["job_id"] == "1a28a4bf1b0-774e-603d" and
         status["state"] == "failed" and status["exit_code"] == 1 and
         status["output_complete"] and status["output_durable"] and
         status["terminal_publication_confirmed"] and not status["timed_out"] and
         not status["cancelled"], "actual authoritative failure")
    pages = [json.loads(paths["raw_h/readonly_epic16_get_read_%03d.original.txt" % j])
             for j in (1,2)]
    cursor, assembled = 0, bytearray()
    for j,p in enumerate(pages):
        out, err = p["stdout"], p["stderr"]
        raw = bytes.fromhex(out["bytes_hex"])
        need(p["job_id"] == status["job_id"] and out["offset"] == cursor and
             out["next_offset"] == cursor + len(raw) and out["size"] == 24232 and
             raw.decode() == out["text"] and out["eof"] == (j == 1),
             "lossless stdout page " + str(j))
        need(err["offset"] == err["next_offset"] == err["size"] == 0 and
             err["bytes_hex"] == err["text"] == "" and err["eof"], "complete empty stderr")
        assembled.extend(raw)
        cursor += len(raw)
    stdout = bytes(assembled)
    need(stdout == paths["stdout.original.json"] == paths["get_01/receipt.json"],
         "receipt equals both stdout pages")
    need(status["log_bytes"]["stdout"] == {"seen":24232,"stored":24232} and
         status["log_bytes"]["stderr"] == {"seen":0,"stored":0} and
         all(status["log_synced"].values()) and not any(status["log_truncated"].values()) and
         not any(status["log_errors"].values()), "complete durable raw logs")
    received = set()
    prefix = "/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-original-get-20261218-v1/"
    for name, raw in paths.items():
        if not name.startswith("raw_h/") or not name.endswith(".original.txt"):
            continue
        try:
            response = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if "data_base64" in response:
            body = base64.b64decode(response["data_base64"], validate=True)
            rel = response["path"].removeprefix(prefix)
            need(response["path"].startswith(prefix) and response["offset"] == 0 and
                 response["next_offset"] == response["size"] == len(body) and response["eof"] and
                 sha(body) == response["chunk_sha256"] and body == paths[rel],
                 "complete binary original " + rel)
            received.add(rel)
        if isinstance(response.get("files"), list):
            need(response["atomic_snapshot"] is False and response["truncated"] is False,
                 "independent full-file response " + name)
            for record in response["files"]:
                body = record["text"].encode()
                rel = record["path"].removeprefix(prefix)
                need(record["path"].startswith(prefix) and record["eof"] and
                     record["size"] == len(body) and sha(body) == record["sha256"] and
                     body == paths[rel], "complete text original " + rel)
                received.add(rel)
    need(received == {n for n in paths if n.startswith("get_01/")},
         "all twenty-two stage originals independently received")
    receipt = json.loads(stdout)
    manifest = json.loads(paths["get_01/inputs/manifest.original.json"])
    need(receipt["source_unchanged"] and receipt["source_before"]["sha256"] ==
         receipt["source_after"]["sha256"] == sha(paths["get_01/source.original.py"]),
         "actual source unchanged")
    need(receipt["exit_code"] == 1 and not receipt["download_verified_all"] and
         not receipt["media_admitted"] and not receipt["encoder_executed"] and
         not receipt["science_executed"] and receipt["error"] == "RuntimeError: SHARED_840_SECOND_DEADLINE",
         "business failure remains failure")
    need(len(receipt["responses"]) == len(manifest["selected"]) == 16, "complete fixed cohort")
    for index,(row,expected) in enumerate(zip(receipt["responses"],manifest["selected"])):
        need(json.loads(paths["get_01/records/%02d.json" % index]) == row and
             row["candidate_index"] == index and row["id"] == expected["id"] and
             row["original_url"] == expected["original_url"] and
             row["publisher_md5"] == expected["publisher"]["md5"], "per-row binding " + str(index))
    rows = receipt["responses"]
    complete = [r for r in rows if r["complete_verified"]]
    partial = [r for r in rows if r["attempted"] and not r["complete_verified"]]
    need(len(complete) == 3 and len(partial) == 6 and sum(not r["attempted"] for r in rows) == 7,
         "three complete six partial seven unattempted")
    need(sum(r["written_bytes"] for r in rows) == 553064179 and
         sum(r["written_bytes"] for r in complete) == 217210073 and
         sum(r["expected_bytes"] for r in rows) == 1956384776, "actual transfer accounting")
    stage_bytes = sum(len(v) for n,v in paths.items() if n.startswith("get_01/"))
    need(stage_bytes == receipt["metadata_bytes_before_receipt"] + len(stdout),
         "full stage metadata count")
    result["epic"] = {"files": len(files), "unique_blobs": len(blobs), "stage_files": len(received),
                      "stage_bytes": stage_bytes, "total_received_bytes": sum(len(v) for v in paths.values()),
                      "complete": len(complete), "partial":len(partial), "unattempted":7,
                      "written_body_bytes":553064179, "complete_body_bytes":217210073}
result.update(passed=all(v["passed"] for v in checks), count=len(checks),
              elapsed_seconds=time.monotonic()-started)
(ROOT/"ROOT_VERIFICATION.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({k:v for k,v in result.items() if k!="checks"},ensure_ascii=False))

