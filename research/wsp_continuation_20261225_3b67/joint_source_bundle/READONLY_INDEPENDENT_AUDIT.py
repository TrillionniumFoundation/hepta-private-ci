"""Independently audit retained joint-policy evidence without executing HIA."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import struct
import time

HERE = Path(__file__).resolve().parent
PREFIX = "hia_joint_source_policy_v1_"

def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}

def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()

def need(ok, message):
    if not ok:
        raise AssertionError(message)

def identity(value):
    return sha256(wire(value)).hexdigest()

def q96(raw):
    values = []
    for value, in struct.iter_unpack("<d", raw):
        scaled = Fraction(value) * (1 << 96)
        need(scaled.denominator == 1, "source F64 not exactly Q96")
        values.append(scaled.numerator)
    return values

def audit(label, database, state, catalog, expected):
    con = sqlite3.connect("file:" + str(database.resolve()) + "?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    try:
        need(con.execute("pragma integrity_check").fetchone()[0] == "ok", "SQLite integrity")
        calls = con.execute("select * from hia_owned_lease_calls_v1 order by owner,request_id").fetchall()
        counts = dict(Counter(row["state"] for row in calls))
        leases = con.execute("select count(*) from leases where active=1").fetchone()[0]
        need(counts == expected["owned"] and leases == expected["active_leases"], "retained counts")
        buffers_checked, affine, root = 0, 0, 0
        expected_events = Counter()
        for row in calls:
            request = json.loads(row["request"])
            expected_events[(request["lease"]["id"], request["function"], identity(request["arguments"]))] += 1
            if row["state"] == "pending":
                need(row["acquire_request_id"] == "root" and row["result"] is None and row["completed_ns"] is None,
                     "UNKNOWN retained without a manufactured terminal")
                continue
            result = json.loads(row["result"])
            need(result["status"] == "returned" and result["termination_confirmed"] is True, "confirmed return")
            if row["acquire_request_id"] == "root":
                d, k = request["arguments"]
                need(type(d) is int and type(k) is int and 0 <= d < 2**32 and k in (0, 427465620), "root input")
                need(request["function"] == "root_action" and result["values"] == [1 if d < k else 4], "integer root decision")
                root += 1
                continue
            need(row["acquire_request_id"] == "affine" and request["function"] == "affine159_q96", "two actual roles")
            need(result["values"] == [0], "affine return")
            raw_buffers = []
            for item in result["buffers"]:
                ref = item["artifact"]
                stored = con.execute("select sha256,uri from artifacts where id=?", (ref["id"],)).fetchone()
                need(stored is not None and stored["sha256"] == ref["sha256"] == item["sha256"] and stored["uri"] == ref["uri"], "buffer journal identity")
                raw = (state / "artifacts" / ref["sha256"]).read_bytes()
                need(pin(raw) == {"bytes": item["byte_length"], "sha256": item["sha256"]}, "buffer raw bytes")
                raw_buffers.append(raw)
                buffers_checked += 1
            need([(x["argument"], x["kind"]) for x in result["buffers"]] == [(0, "readbuf"), (1, "mutbuf")], "buffer ordering")
            inp, out = raw_buffers
            need(inp == bytes.fromhex(request["arguments"][0]["bytes_hex"]) and len(inp) == 3496 and len(out) == 232, "native extent and actual input")
            need(inp[:2] == b"A1" and inp[4:8] == bytes(4) and out[2:8] == bytes(6), "fixed ABI")
            values = [int.from_bytes(inp[8+i*16:24+i*16], "little", signed=True) for i in range(218)]
            params, features, base = values[:159], values[159:212], values[212:]
            owners = con.execute("select binding from hia_owned_lease_owners_v1 where owner=?", (row["owner"],)).fetchone()
            binding = json.loads(owners[0])["session"]
            if binding["schema"] == "hepta.joint-source-stage-owner.v1":
                stage = con.execute("select bundle from " + PREFIX + "stages where body_sha=?", (binding["body_sha256"],)).fetchone()
            else:
                stage = con.execute("select bundle from " + PREFIX + "stages where bundle_sha=?", (binding["head"]["bundle_sha256"],)).fetchone()
            bundle = json.loads(stage[0]); selected = catalog["candidates"][bundle["body"]["label"]]
            need(params == q96(bytes.fromhex(selected["words_hex"])), "actual Q96 parameters bind selected full bundle")
            candidates = [r for r in catalog["rows"] if r["observation"]["tick"] == inp[2] and r["mask"] == inp[3]
                          and q96(bytes.fromhex(r["features_hex"])) == features and q96(bytes.fromhex(r["base_hex"])) == base]
            need(len(candidates) == 1, "exactly one frozen source state")
            source = candidates[0]
            scores = [x << 96 for x in base]
            for action in (1, 2, 3):
                scores[action] += sum(params[(action-1)*53+j] * features[j] for j in range(53))
            actual = [int.from_bytes(out[8+i*32:40+i*32], "little", signed=True) for i in range(6)]
            need(scores == actual, "independent six Q192 affine scores")
            allowed = [i for i in range(6) if inp[3] & (1 << i)]
            maximum = max(scores[i] for i in allowed)
            winners = [i for i in allowed if scores[i] == maximum]
            need(out[0] == min(winners) == source["target"] and out[1] == sum(1 << i for i in winners), "legal argmax and tie bitset")
            need(out[:200] == bytes.fromhex(source["semantic_outputs"][bundle["body"]["label"]]), "source semantic identity")
            affine += 1
        log_path = HERE / "q3" / ("unknown/native_dispatch.private.jsonl" if label == "unknown" else "native_dispatch.private.jsonl")
        logs = [json.loads(line) for line in log_path.read_bytes().splitlines()]
        for phase in ("before", "after"):
            actual_events = Counter((x["lease"], x["function"], x["arguments_sha256"]) for x in logs if x["phase"] == phase)
            need(actual_events == expected_events, "dispatch log and original owned intents differ")
        need(all(x["termination_confirmed"] for x in logs if x["phase"] == "after"), "observed return flags")
        generations = [dict(x) for x in con.execute("select * from " + PREFIX + "generations order by generation")]
        head = json.loads(con.execute("select value from " + PREFIX + "head").fetchone()[0])
        need([r["generation"] for r in generations] == list(range(len(generations))), "monotonic generations")
        need(head["generation"] == len(generations)-1 and head["state"] == "ready", "complete selected head")
        for generation in generations:
            stage = con.execute("select bundle from " + PREFIX + "stages where bundle_sha=?", (generation["bundle_sha"],)).fetchone()
            bundle = json.loads(stage[0])
            need(identity(bundle) == generation["bundle_sha"] and identity(bundle["body"]) == generation["body_sha"] == bundle["body_sha256"], "whole bundle digest")
            need(identity(bundle["quality"]) == bundle["root_manifest"]["quality_record_sha256"], "quality record digest")
            need(bundle["root_manifest"]["threshold"] == bundle["body"]["threshold"], "same root threshold")
        if label == "main":
            need(len(generations) == 9 and generations[-1]["bundle_sha"] == generations[0]["bundle_sha"], "complete ancestor restored")
            need(con.execute("select count(*) from " + PREFIX + "episodes where state!='closed'").fetchone()[0] == 0, "all main episodes closed")
        return {"label": label, "sqlite": pin(database.read_bytes()), "owned": counts, "active_leases": leases,
                "independent_affine_rows": affine, "independent_Q192_scores": 6*affine,
                "confirmed_root_rows": root, "buffer_files_verified": buffers_checked,
                "dispatches_matched": len(calls), "generation_count": len(generations),
                "UNKNOWN_out_of_band_return_not_used_as_terminal": label == "unknown"}
    finally:
        con.close()

def main():
    began = time.perf_counter(); raw = (HERE / "q3/RESULT.json").read_bytes()
    need(pin(raw) == {"bytes": 239476, "sha256": "2b09a96b1cdc3c2411f0e55f05b5308a8c3ba6a04ecbe49e7163d6f466951fc4"}, "fixed qualification result")
    result = json.loads(raw); need(result["status"] == "passed", "qualification did not pass")
    catalog_raw = (HERE / "SOURCE_CATALOG.private.json").read_bytes()
    need(sha256(catalog_raw).hexdigest() == "c2468a79eb8fbb2b306154f6251345f57de2e8bd98ac4c74106b122c25a540ab", "catalog identity")
    catalog = json.loads(catalog_raw); state = Path(result["state_parent_private"])
    rows = [audit("main", HERE / "q3/main_state.sqlite", state / "primary", catalog, {"owned": {"complete": 44}, "active_leases": 0}),
            audit("unknown", HERE / "q3/unknown/unknown_state.sqlite", state / "unknown", catalog, {"owned": {"complete": 8, "pending": 1}, "active_leases": 1})]
    output = {"schema": "hepta.joint-source-independent-readonly-audit.v1", "status": "passed", "source_result": pin(raw),
              "audit_source": pin(Path(__file__).read_bytes()), "journals": rows,
              "new_native_calls": 0, "new_model_calls": 0, "sqlite_mutations": 0,
              "no_reinterpretation_of_UNKNOWN": True, "wall_seconds": time.perf_counter()-began}
    saved = (json.dumps(output, indent=2, sort_keys=True) + "\n").encode()
    with (HERE / "INDEPENDENT_READONLY_AUDIT.json").open("xb") as stream:
        stream.write(saved)
    print(json.dumps(output, sort_keys=True))

if __name__ == "__main__":
    main()
