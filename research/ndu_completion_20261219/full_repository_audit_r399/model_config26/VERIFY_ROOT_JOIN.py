"""Join exact reviewed sources to the prior fixed canonical audit ledger."""
import hashlib
import json
from pathlib import Path

ROOT = Path("/home/agent/ndu-r399-root-v14")
CHECKS = []

def check(name, condition):
    CHECKS.append({"id": name, "passed": bool(condition)})
    if not condition:
        raise AssertionError(name)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def load_pinned(name, length, expected):
    raw = (ROOT / name).read_bytes()
    check("original:" + name, len(raw) == length and digest(raw) == expected)
    return json.loads(raw)

packet = load_pinned("CANONICAL_CONFIG26_PACKET.json", 1089078,
    "a92c2504c08ffe069c024eb3e34f9711fa4c6ff981f93a3b7816ee90f6a45f02")
parent = load_pinned("CANONICAL_CONFIG26_PARENT.json", 318830,
    "e8d272388d62e2cd4822611dd0c0326db03b12fe7128636a5ba1e4a543b4dafd")
child = load_pinned("CANONICAL_CONFIG26_AFTER.json", 314724,
    "a303e45f34536be7bbbb7718c88edf837f52f5d784a5ed4914858f68e3d048a1")
prior = json.loads((ROOT / "CANONICAL_CONFIG26_PARENT_ROOT_JOIN.json").read_bytes())
check("accepted_parent", prior["status"] == "PASS" and prior["accepted"] == 2040
      and prior["canonical_denominator"] == 3898 and prior["remaining"] == 1858
      and prior["remaining_blob"] == "0ffc41a10b0d28b75f769b891b01b278f38ab2f4"
      and prior["canonical_ref"] == "85f378d4738b655294ff3b31647a2817ba87232c")
members = {}
for item in packet["files"]:
    name, raw = item["name"], item["content"].encode()
    check("member:" + name, name not in members and len(raw) == item["bytes"]
          and digest(raw) == item["sha256"])
    members[name] = raw
check("complete78", len(members) == 78)
scope = json.loads(members["SCOPE.json"])
delta = json.loads(members["DELTA.json"])
ledger = json.loads(members["EOF_LEDGER.json"])
check("canonical", scope["baseline"] == prior["canonical_ref"])
check("counts", len(parent) == 1858 and len(child) == 1832 and len(delta) == len(ledger) == 26)
paths = [x["path"] for x in delta]
check("distinct_paths", len(set(paths)) == 26 and len({x["path"] for x in parent}) == 1858)
check("scope_rows_exact", scope["selected"] == delta)
check("ordered_delta", [x for x in parent if x["path"] in set(paths)] == delta)
check("ordered_remaining", [x for x in parent if x["path"] not in set(paths)] == child)
check("original_fields", all(x in parent for x in delta))
total_bytes = total_lines = ranges = 0
for original, row in zip(delta, ledger):
    path = original["path"]
    check("ledger_original_fields:" + path,
          all(row[k] == v for k, v in original.items()) and row["path"] == path)
    raw = members["originals/" + path]
    check("source_bytes:" + path, len(raw) == original["size"] == row["bytes"]
          and digest(raw) == row["sha256"])
    oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    check("source_git_oid:" + path, oid == original["sha"])
    lines = raw.decode().splitlines()
    check("source_eof:" + path, len(lines) == row["lines"])
    expected_start = 1
    for start, end in row["read_ranges"]:
        check("continuous_range:" + path + ":" + str(start),
              start == expected_start and start <= end <= len(lines))
        expected_start = end + 1
        ranges += 1
    check("complete_full_read:" + path, expected_start == len(lines) + 1)
    note = json.loads(members["notes/" + path + ".json"])
    check("semantic_note:" + path, isinstance(note, dict) and bool(note)
          and note.get("tests_executed", 0) == 0)
    total_bytes += len(raw)
    total_lines += len(lines)
check("total_complete_review", total_bytes == 570132 and total_lines == 15593 and ranges == 44)
check("support_zero", scope["support_credit"] == 0)
check("no_execution_credit", all(scope[x] == 0 for x in
      ("rust_executed", "ast_executed", "candidate_executed", "ordinary_ref_updates")))
result = {
    "schema": "hepta.canonical-config26-root-join.v1", "status": "PASS",
    "canonical_ref": prior["canonical_ref"], "canonical_denominator": 3898,
    "prior_accepted": 2040, "added_complete_peer_reviews": 26,
    "accepted": 2066, "remaining": 1832, "support_credit": 0,
    "parent_root_join_blob": "64637c6e8f9af20a48125cc2f4d5e1447d526148",
    "parent_remaining_blob": "0ffc41a10b0d28b75f769b891b01b278f38ab2f4",
    "remaining_blob": "942bd5ca69f1298a1b94654fcd017664b7fd1962",
    "peer_packet_blob": "94b568990817da182f62f5f84d26b8faaa7c7b95",
    "complete_review_bytes": total_bytes, "complete_review_lines": total_lines,
    "root_reviewed_all26_semantic_notes": True,
    "root_independent_whole_source_identity_and_ledger_join": True,
    "current_main_full_coverage_claimed": False,
    "check_count": len(CHECKS), "checks": CHECKS,
    "source_fix_packet": "96f3fb55fc7f4a400a5ae044c2719e950103ba6a",
    "normal_fix_tests": "UNRUN",
}
with (ROOT / "CANONICAL_CONFIG26_ROOT_JOIN.json").open("x") as stream:
    json.dump(result, stream, sort_keys=True, indent=2)
    stream.write("\n")
print(json.dumps({k: v for k, v in result.items() if k != "checks"}, sort_keys=True))
