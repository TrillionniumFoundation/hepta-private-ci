import hashlib, json
from pathlib import Path
root = Path("/dev/shm/hepta-ndu-root-reception-20261218")
packet = json.loads((root/"typed_v2_packet.json").read_bytes())
result = {"schema": "typed-v2-root-text-only-check-v1", "checks": [], "candidate_execution": False}
def check(ok, name):
    if not ok:
        raise ValueError(name)
    result["checks"].append(name)
def ident(text):
    raw = text.encode()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
for stem in ("model", "worker"):
    old, new = packet["old_"+stem], packet["new_"+stem]
    rewritten = old
    for entry in packet["delta"][stem+"_replacements"]:
        check(rewritten.count(entry["before"]) == 1, stem+" unique forward replacement")
        rewritten = rewritten.replace(entry["before"], entry["after"], 1)
    check(rewritten == new, stem+" exact forward reconstruction")
    for entry in reversed(packet["delta"][stem+"_replacements"]):
        check(rewritten.count(entry["after"]) == 1, stem+" unique inverse replacement")
        rewritten = rewritten.replace(entry["after"], entry["before"], 1)
    check(rewritten == old, stem+" exact inverse reconstruction")
    record = ident(new)
    pin = packet["manifest"]["files"]["neural_media_"+stem+".py"]
    check(all(record[k] == pin[k] for k in record), stem+" manifest bytes and SHA and Git")
    check(record == {k: packet["delta"]["new_"+stem][k] for k in record}, stem+" delta identity")
result["identities"] = {k: ident(packet[k]) for k in ("old_model","old_worker","new_model","new_worker","proof","peer")}
check(4*(4*768+4)+1968+115+812736 == 827123, "parameter arithmetic")
check(17*4*827123 == 56244364 and 17*4*(827187-827123) == 4352, "checkpoint arithmetic")
result["complete"] = True
(root/"TYPED_V2_ROOT_DATA_CHECK.json").write_text(json.dumps(result, indent=2)+"\n")
print(json.dumps(result))
