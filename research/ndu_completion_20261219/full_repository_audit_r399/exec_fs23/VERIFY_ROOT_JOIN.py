"""Join complete peer source reads to the fixed canonical audit ledger."""
import hashlib
import json
from pathlib import Path

ROOT = Path("/home/agent/ndu-r399-root-v14")
checks = []

def check(label, value):
    checks.append({"id": label, "passed": bool(value)})
    if not value:
        raise AssertionError(label)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def oid(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def pinned(name, size, digest):
    raw = (ROOT / name).read_bytes()
    check("whole:" + name, len(raw) == size and sha(raw) == digest)
    return json.loads(raw)

packet = pinned("R399_EXEC_FS23_ORIGINAL.json", 1997386,
    "51c1e8400e3e63fd3b197a1933c1e9fff823ad6a2590af0a6f633423eaf61259")
parent = pinned("R399_CANONICAL_RUNTIME20_AFTER.json", 311704,
    "c99fe163029abdc5545ac41bf57e75a67e639f7d5beef99cae0cd7ed7037a714")
after = pinned("R399_EXEC_FS23_AFTER.json", 308067,
    "584d27359f38a10fb635b9937639f74ed0c2bbb8db55690fe171350d6d477fca")
prior = json.loads((ROOT / "R399_CANONICAL_RUNTIME20_ROOT_JOIN.json").read_bytes())
check("accepted_parent", prior["status"] == "PASS" and prior["accepted"] == 2086
    and prior["remaining"] == 1812 and prior["canonical_denominator"] == 3898
    and prior["remaining_blob"] == "2fea52736dc16e4ce92a2ffbb574a9d29f4a40d0")
members = {}
for item in packet["files"]:
    name, raw = item["name"], item["content"].encode()
    check("member:" + name, name not in members and len(raw) == item["bytes"]
        and sha(raw) == item["sha256"])
    if "git_blob" in item:
        check("member_oid:" + name, oid(raw) == item["git_blob"])
    members[name] = raw
check("150_unique_members", len(members) == 150)
delta = json.loads(members["COVERAGE_DELTA.json"])
rows = delta["removed"]
ranges = json.loads(members["READ_RANGES.json"])
current = json.loads(members["CURRENT_IDENTITIES.json"])
support = json.loads(members["SUPPORT_SCOPE.json"])
check("same_canonical", delta["baseline"] == prior["canonical_ref"])
check("counts", len(parent) == 1812 and len(after) == 1789 and len(rows) == 23)
paths = {r["path"] for r in rows}
check("unique_paths", len(paths) == 23 and len({r["path"] for r in parent}) == 1812)
check("exact_removed_rows", [r for r in parent if r["path"] in paths] == rows)
check("ordered_all_fields_remaining", [r for r in parent if r["path"] not in paths] == after)
check("fixed_main_scope", current["main_ref"] == "19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0"
    and len(current["rows"]) == 23)
check("range_population", len(ranges) == 44 and {r["path"] for r in ranges} == paths)
total_bytes = total_lines = same_main = 0
for row, now in zip(rows, current["rows"]):
    path = row["path"]
    raw = members["originals/" + path]
    lines = len(raw.decode().splitlines())
    check("original:" + path, len(raw) == row["size"] and oid(raw) == row["sha"])
    spans = sorted([s for s in ranges if s["path"] == path], key=lambda s: s["start"])
    cursor = 1
    for span in spans:
        check("range:" + path + ":" + str(cursor), span["start"] == cursor
            and cursor <= span["end"] <= lines and span["sha"] == row["sha"]
            and span["bytes"] == len(raw) and span["sha256"] == sha(raw))
        cursor = span["end"] + 1
    check("EOF:" + path, cursor == lines + 1)
    note = json.loads(members["notes/" + path + ".json"])
    check("semantic_note:" + path, note["path"] == path and note["git_blob"] == row["sha"]
        and note["bytes"] == len(raw) and note["sha256"] == sha(raw)
        and note["read_range"] == [1, lines] and note["flow"] and note["boundary"]
        and note["actual_execution"] == 0)
    response = json.loads(members["responses/current_main/" + path + ".json"])
    body = response["structuredContent"]
    got = body["content"].encode()
    check("current_full_response:" + path, not response.get("isError")
        and now["path"] == path and body["sha"] == oid(got) == now["main_blob"]
        and now["main_bytes"] == len(got) and now["main_sha256"] == sha(got)
        and current["main_ref"] in body["display_url"]
        and now["full_byte_equal"] == (raw == got) and now["main_new_semantic_credit"] == 0)
    if raw != got:
        check("current_diff_retained:" + path, members["current_main/" + path] == got
            and bool(members["diff/current_main/" + path + ".patch"]))
    same_main += int(raw == got)
    total_bytes += len(raw)
    total_lines += lines
check("source_totals", total_bytes == 362635 and total_lines == 10401 and same_main == 18)
check("support_credit", all(r["canonical_credit"] == 0
    for r in support["baseline"] + support["current_extra_full_reads"]))
check("research_credit", all(r["new_credit"] == 0 for r in current["research_rows"]))
result = {
    "schema": "hepta.canonical-exec-fs23-root-join.v1", "status": "PASS",
    "canonical_ref": prior["canonical_ref"], "canonical_denominator": 3898,
    "prior_accepted": 2086, "added_complete_peer_reviews": 23,
    "accepted": 2109, "remaining": 1789, "support_credit": 0,
    "parent_acceptance_commit": "ed74605b7c243ac21d5ec14cca6a4960515de89b",
    "parent_remaining_blob": "2fea52736dc16e4ce92a2ffbb574a9d29f4a40d0",
    "remaining_blob": "40b6cb8891f4d7dd26e08a4f2e5ac21d032f7da2",
    "peer_packet_blob": "d9bb2d8c5bedc7566c19ac61491608da672b0cdc",
    "complete_review_bytes": total_bytes, "complete_review_lines": total_lines,
    "continuous_ranges": 44, "root_reviewed_all23_semantic_notes": True,
    "root_independent_whole_source_identity_and_ledger_join": True,
    "current_main_full_coverage_claimed": False, "normal_fix_tests": "UNRUN",
    "checks": checks, "check_count": len(checks)}
with (ROOT / "R399_EXEC_FS23_ROOT_JOIN.json").open("x") as out:
    json.dump(result, out, ensure_ascii=False, sort_keys=True, indent=2)
    out.write("\n")
print(json.dumps({k: v for k, v in result.items() if k != "checks"}))
