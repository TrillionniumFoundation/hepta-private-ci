"""Streaming crosschecks of existing phase and CALL files; no new science."""
from collections import Counter
import hashlib
import re
from collection_index_v2 import Lines, canonical, require, tick


def summarize(study, index, check, out):
    db = index.db
    db.execute("CREATE TABLE begins(pid TEXT PRIMARY KEY,identity BLOB,r INTEGER,n INTEGER) WITHOUT ROWID")
    db.execute("""CREATE TABLE costs(pid TEXT PRIMARY KEY,identity BLOB,digest TEXT,status TEXT,
        rr INTEGER,rl INTEGER,ru INTEGER,re INTEGER,nr INTEGER,nl INTEGER,nu INTEGER,ne INTEGER,
        root_seen INTEGER DEFAULT 0) WITHOUT ROWID""")
    counts = {"Reader_BEGIN_files": 0, "Reader_COMPLETE_RESULT_files": 0,
              "Reader_missing_RESULT_files": 0, "native_BEGIN_files": 0,
              "native_confirmed_RETURN_files": 0}
    phase_begins = phase_costs = study_files = 0
    statuses = Counter()
    for key, _, path in index.regular("study"):
        tick()
        study_files += 1
        rel = key[len("study/"):]
        if rel.endswith("/PHASE_BEGIN.json"):
            row = index.read(path)
            identity = canonical([row["unit"], row["stage"], row["learning_generation"]])
            pid, rc, nc = row["phase_id"], row["reader_reserved"], row["native_reserved"]
            require(isinstance(pid, str) and len(pid) <= 256 and type(rc) is int
                    and type(nc) is int and 0 <= rc <= 64 and 0 <= nc <= 256,
                    "bounded original phase reservation")
            old = db.execute("SELECT 1 FROM begins WHERE pid=?", (pid,)).fetchone()
            check(old is None, "duplicate phase BEGIN: " + pid)
            if old is None:
                db.execute("INSERT INTO begins VALUES(?,?,?,?)", (pid, identity, rc, nc))
                phase_begins += 1
        elif rel.endswith("/COST_PROJECTION.json"):
            row = index.read(path)["cost_record"]
            identity = canonical([row["unit"], row["stage"], row["learning_generation"]])
            pid, status = row["phase_id"], row["status"]
            rr, nr = row["counts"]["reader_calls"], row["counts"]["native_calls"]
            require(isinstance(pid, str) and len(pid) <= 256 and status in
                    {"COMPLETE", "FAILED", "UNKNOWN"}, "bounded original phase status")
            for item in (rr, nr):
                require(type(item["reserved"]) is int and type(item["lower"]) is int
                        and type(item["upper"]) is int
                        and 0 <= item["lower"] <= item["upper"] <= item["reserved"] <= 256
                        and (item["exact"] is None or type(item["exact"]) is int
                             and item["exact"] == item["lower"] == item["upper"]),
                        "original count interval")
            old = db.execute("SELECT 1 FROM costs WHERE pid=?", (pid,)).fetchone()
            check(old is None, "duplicate phase COST: " + pid)
            if old is None:
                fields = tuple(item[k] for item in (rr, nr)
                               for k in ("reserved", "lower", "upper", "exact"))
                db.execute("INSERT INTO costs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,0)",
                    (pid, identity, hashlib.sha256(canonical(row)).hexdigest(), status, *fields))
                statuses[status] += 1
                phase_costs += 1
        elif re.search(r"/CALL_\d+_BEGIN\.json$", rel):
            counts["Reader_BEGIN_files"] += 1
            if not index.has(re.sub(r"_BEGIN\.json$", "_RESULT.json", key)):
                counts["Reader_missing_RESULT_files"] += 1
        elif re.search(r"/CALL_\d+_RESULT\.json$", rel):
            if index.read(path).get("status") == "COMPLETE":
                counts["Reader_COMPLETE_RESULT_files"] += 1
        elif rel.endswith("/F0_BEGIN.json"):
            counts["native_BEGIN_files"] += 1
        elif rel.endswith("/F0_RETURN.json"):
            if index.read(path).get("native_confirmed") == 1:
                counts["native_confirmed_RETURN_files"] += 1
        if study_files % 128 == 0:
            index.flush()
    index.flush()
    root_count = 0
    has_root = index.has("study/COST_RECORDS.json")
    if has_root:
        for row in index.iter_array(study / "COST_RECORDS.json"):
            pid = row["phase_id"]
            old = db.execute("SELECT digest,root_seen FROM costs WHERE pid=?", (pid,)).fetchone()
            check(old is not None, "root cost without local projection: " + str(pid))
            if old is not None:
                check(old[1] == 0, "duplicate root cost row: " + pid)
                check(old[0] == hashlib.sha256(canonical(row)).hexdigest(),
                      "root/local original cost bytes differ: " + pid)
                db.execute("UPDATE costs SET root_seen=root_seen+1 WHERE pid=?", (pid,))
            root_count += 1
            if root_count % 128 == 0:
                index.flush()
        check(root_count == phase_costs and db.execute(
            "SELECT COUNT(*) FROM costs WHERE root_seen!=1").fetchone()[0] == 0,
            "complete root/local original cost correspondence")
    check(not db.execute("SELECT 1 FROM costs c LEFT JOIN begins b ON c.pid=b.pid "
                         "WHERE b.pid IS NULL LIMIT 1").fetchone(), "cost without original phase BEGIN")
    totals = {k: {"reserved": 0, "lower": 0, "upper": 0, "exact": 0,
                  "unknown_or_unsettled_phases": 0} for k in ("reader_calls", "native_calls")}
    lines = Lines(out / "PHASE_COUNT_OBSERVATIONS.jsonl", 64 * 1024**2)
    query = """SELECT b.pid,b.identity,b.r,b.n,c.identity,c.rr,c.rl,c.ru,c.re,
                      c.nr,c.nl,c.nu,c.ne FROM begins b LEFT JOIN costs c ON c.pid=b.pid ORDER BY b.pid"""
    for row in db.execute(query):
        pid, identity, rc, nc, other, *values = row
        check(other is None or identity == other, "phase reservation identity: " + pid)
        detail = {"phase_id": pid, "cost_missing": other is None, "counts": {}}
        for i, (name, cap) in enumerate((("reader_calls", rc), ("native_calls", nc))):
            if other is None:
                reserved, lower, upper, exact = cap, 0, cap, None
            else:
                reserved, lower, upper, exact = values[i*4:i*4+4]
                check(cap == reserved, "phase original reservation amount: " + pid)
            value = totals[name]
            value["reserved"] += cap
            value["lower"] += lower
            value["upper"] += upper
            if exact is None:
                value["exact"] = None
                value["unknown_or_unsettled_phases"] += 1
            elif value["exact"] is not None:
                value["exact"] += exact
            detail["counts"][name] = {"reserved": cap, "lower": lower, "upper": upper, "exact": exact}
        lines.append(detail)
    index.flush()
    detail_pin = lines.finish()
    return {"bounds": totals, "raw_counts": counts, "phase_BEGIN_count": phase_begins,
            "phase_COST_count": phase_costs, "phase_statuses": dict(statuses),
            "study_file_count": study_files, "root_cost_file_present": has_root,
            "root_cost_rows": root_count, "phase_count_observations": detail_pin}
