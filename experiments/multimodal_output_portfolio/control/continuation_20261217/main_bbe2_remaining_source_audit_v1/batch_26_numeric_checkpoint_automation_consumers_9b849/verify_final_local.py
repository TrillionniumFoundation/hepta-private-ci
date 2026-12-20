"""Final local identity verification of metadata and original source bytes only."""
import hashlib
import json
from pathlib import Path
root = Path(__file__).resolve().parent
checks = 0
def need(ok, message):
    global checks
    checks += 1
    if not ok:
        raise ValueError(message)
def identity(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(data)).encode("ascii")+b"\0"+data).hexdigest()}
manifest_bytes = (root/"PAYLOAD_MANIFEST.json").read_bytes()
manifest = json.loads(manifest_bytes)
need(manifest["scope"] == "fixed batch26 metadata payloads; originals referenced separately", "scope")
for record in manifest["payload_files"]:
    path = root/record["file"]
    need(path.parent == root, "basename")
    actual = identity(path.read_bytes())
    need(actual == {k:record[k] for k in actual}, "payload identity "+record["file"])
    need(record["normal_create"] and record["normal_fullfetch"] and record["full_text_equal"], "Git proof "+record["file"])
sources = json.loads((root/"SOURCE_IDENTITIES.json").read_bytes())["files"]
need(len(sources) == 50, "source count")
for record in sources:
    data = (root/"sources"/record["path"]).read_bytes()
    actual = identity(data)
    need(actual == {k:record[k] for k in actual}, "source identity "+record["path"])
    need(len(data.decode("utf-8").splitlines()) == record["lines"], "source line count")
result = {"schema":"hepta-batch26-final-local-byte-verification-v1","status":"PASS","checks":checks,"payloads":len(manifest["payload_files"]),"raw_files":50,"raw_bytes":sum(f["bytes"] for f in sources),"raw_lines":sum(f["lines"] for f in sources),"payload_manifest":identity(manifest_bytes),"scope":"metadata text and original source bytes only","project_source_executed":False,"tests_executed":False,"H_called":False,"ref_updated":False}
print(json.dumps(result,ensure_ascii=False))
