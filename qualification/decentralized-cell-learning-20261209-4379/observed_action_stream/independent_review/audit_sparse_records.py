"""Combinatorial checks on saved results only, no replay or grader invocation."""
import hashlib
import json
import lzma
from math import factorial
from pathlib import Path
import sys


def run(root):
    pins = {}
    def read(rel):
        b = (root / rel).read_bytes()
        pins[rel] = hashlib.sha256(b).hexdigest()
        return b
    def review(label):
        rel = "observed_action_stream/" + label
        execution = json.loads(read(rel + "_EXECUTION.json"))
        plan = json.loads(read(rel + "_PROTOCOL.json"))
        source = "observed_action_stream/" + plan["source"]
        read(source)
        packed = read(rel + "_RESULT.json.xz")
        raw = lzma.decompress(packed)
        assert execution["exit"] == 0 and not read(rel + "_STDERR.txt")
        assert execution["protocol_sha256"] == pins[rel + "_PROTOCOL.json"]
        assert execution["stored_sha256"] == pins[rel + "_RESULT.json.xz"]
        assert execution["stdout_sha256"] == hashlib.sha256(raw).hexdigest()
        assert plan["source_sha256"] == pins[source]
        return json.loads(raw)
    sparse, full, history = (review(label) for label in ("SPARSE","CAUSAL","LAST"))
    previous = json.loads(read("semantic_circuit/RESULT.json"))
    joined = json.loads(lzma.decompress(read("observed_action_stream/ID_JOIN_RESULT.json.xz")))
    read("semantic_circuit/slots.py")
    read("observed_action_stream/observe_id_join.py")
    for event, source, offline in zip(history["extended"], joined["arms"]["repair"]["training_rows"],
                                      previous["fit_records"], strict=True):
        assert event["task"] == source["task"] and source["state"] == offline["observation"]
        for action, outcomes in zip((a for a in event["steps"] if a in "ABCD"),event["probes"],strict=True):
            assert outcomes == offline["offline_probes"][action]
    assert sparse["source_dependencies"] == [[],[],[],[],[],[4],[],[6]]
    checks = {"masks":0, "full_positions":0, "full_retained":0, "full_replanned":0,
              "strict_positions":0, "strict_retained":0, "strict_replanned":0,
              "stopped_at_5":0, "decision_changes":0}
    cells = [0] * 4
    for m, (small, dense) in enumerate(zip(sparse["rows"],full["subset_records"],strict=True)):
        a = (m & 48) == 16
        b = (m & 192) == 64
        cells[int(a) + 2 * int(b)] += 1
        touched = ([5] if a else []) + ([7] if b else [])
        changed, missing = ([5], [[5,"A"],[5,"C"]]) if a else ([],[])
        assert small == [m,touched,changed,missing,changed]
        assert dense[:4] == [m,changed,a,a] and (dense[4] != dense[5]) == a
        checks["masks"] += 1
        checks["full_positions"] += 8
        checks["full_retained"] += 8 - m.bit_count()
        checks["full_replanned"] += len(touched)
        prefix = 6 if a else 8
        checks["strict_positions"] += prefix
        checks["strict_retained"] += sum(not m&(1<<i) for i in range(prefix))
        checks["strict_replanned"] += 1 if a else int(b)
        checks["stopped_at_5"] += int(a)
        checks["decision_changes"] += int(dense[4] != dense[5])
    assert cells == [144,48,48,16]
    assert checks["masks"] == sparse["offline_reference_match"] == sparse["masks"] == 256
    assert sparse["replanned_rows"] == checks["full_replanned"] == 128
    assert sparse["total_retained_rows"] == checks["full_retained"] == 1024
    assert sparse["num_board_missing"] == checks["stopped_at_5"] == 64
    assert len(full["local_order_records"]) == 16 and full["per_order_class"] == factorial(8)//16
    for m, (order, changes, counts, decisions, selected) in enumerate(full["local_order_records"]):
        assert order == [v for j in range(4) for v in ([2*j+1,2*j] if m & (1<<j) else [2*j,2*j+1])]
        assert changes == ([5] if m & 4 else []) and counts == bool(m&4) and not decisions
        assert selected == history["decisions"]["positive"]
    print(json.dumps({"schema":"hepta.sparse-saved-records.v1",
        "source":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "pins":pins,
        "result":"pass with accounting clarification", "mode_totals":checks,
        "mask_count_by_touch_none_5_7_both":cells,
        "combined_replans":checks["full_replanned"]+checks["strict_replanned"],
        "local_order_classes":16,"each_interleavings":factorial(8)//16,
        "scope":"Static control-flow counts plus recorded arrays; strict mode does not physically isolate transcript storage. No wall-clock claim. Replays not repeated.",
        "new_models":0, "new_shadow_replans":0, "new_probes":0},indent=2, sort_keys=True))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("requires assertions")
    run(Path(sys.argv[1]))
