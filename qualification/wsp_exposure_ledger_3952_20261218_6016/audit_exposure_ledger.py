"""Audit already exposed world identities; no generator, Actor, DP or optimizer."""
from pathlib import Path
import collections, datetime, gzip, hashlib, json, os, resource, time, zipfile
ROOT = Path("/tmp/wsp601614-exposure-ledger-3952-20261218-v1")
OLD = Path("/tmp/wsp2a7-fit53-matched161-heldout128-v1")
PINS = {
 "inputs/known_signatures.jsonl": (1543594, "bcc0afab09b142642dda3e06bf5fbb7432a920f42ec6162e5fb0c91e3b9baa3a"),
 "run/NEW_EXPOSURE_APPENDIX.private.json.gz": (2982, "5825ab6c033274173d51c505b97e5f54a47fb2dd55ae65aeb621b72bac0328fe"),
 "run/RESULT.json": (262538, "16af33ceaec7a54e52f9ade393596ea0a233b56219ef3f6e51e5e9b471d39bae"),
 "PROTOCOL_FROZEN.json": (16282, "4b375b2b4bcbb046b8b3e9407de9822dbc69f6c8b5e481115b72f1ffe3cf5cc6"),
}
def sha(raw): return hashlib.sha256(raw).hexdigest()
def put(name, raw):
 p=ROOT/name
 with p.open("xb") as f: f.write(raw);f.flush();os.fsync(f.fileno())
 return {"path":name,"bytes":len(raw),"sha256":sha(raw)}
def obj(name, value): return put(name,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
def read(rel):
 p=OLD/rel; before=p.stat();raw=p.read_bytes();after=p.stat()
 assert (before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns), "unstable input"
 assert (len(raw),sha(raw))==PINS[rel],rel
 return raw
def main():
 resource.setrlimit(resource.RLIMIT_CPU,(10,12))
 resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,)*2)
 resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024*1024,)*2)
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 start=time.monotonic();ROOT.mkdir(exist_ok=False)
 put("audit_exposure_ledger.py",SOURCE_BYTES)
 obj("READ_ONLY_INTENT.json",{"started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
  "source_sha256":sha(SOURCE_BYTES),"inputs":{k:{"bytes":v[0],"sha256":v[1]} for k,v in PINS.items()},
  "Actor":0,"DP":0,"optimizer":0,"backward":0,"new_entropy":0,"new_worlds":0,
  "execution":"fixed saved-evidence reconciliation only"})
 history_raw=read("inputs/known_signatures.jsonl")
 appendix_raw=read("run/NEW_EXPOSURE_APPENDIX.private.json.gz")
 result_raw=read("run/RESULT.json");protocol_raw=read("PROTOCOL_FROZEN.json")
 history=[json.loads(x) for x in history_raw.splitlines()]
 appendix=json.loads(gzip.decompress(appendix_raw));result=json.loads(result_raw);protocol=json.loads(protocol_raw)
 assert len(history)==3824 and all(type(x) is str for x in history) and len(set(history))==3824
 assert type(appendix) is list and len(appendix)==128
 assert all(set(x)=={"signature","split","index"} and type(x["signature"]) is str and type(x["index"]) is int for x in appendix)
 expected={(s,i) for s in ("iid","ood") for i in range(64)}
 assert {(x["split"],x["index"]) for x in appendix}==expected
 new=[x["signature"] for x in appendix]
 assert len(set(new))==128 and not set(history)&set(new)
 assert result["status"]=="COMPLETED" and result["accepted_world_slots"]==128 and result["unique_new_physical_signatures"]==128
 assert result["protocol_sha256"]==sha(protocol_raw) and result["request_id"]==protocol["request_id"]
 assert result["statistical_status"]["new_alpha_allocated"]=="0"
 assert len(result["world_archives"])==128 and result["complete_states"]==56314
 assert history_raw.endswith(b"\n")
 added=b"".join((json.dumps(x,ensure_ascii=False,separators=(",",":"))+"\n").encode() for x in new)
 merged=history_raw+added;rows=[json.loads(x) for x in merged.splitlines()]
 assert rows==history+new and len(set(rows))==3952
 digests=[hashlib.sha256(x.encode()).digest() for x in rows]
 assert len(set(digests))==3952
 files=[put("KNOWN3824.original.private.jsonl",history_raw),
        put("NEW_EXPOSURE_APPENDIX.original.private.json.gz",appendix_raw),
        put("RESULT.original.private.json",result_raw),
        put("PROTOCOL.original.json",protocol_raw),
        put("NEXT_KNOWN3952.private.jsonl",merged),
        put("NEXT_KNOWN3952.sha256.bin",b"".join(digests))]
 receipt={"schema":"hepta.saved-world-exposure-ledger.v1","status":"COMPLETE",
  "previous_unique_signatures":3824,"latest_already_exposed_unique":128,"overlap":0,
  "complete_union_unique":3952,"splits":{"iid":64,"ood":64},"old_prefix_preserved_exactly":True,
  "original_RESULT_hash":sha(result_raw),"original_protocol_hash":sha(protocol_raw),
  "new_Actor":0,"new_DP":0,"new_solver":0,"new_backward":0,"new_worlds":0,"new_entropy":0,
  "new_alpha_allocated":"0","future_quality_or_significance_claim":False,
  "scope":"Exact union of pinned prior3824 and pinned completed challenge128 appendix; original result identity/counts checked. No replay of world graphs, model outputs, values or historical random generation.",
  "files":files,"wall_seconds":time.monotonic()-start,
  "source_sha256":sha(SOURCE_BYTES),"finished_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}
 obj("EXPOSURE_LEDGER_RESULT.json",receipt)
 archive=ROOT/"EXPOSURE_LEDGER_3952.private.zip"
 with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED) as z:
  for p in sorted(ROOT.iterdir()):
   if p.is_file() and p!=archive:z.write(p,p.name)
 raw=archive.read_bytes()
 print(json.dumps({"result":receipt,"archive":{"path":str(archive),"bytes":len(raw),"sha256":sha(raw)}}),flush=True)
main()
