import hashlib
import json
from pathlib import Path

root = Path("/tmp/hepta-ndu-root-20261218-recovered")
packet = json.loads((root / "online_originals.json").read_text())
checks = []
def need(ok, label):
    checks.append({"label": label, "passed": bool(ok)})
    if not ok:
        raise ValueError(label)
def identity(text):
    raw = text.encode("utf-8")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
for entry in packet["delivery"]["publication_files"]:
    actual = identity(packet["files"][entry["name"]])
    for key in actual:
        need(actual[key] == entry[key], entry["name"] + ":" + key)
for name, entry in packet["manifest"]["files"].items():
    actual = identity(packet["files"][name])
    for key in actual:
        need(actual[key] == entry[key], "runtime:" + name + ":" + key)
need(sum(x["bytes"] for x in packet["manifest"]["files"].values()) == 51927, "five source total")
need(len(packet["manifest"]["files"]) == 5, "five source closure")
for entry in packet["delivery"]["runtime_materialization"]:
    need(entry["materialize_as_regular_file"], "regular materialization:" + entry["name"])
    need(all(entry[k] == packet["manifest"]["files"][entry["name"]][k]
             for k in ("bytes", "sha256", "git_blob")), "same runtime tuple:" + entry["name"])
need(identity(packet["files"]["SOURCE_MANIFEST.json"])["sha256"] == packet["delivery"]["source_manifest_sha256"],
     "exact external manifest SHA")
report = {"schema": "hepta.online-v1.root-originals-check.v1", "passed": True,
          "check_count": len(checks), "checks": checks,
          "candidate_AST_import_execution": False, "model_decoder_RNG_or_training": False,
          "scope": "UTF-8 file byte counts, SHA256, Git blob identity and manifest tuples only",
          "actual_input_or_parent_admission": False}
(root / "ONLINE_ROOT_ORIGINALS_CHECK.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({"passed": True, "checks": len(checks), "candidate_executed": False}))
