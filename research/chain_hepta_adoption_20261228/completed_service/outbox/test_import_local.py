"""Replay both directions and check a fresh process after the complete import."""
from pathlib import Path
import json
import sqlite3
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from import_local import DECISION, DELIVERY, Importer, inputs, records, summarize
from project_inputs import canon, digest, require


def library():
    path = HERE / "outbox.py"
    if not path.is_file():
        path = HERE.parent / "recap223" / "outbox.py"
    require(digest(path.read_bytes()) == "0453286b096ef08dc129cb9af1b1bd6268016849608cb3920319eaa47c75f5db",
            "the original local outbox module")
    sys.path.insert(0, str(path.parent))
    import outbox
    return outbox


def snapshot(folder, data):
    def read(name):
        path = Path(folder) / (name + ".sqlite")
        return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    local, external = read("control"), read("ledger")
    try:
        rows = local.execute("""SELECT namespace,source_id,details,marked
                                FROM import_observations ORDER BY namespace, source_id""").fetchall()
        actual = [(scope, name, json.loads(raw), marker) for scope, name, raw, marker in rows]
        expected = sorted((s, k, detail, int(s == DELIVERY)) for s, k, detail in records(data))
        require(actual == expected, "all seven source observations, delivery projected once")
        openings = [r[2] for r in actual if r[0] == DECISION]
        decisions = summarize(openings)
        for name, value in decisions.items():
            if name in data["decision_summary"]:
                require(value == data["decision_summary"][name], "aggregate " + name)
        require(len(openings) == 6 and decisions["distinct_local_decisions"] == 3, "decision families")
        require(decisions["distinct_full_record_digests"] == 9, "preserve evidence variants")
        pin = data["delivery"]["version"]["pin"]
        facts = local.execute("SELECT task,kind FROM facts ORDER BY task,kind").fetchall()
        require(facts == [(pin, "D")], "only a development D")
        counts = {k: local.execute("SELECT count(*) FROM " + k).fetchone()[0]
                  for k in ("cancelled", "pending", "receipts", "usage")}
        counts["external_rows"] = external.execute("SELECT count(*) FROM entries").fetchone()[0]
        require(all(v == 0 for v in counts.values()), "no command, receipt, local use or ledger entry")
        local_facts = {"local_" + label: sum(r[1] == label for r in facts) for label in "DQFU"}
        return dict(observations=len(actual), decisions=decisions, **local_facts,
                    **counts, view_sha256=digest(canon([actual, facts, counts])))
    finally:
        external.close()
        local.close()


def probes(outbox, folder, data, records_in_order):
    with outbox.open_pair(folder) as client:
        adapter = Importer(client, outbox.transaction)
        require(adapter.resume() == 0, "no remaining projection")
        added = sum(adapter.ingest(r) for r in records_in_order)
        require(added == 0, "no new rows")
        require(client.recover() == [], "empty pending set")
    return dict(state=snapshot(folder, data), added=added)


def run_order(outbox, data, reverse):
    ordered = list(records(data))
    if reverse:
        ordered.reverse()
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        with outbox.open_pair(folder) as client:
            adapter = Importer(client, outbox.transaction)
            first = sum(adapter.ingest(r) for r in ordered)
            duplicate = sum(adapter.ingest(r) for r in ordered)
            require((first, duplicate) == (7, 0) and client.recover() == [], "normal import")
        after = snapshot(folder, data)
        replayed = probes(outbox, folder, data, ordered)
        require(replayed["state"] == after, "reopen, replay and reread")
        readback = subprocess.run(
            [sys.executable, "-ISBO", str(Path(__file__).resolve()), "--reopen", folder, str(int(reverse))],
            check=True, capture_output=True, text=True)
        recovered = json.loads(readback.stdout)
        require(recovered["state"] == after == snapshot(folder, data), "fresh process")
        return after, [first, duplicate, replayed["added"], recovered["added"]]


def cuts(outbox, data, project_first):
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        rec = next(records(data))
        with outbox.open_pair(folder) as client:
            adapter = Importer(client, outbox.transaction)
            require(adapter.stage(rec) == 1, "staged delivery")
            if project_first:
                adapter.project(rec[1], rec[2])
        with outbox.open_pair(folder) as client:
            adapter = Importer(client, outbox.transaction)
            before = client.db.execute("SELECT count(*) FROM facts").fetchone()[0]
            require(before == int(project_first) and adapter.resume() == 1, "resume unfinished row")
            require(adapter.resume() == 0 and client.recover() == [], "finished, no outbox")
            require(sum(adapter.ingest(r) for r in records(data)) == 6, "other observations only")
        return snapshot(folder, data)


def main():
    module, data = library(), inputs()
    if len(sys.argv) == 4 and sys.argv[1] == "--reopen":
        batch = list(records(data))
        if int(sys.argv[3]):
            batch.reverse()
        print(json.dumps(probes(module, sys.argv[2], data, batch), sort_keys=True))
        return
    baseline, additions = run_order(module, data, False)
    backward, reverse_additions = run_order(module, data, True)
    require(backward == baseline and reverse_additions == additions, "same forward and reverse result")
    for projected in (False, True):
        require(cuts(module, data, projected) == baseline, "normal boundary restart")
    original = data["decision_summary"]
    require(all(original[k] is None for k in
                ("production_rate", "settlement", "independently_observed_use")), "missing facts")
    d = data["delivery"]
    v = d["version"]
    result = {
        "projection_sha256": digest(canon(data)), "source_files": len(data["hashes"]),
        "new_observations_per_order": {"delivery_first": additions, "delivery_last_reversed": reverse_additions},
        "normal_boundary_restarts": ["after_observation_commit", "after_D_before_marker"],
        "same_view": baseline,
        "local_development_only": {"pin": v["pin"], "manifest": v["manifest"],
                                   "payload_sha256": v["payload"], "job_sha256": d["job"],
                                   "bytes": sum(v["sizes"]), "wire_tx_rx": d["ledger"]["wire"][:2]},
        "local_inventory_ids": [x["id"] for x in data["inventory"]],
        "local_inventory_payloads": [x["payload"] for x in data["inventory"]],
        "cross_source_link": None, "independent_first_use": None, "finality": None,
        "qualified_quality": None, "settlement": None, "production_rate": None,
        "production_eligible": False,
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
