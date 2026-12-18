"""ROOT: inspect retained ZIP/JSON/text bytes only; never import candidate modules."""
import hashlib
import io
import json
import re
import stat
import zipfile
import zlib
from pathlib import Path

ROOT = Path("/tmp/hepta-ndu-root-20261218-recovered")
packet = json.loads((ROOT / "private_v1_originals.json").read_text())
delivery = packet["delivery"]
checks = []

def need(name, ok):
    checks.append({"check": name, "passed": bool(ok)})
    if not ok:
        raise ValueError(name)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def compare(name, raw, declared):
    need(name, all(identity(raw)[k] == declared[k] for k in ("bytes", "sha256", "git_blob")))

text = {}
prefix = delivery["destination_directory"] + "/"
for row in packet["text_files"]:
    raw = row["content"].encode()
    compare("published text " + row["path"], raw, row)
    text[row["path"][len(prefix):]] = raw
need("exact sixteen text entries", len(text) == 16)
path = Path(delivery["local_original_root"]) / "original_artifact.zip"
before = path.stat()
raw_zip = path.read_bytes()
after = path.stat()
need("local ZIP stable regular file", stat.S_ISREG(before.st_mode) and
     (before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
     (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns))
compare("complete ZIP identity", raw_zip, delivery["entries"][0])
reception = json.loads(text["RECEPTION.json"])
review = json.loads(text["COMPLETE_RECEPTION_REVIEW.json"])
with zipfile.ZipFile(io.BytesIO(raw_zip)) as archive:
    info = archive.infolist()
    names = [item.filename for item in info]
    need("295 unique regular members", len(names) == len(set(names)) == 295 and
         all(not item.is_dir() and not stat.S_ISLNK(item.external_attr >> 16) for item in info))
    need("canonical ZIP names", all(not n.startswith("/") and ".." not in Path(n).parts for n in names))
    declared = {row["path"]: row for row in reception["members"]}
    need("full reception member set", set(names) == set(declared))
    members = {}
    for item in info:
        raw = archive.read(item)
        compare("full ZIP member " + item.filename, raw, declared[item.filename])
        need("CRC " + item.filename, (zlib.crc32(raw) & 0xffffffff) == item.CRC == declared[item.filename]["crc32"])
        members[item.filename] = raw
need("total expanded bytes", sum(map(len, members.values())) == 5008359)
manifest = json.loads(members["gate/artifact_manifest.json"])
need("289 inner manifest members", len(manifest["files"]) == 289)
for name, pin in manifest["files"].items():
    compare("inner manifest " + name, members["gate/" + name], pin)
need("exact outer plus inner coverage", set(members) ==
     {"gate/" + name for name in manifest["files"]} |
     {"gate/artifact_manifest.json", "workflow_context.json", "workflow_steps.json",
      "workflow_metadata.sha256", "setup/rustup.stderr", "setup/rustup.stdout"})
for name, raw in text.items():
    if name in members:
        need("published original equals ZIP " + name, raw == members[name])
receipt = json.loads(members["gate/execution_receipt.json"])
need("fixed commit identities", receipt["source_commit"] == delivery["source_commit"] and
     receipt["source_tree"] == delivery["source_tree"] and
     receipt["engineering_event_sha"] == delivery["engineering_event"] and
     receipt["format_base"] == delivery["format_base"])
pins = [p for p in receipt["verified_pins"] if p["scope"] == "source"]
need("64 complete source pins", len(pins) == 64 and sum(p["bytes"] for p in pins) == 1067611)
for pin in pins:
    originals = [members["gate/" + base + pin["path"]] for base in
                 ("source/", "stages/before_test/files/", "stages/final/files/")]
    for index, raw in enumerate(originals):
        compare("pin copy %d " % index + pin["path"], raw, pin)
    need("unchanged source copies " + pin["path"], originals[0] == originals[1] == originals[2])
need("29 commands groups absent", len(receipt["commands"]) == 29 and
     all(x["group_absent"] is True for x in receipt["commands"]))
phase = receipt["phases"]["just_test"]
need("actual 1200-second timeout", phase["state"] == "timed_out" and phase["exit_code"] == 143 and
     phase["timeout_seconds"] == 1200 and phase["elapsed_seconds"] == 1200.516010761261 and
     phase["group_absent"] is True and phase["timed_out"] is True)
need("fix and fmt never started", all(receipt["phases"][x]["state"] == "not_started" for x in ("just_fix", "just_fmt")))
need("no JUnit member", not any("junit" in name.lower() and name.endswith(".xml") for name in members))
log = members["gate/logs/23_just_test.stderr"].decode()
need("no completed compile/test marker", not re.search(r"(?m)^\s*(Finished|Starting|Summary)\b", log))
need("no explicit compiler error line", not re.search(r"(?m)^error(?:\[|:)", log))
need("failed gate retained", receipt["gate_passed"] is False and receipt["tests_passed"] is False and
     receipt["postprocessed_content_tested"] is False and receipt["final_worktree_clean"] is True)
need("agent check report says byte-only", review["passed"] is True and
     review["scientific_or_candidate_execution_by_reader"] is False)
result = {"schema": "hepta.root.private-v1-original-archive-review.v1", "passed": True,
          "run_id": 50354880829, "zip": identity(raw_zip), "member_count": len(members),
          "expanded_bytes": sum(map(len, members.values())), "source_pins": len(pins),
          "source_pin_bytes": sum(p["bytes"] for p in pins), "checks_count": len(checks), "checks": checks,
          "actual_test_phase": phase, "junit_present": False, "test_case_counts": None,
          "candidate_or_scientific_execution": False, "compiler_success_claimed": False,
          "reason_for_failure": "original command timeout while retained output remained in compilation",
          "source_byte_equality_is_distinct_from_unreached_test_source_unchanged_flag": True}
(ROOT / "PRIVATE_V1_ROOT_RECEPTION.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
print(json.dumps({k: v for k, v in result.items() if k not in ("checks", "actual_test_phase")}, sort_keys=True))
