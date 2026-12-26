"""Local SQLite shadow only. The child reads decisions through an independent connection."""
from contextlib import closing
import sqlite3

from dispatch_policy import validate, wire
from head_profile import evaluate_checked, sha, stable
from prefix import require


class Journal:
    def __init__(self, path, policy, graph):
        self.graph_key = bytes.fromhex(validate(policy, graph))
        self.policy = policy
        self.writer = sqlite3.connect(path)
        self.writer.execute("PRAGMA synchronous=FULL")
        require(self.writer.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",), "journal")
        with self.writer:
            self.writer.execute("CREATE TABLE IF NOT EXISTS route "
                                "(req BLOB PRIMARY KEY, definition BLOB NOT NULL, "
                                "decision BLOB NOT NULL, result BLOB) WITHOUT ROWID")
        self.reader = sqlite3.connect(path)
        self.reader.execute("PRAGMA query_only=ON")

    def close(self):
        self.reader.close()
        self.writer.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def read(self, key):
        with closing(self.reader.execute(
                "SELECT definition,decision,result FROM route WHERE req=?", (key,))) as rows:
            return rows.fetchone()

    def request(self, name):
        return sha(b"shadow.dispatch.request.v1\0" + stable(name))

    def stage(self, items):
        require(1 <= len(items) <= 32 and not self.writer.in_transaction, "pending write")
        with self.writer:
            for name, batch in items:
                key = self.request(name)
                record = (self.graph_key, wire(self.policy.decide(name, batch)))
                self.writer.execute("INSERT INTO route VALUES (?,?,?,NULL) "
                                    "ON CONFLICT(req) DO NOTHING", (key, *record))
                with closing(self.writer.execute(
                        "SELECT definition,decision FROM route WHERE req=?", (key,))) as cur:
                    require(cur.fetchone() == record, "request already bound")

    def selected(self, name, batch):
        key = self.request(name)
        value = self.read(key)
        require(value is not None and value[0] == self.graph_key, "decision not committed")
        decision = self.policy.decide(name, batch)
        require(wire(decision) == value[1], "different decision")
        edge = decision["selected_edge_id"]
        if edge == self.policy.defer:
            output = None
            stamp = b"\x00"
        else:
            child = dict(self.policy.edges)[edge]
            scores, (stop, receipt) = evaluate_checked(child, batch)
            output = None if stop else scores[:-2].index(max(scores[:-2]))
            stamp = b"\x01"+receipt
        digest = sha(b"shadow.dispatch.suggestion.v1\0"+self.graph_key+value[1]+stamp)
        require(value[2] is None or value[2] == digest, "different result")
        return key, value[1], digest, output, edge

    def complete(self, items):
        require(1 <= len(items) <= 32 and not self.writer.in_transaction, "pending completion")
        results = [self.selected(name, batch) for name, batch in items]
        with self.writer:
            for key, decision, digest, _, _ in results:
                cur = self.writer.execute(
                    "UPDATE route SET result=? WHERE req=? AND definition=? AND decision=? "
                    "AND (result IS NULL OR result=?)",
                    (digest, key, self.graph_key, decision, digest))
                require(cur.rowcount == 1, "completion changed")
        return results
