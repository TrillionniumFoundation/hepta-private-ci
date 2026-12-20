import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
checks = 0


def check(value, message):
    global checks
    checks += 1
    if not value:
        raise AssertionError(message)


def oid(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


r = json.loads((ROOT / "ROOT_GIT_DELIVERY.json").read_text())
check(r.get("isError") is False, "normal delivery fetch")
d = r["structuredContent"]["content"].encode()
check(oid(d) == "20277cff2e360bbae034ee3770d0aa4e89d59949", "delivery Git identity")
check(d == (ROOT / "DELIVERY.json").read_bytes(), "full remote/local delivery")
delivery = json.loads(d)
check(len(delivery["files"]) == 7, "seven payloads")
total = 0
for name, row in delivery["files"].items():
    p = ROOT / name
    check(p.resolve().is_relative_to(ROOT), "payload confined")
    b = p.read_bytes()
    check(len(b) == row["bytes"], name + " bytes")
    check(hashlib.sha256(b).hexdigest() == row["sha256"], name + " SHA256")
    check(oid(b) == row["git_blob"], name + " Git identity")
    check(row["complete_content_equal"], name + " full original fetch equality")
    total += len(b)
check(total == 170071, "complete payload bytes")
target = delivery["target"]
before = (ROOT / "preimages" / target).read_text()
after = (ROOT / "postimages" / target).read_text()
check(before == (ROOT / "ROOT_TARGET_PREIMAGE.rs").read_text(), "actual e8e75 target unchanged from reviewed parent")
check(after == (ROOT / "ROOT_GIT_POSTIMAGE.rs").read_text(), "new full Git object equality")
needle = "        let historical_lease_state = verify_historical_lease_witness(transaction, &attempt).await?;\n"
check(before.count(needle) == 1, "one original replacement point")
prefix, suffix = before.split(needle)
check(after.startswith(prefix) and after.endswith(suffix), "all outside-hunk source unchanged")
insert = after[len(prefix):len(after) - len(suffix)]
check(len(insert.splitlines()) == 17 and needle.strip() not in insert, "exact local substitution")
check("verify_historical_lease_witness(transaction, &attempt).await?" in insert, "original fallback verifier retained")
check(delivery["tests"]["timeout_seconds_unchanged"] == 60, "original watchdog")
check(delivery["cap_changes"] == delivery["schema_changes"] == delivery["authority_changes"] == 0, "no contract changes")
report = {"schema": "root-memory-adjacent-historical-witness-review.v1", "normal": True,
          "checks": checks, "target_commit": "e8e75fcf670855d6c44f027782327fd627abde2b",
          "target": target, "preimage": oid(before.encode()), "postimage": oid(after.encode()),
          "payload_files": 7, "payload_bytes": total,
          "root_read": ["PRODUCTION.diff", "REVIEW_ZH.md", "original verifier and complete load_attempt_chain/same_physical_attempt closure"],
          "reasoning": "Only a Superseded exact adjacent copy can reuse. Every preceding accepted Active necessarily called the complete verifier and returned Active; the read-only transaction has no intervening write. All registry row/transition/head checks remain, and new calls/Active rows/current head/CAS use original paths.",
          "accepted_for_original_native_gates": True, "native_gate_pass_claimed": False,
          "capacity_or_timeout_changed": False, "project_execution_in_this_receiver": False}
(ROOT / "ROOT_STATIC_REVIEW.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(report, ensure_ascii=False))
