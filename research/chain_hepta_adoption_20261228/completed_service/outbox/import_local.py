"""Import fixed offline evidence into a dedicated, non-production outbox pair."""
from collections import Counter
import json
from pathlib import Path

from project_inputs import canon, digest, require

PROJECTION = "0be06230a6db77e8be2ce49eca07775bba6157b7fed6688e85bb2284213cc59f"
DELIVERY = "local-delivery"
DECISION = "decision-opening"


def validate_delivery(row, declaration_hash):
    version, transfer = row["version"], row["ledger"]
    pin = version["pin"]
    require(row["intent"] == [[pin, declaration_hash]], "actual local namespace")
    require(row["handoff"]["reopened"] and row["handoff"]["reference_removed"], "hand-off")
    require(transfer["verified"] and not transfer["mirror"] and transfer["mode"] == "P",
            "verified complementary visit")
    job = digest(canon({"version": version, "ledger": transfer}))
    require(row["job"] == job, "same job including visit measurements")
    sizes = version["sizes"]
    require(len(sizes) == len(version["leaves"]) == 11, "eleven pieces")
    require(len(transfer["sources"]) == 3 and transfer["payload"] == sum(sizes), "scope")
    assignment = []
    tx = rx = 0
    for n, (peer, ids, sent, received, amount) in enumerate(transfer["sources"]):
        require(peer == n and ids == list(range(n, 11, 3)), "striped delivery")
        require(amount == sum(sizes[i] for i in ids), "payload per provider")
        tx += sent
        rx += received
        assignment.append([pin, peer, amount, amount * row["unit_rate"]])
    require(transfer["wire"] == [tx, rx, 52, 11], "wire counts")
    require(row["credits"] == assignment, "development ledger detail")
    total = sum(r[3] for r in assignment)
    require(row["receipts"] == [[pin, row["local_tip"], job, total]], "prior receipt")
    return pin


def inputs():
    data = json.loads(Path(__file__).with_name("local_inputs.json").read_bytes())
    require(digest(canon(data)) == PROJECTION, "known data fields")
    key = validate_delivery(data["delivery"], data["hashes"]["recap206/declared.json"])
    versions = data["inventory"]
    require(len(versions) == 2 and key not in {v["id"] for v in versions}, "separate version keys")
    require(data["delivery"]["version"]["payload"] not in {v["payload"] for v in versions},
            "different payload digests")
    for row in data["openings"]:
        require(not row["positive_on_both"] and not row["settled"], "local observations")
        require(row["guarded_wire"] == versions[0]["wire"], "local guarded result")
        for event, i in zip(row["decisions"], (0, 1, 0), strict=True):
            require(event["candidate"] == versions[i]["id"] and event["wire"] == versions[i]["wire"],
                    "candidate within its own catalog")
    return data


def records(data):
    delivery = data["delivery"]
    yield DELIVERY, delivery["job"], delivery
    for item in data["openings"]:
        yield DECISION, data["hashes"][item["file"]], item


class Importer:
    """Use a dedicated pair for these two local sources. Only the delivery emits a D fact."""

    def __init__(self, client, transaction):
        self.client = client
        self.tx = transaction
        self.db = client.db
        self.db.execute("""CREATE TABLE IF NOT EXISTS import_observations(
            namespace TEXT NOT NULL, source_id TEXT NOT NULL, details BLOB NOT NULL,
            marked INTEGER NOT NULL DEFAULT 0 CHECK(marked IN (0,1)),
            PRIMARY KEY(namespace, source_id)) WITHOUT ROWID""")

    def stage(self, record):
        kind, source, item = record
        value = canon(item)
        require(any(kind == expected_kind and source == expected_source
                    and value == canon(expected_item)
                    for expected_kind, expected_source, expected_item in records(inputs())),
                "known local evidence before staging")
        with self.tx(self.db):
            new = self.db.execute(
                """INSERT INTO import_observations(namespace,source_id,details)
                   VALUES(?,?,?) ON CONFLICT(namespace,source_id) DO NOTHING""",
                (kind, source, value)).rowcount
            stored, = self.db.execute(
                "SELECT details FROM import_observations WHERE namespace=? AND source_id=?",
                (kind, source)).fetchone()
            require(stored == value, "same local evidence")
        return new

    def unmarked(self):
        for source, value in self.db.execute(
            "SELECT source_id, details FROM import_observations WHERE namespace=? AND marked=0",
            (DELIVERY,)).fetchall():
            yield source, json.loads(value)

    def project(self, source, row):
        # The scope is one pre-existing local intent, not a global service task.
        expected = inputs()["delivery"]
        require(row == expected and source == expected["job"], "original delivery")
        self.client.record(row["intent"][0][0], "D")

    def mark(self, source, row):
        with self.tx(self.db):
            require(self.db.execute("SELECT kind FROM facts WHERE task=?",
                                    (row["intent"][0][0],)).fetchall() == [("D",)],
                    "one delivery only")
            self.db.execute("UPDATE import_observations SET marked=1 WHERE namespace=? AND source_id=?",
                            (DELIVERY, source))

    def resume(self):
        replayed = 0
        for source, row in self.unmarked():
            self.project(source, row)
            self.mark(source, row)
            replayed += 1
        return replayed

    def ingest(self, record):
        inserted = self.stage(record)
        self.resume()
        return inserted


def summarize(openings):
    decisions = [r for item in openings for r in item["decisions"]]
    keys = {(r["request"], r["candidate"], r["action"], r["wire"]) for r in decisions}
    rows = [tuple(r) for item in openings for r in item["reads"]]
    return {
        "delivery_openings": len(openings),
        "observed_decisions": len(decisions),
        "distinct_local_decisions": len(keys),
        "distinct_versions": len({k[1] for k in keys}),
        "distinct_actions": dict(Counter(k[2] for k in keys)),
        "distinct_guarded_readouts": len(set(rows)),
        "raw_guarded_positions": sum(r[-1] for r in rows),
        "one_copy_positions": sum(r[-1] for r in set(rows)),
        "distinct_full_record_digests": len({r["full_record_sha256"] for r in decisions}),
        "distinct_reviews": len({r["review"] for r in decisions}),
        "distinct_evidence_sets": len({r["evidence_set"] for r in decisions}),
        "distinct_floor_digests": len({r["floor_sha256"] for r in decisions}),
    }
