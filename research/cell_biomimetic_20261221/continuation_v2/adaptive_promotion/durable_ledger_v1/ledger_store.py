"""Persistent alpha reservations alongside the actual experimental CellOwner."""
from dataclasses import asdict
from fractions import Fraction
import json
import os
from pathlib import Path
import time
from bindings import CellOwner, OwnerLimits, RequestConflict, _token, _hex, digest, exact, EXACT_SHA256
from ledger_contract import campaign, protocol, canonical, wire, ratio, partition, identity, owner_budget, batch_claims

SCHEMA = (
    "CREATE TABLE promotion_campaign(singleton INTEGER PRIMARY KEY CHECK(singleton=1), record TEXT NOT NULL, digest TEXT NOT NULL, next_j INTEGER NOT NULL)",
    "CREATE TABLE promotion_attempts(j INTEGER PRIMARY KEY, request TEXT UNIQUE NOT NULL, protocol TEXT NOT NULL, protocol_digest TEXT NOT NULL, reservation TEXT NOT NULL, state TEXT NOT NULL, batch TEXT, batch_digest TEXT, submission TEXT, final TEXT)",
    "CREATE TABLE promotion_seen(kind TEXT NOT NULL, source TEXT NOT NULL, name TEXT NOT NULL, j INTEGER NOT NULL, PRIMARY KEY(kind,name))",
    "CREATE TABLE promotion_events(event INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, j INTEGER, record TEXT NOT NULL, wall_time_ns INTEGER NOT NULL, pid INTEGER NOT NULL)",
    "CREATE TABLE promotion_calls(j INTEGER NOT NULL, ordinal INTEGER NOT NULL, arm TEXT NOT NULL, phase TEXT NOT NULL, start_event INTEGER NOT NULL, finish_event INTEGER, raw TEXT, elapsed_ns INTEGER, work_units INTEGER, pid INTEGER NOT NULL, PRIMARY KEY(j,ordinal,arm))",
)


def protocol_digest(spec):
    return digest(["hepta.adaptive-promotion.protocol.v1", spec])


class LedgerStore:
    @classmethod
    def create(cls, directory, config):
        config = campaign(config)
        root = Path(directory).absolute()
        root.mkdir(parents=True, exist_ok=False)
        limits = OwnerLimits(max_cells=config["max_attempts"], max_intents=config["max_attempts"],
                             max_checkpoints=2 * config["max_attempts"],
                             max_epochs=2 * config["max_attempts"])
        owner = CellOwner(root / "owner.sqlite", limits=limits)
        config_digest = digest(["hepta.adaptive-promotion.campaign.v1", config])
        owner._begin()
        try:
            for statement in SCHEMA:
                owner.db.execute(statement)
            owner.db.execute("INSERT INTO promotion_campaign VALUES(1,?,?,1)",
                             (canonical(config), config_digest))
            owner.db.commit()
        except BaseException:
            owner.db.rollback()
            owner.close()
            raise
        anchor = dict(schema="hepta.adaptive-promotion.anchor.v1", database="owner.sqlite",
                      campaign=config, campaign_digest=config_digest)
        with (root / "LEDGER.json").open("x", encoding="utf-8") as f:
            f.write(canonical(anchor) + "\n")
            f.flush()
            os.fsync(f.fileno())
        return cls(root, owner, config, config_digest)

    @classmethod
    def open(cls, directory, expected_campaign_digest):
        _hex(expected_campaign_digest)
        root = Path(directory).absolute()
        if not root.is_dir() or root.is_symlink():
            raise ValueError("retained ledger directory required")
        for name in ("LEDGER.json", "owner.sqlite"):
            p = root / name
            if not p.is_file() or p.is_symlink() or p.stat().st_size == 0:
                raise ValueError("retained ledger is missing; never recreate on open")
        anchor = json.loads((root / "LEDGER.json").read_text())
        config = campaign(anchor["campaign"])
        expected = digest(["hepta.adaptive-promotion.campaign.v1", config])
        if (anchor.get("schema") != "hepta.adaptive-promotion.anchor.v1"
                or anchor.get("database") != "owner.sqlite"
                or anchor.get("campaign_digest") != expected_campaign_digest
                or expected != expected_campaign_digest):
            raise ValueError("retained campaign differs; no budget reset")
        owner = CellOwner(root / "owner.sqlite")
        try:
            return cls(root, owner, config, expected)
        except BaseException:
            owner.close()
            raise

    def __init__(self, root, owner, config, config_digest):
        self.root, self.owner, self.db = root, owner, owner.db
        self.config, self.config_digest = config, config_digest
        self.owner._begin()
        try:
            self._check_retained()
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def _check_retained(self):
        config, config_digest = self.config, self.config_digest
        retained = self.db.execute("SELECT * FROM promotion_campaign WHERE singleton=1").fetchone()
        if (retained is None or retained["record"] != canonical(config)
                or retained["digest"] != config_digest):
            raise ValueError("original campaign record required")
        rows = list(self.db.execute("SELECT * FROM promotion_attempts ORDER BY j"))
        if ([r["j"] for r in rows] != list(range(1, retained["next_j"]))
                or not 1 <= retained["next_j"] <= config["max_attempts"] + 1):
            raise ValueError("allocation frontier is inconsistent")
        for row in rows:
            spec = protocol(json.loads(row["protocol"]), config)
            receipt = json.loads(row["reservation"])
            content = dict(receipt)
            claimed = content.pop("receipt_digest")
            alphas = exact.allocation(ratio(config["delta"], "delta", proper=True), row["j"],
                                      tuple(ratio(m["weight"], "weight") for m in spec["metrics"]))
            if (row["protocol_digest"] != protocol_digest(spec) or claimed != digest(content)
                    or receipt["campaign_digest"] != config_digest or receipt["j"] != row["j"]
                    or receipt["request"] != row["request"]
                    or receipt["protocol_digest"] != row["protocol_digest"]
                    or receipt["alphas"] != wire(alphas) or receipt["exact_source_sha256"] != EXACT_SHA256):
                raise ValueError("original frozen allocation is inconsistent")
            found = self.db.execute("SELECT identity FROM cells WHERE partition=?",
                                    (partition(config, row["j"]).digest,)).fetchone()
            if found is None or json.loads(found["identity"]) != asdict(identity(config_digest, row["protocol_digest"])):
                raise ValueError("original scoring partition is missing")
            event = self.db.execute("SELECT * FROM promotion_events WHERE event=?",
                                    (receipt["freeze_event"],)).fetchone()
            if (event is None or event["kind"] != "PROTOCOL_FROZEN" or event["j"] != row["j"]
                    or json.loads(event["record"]) != dict(request=row["request"],
                                                           protocol_digest=row["protocol_digest"])):
                raise ValueError("original pre-data protocol event is missing")
        self._check_consumption(rows)

    def _check_consumption(self, rows):
        submitted = []
        for row in rows:
            if row["state"] not in ("RESERVED", "READY", "CLAIMED", "FINAL", "REJECTED", "ABANDONED"):
                raise ValueError("unknown attempt state")
            if row["batch"] is None:
                if (row["state"] not in ("RESERVED", "ABANDONED")
                        or row["batch_digest"] is not None or row["submission"] is not None):
                    raise ValueError("missing retained batch")
                continue
            batch, receipt = json.loads(row["batch"]), json.loads(row["submission"])
            reservation, spec = json.loads(row["reservation"]), json.loads(row["protocol"])
            if (digest(["batch", batch]) != row["batch_digest"] or receipt["j"] != row["j"]
                    or receipt["protocol_digest"] != row["protocol_digest"]
                    or receipt["batch_digest"] != row["batch_digest"]):
                raise ValueError("retained batch binding differs")
            event = self.db.execute("SELECT * FROM promotion_events WHERE event=?",
                                    (receipt["event"],)).fetchone()
            if (event is None or event["kind"] != "BATCH_RETAINED" or event["j"] != row["j"]
                    or event["event"] <= reservation["freeze_event"]):
                raise ValueError("batch did not follow its frozen protocol")
            try:
                errors, claims = batch_claims(batch, reservation, spec)
                parsed = True
            except ValueError as error:
                errors, claims, parsed = ["invalid_batch_contract:" + str(error)[:160]], [], False
            submitted.append((event["event"], row["j"], receipt, errors, claims, parsed,
                              json.loads(event["record"])))
        seen = {}
        for _, j, receipt, errors, claims, parsed, event in sorted(submitted):
            conflicts, consumed = [], 0
            for kind, source, name in claims:
                key = (kind, name)
                if key in seen:
                    conflicts.append(dict(kind=kind, source=source, name=name, first_attempt=seen[key][1]))
                else:
                    seen[key] = (source, j)
                    consumed += 1
            if conflicts:
                errors.append("confirmation_receipt_or_unit_reused")
            if (receipt["accepted"] != (not errors) or receipt["errors"] != errors
                    or receipt["claims_parsed"] != parsed or receipt["new_receipt_claims"] != consumed
                    or receipt["conflicts"] != conflicts or receipt["attempt_spent"] is not True
                    or event != dict(batch_digest=receipt["batch_digest"], errors=errors,
                                     new_receipt_claims=consumed, conflicts=len(conflicts))):
                raise ValueError("original batch admission or consumption differs")
        actual = {(r["kind"], r["name"]): (r["source"], r["j"])
                  for r in self.db.execute("SELECT * FROM promotion_seen")}
        if actual != seen:
            raise ValueError("global confirmation receipt history is missing or inconsistent")

    def close(self):
        self.owner.close()

    def _event(self, kind, j, record):
        return self.db.execute("INSERT INTO promotion_events(kind,j,record,wall_time_ns,pid) VALUES(?,?,?,?,?)",
                               (kind, j, canonical(record, 262144), time.time_ns(), os.getpid())).lastrowid

    def _row(self, key):
        _token(key)
        row = self.db.execute("SELECT * FROM promotion_attempts WHERE request=?", (key,)).fetchone()
        if row is None:
            raise ValueError("unknown reserved attempt")
        return dict(row)

    def _snapshot(self, row):
        return {k: json.loads(row[k]) if row[k] is not None else None
                for k in ("protocol", "reservation", "submission", "final")} | {
                    "j": row["j"], "request": row["request"], "state": row["state"],
                    "protocol_digest": row["protocol_digest"], "batch_digest": row["batch_digest"]}

    def inspect(self, key):
        return self._snapshot(self._row(key))

    def frontier(self):
        return self.db.execute("SELECT next_j FROM promotion_campaign WHERE singleton=1").fetchone()[0]

    def reserve(self, key, spec):
        _token(key)
        spec = protocol(spec, self.config)
        encoded, pdigest = canonical(spec), protocol_digest(spec)
        self.owner._begin()
        try:
            prior = self.db.execute("SELECT * FROM promotion_attempts WHERE request=?", (key,)).fetchone()
            if prior is not None:
                if prior["protocol"] != encoded:
                    self._event("RESERVATION_CONFLICT", prior["j"], dict(request=key, proposed_protocol=pdigest))
                    self.db.commit()
                    raise RequestConflict("same key has another immutable pre-data protocol")
                self._event("RESERVATION_REPLAY", prior["j"], dict(request=key))
                self.db.commit()
                return json.loads(prior["reservation"])
            j = self.frontier()
            if j > self.config["max_attempts"]:
                self._event("ALLOCATION_EXHAUSTED", None, dict(request=key))
                self.db.commit()
                raise ValueError("retained attempt capacity exhausted; no reset or eviction")
            alphas = exact.allocation(ratio(self.config["delta"], "delta", proper=True), j,
                                      tuple(ratio(m["weight"], "weight") for m in spec["metrics"]))
            freeze_event = self._event("PROTOCOL_FROZEN", j, dict(request=key, protocol_digest=pdigest))
            receipt = dict(schema="hepta.adaptive-promotion.reservation.v1", campaign_digest=self.config_digest,
                           j=j, request=key, protocol_digest=pdigest, freeze_event=freeze_event,
                           alphas=wire(alphas), exact_source_sha256=EXACT_SHA256)
            receipt["receipt_digest"] = digest(receipt)
            from ledger_scoring import ScoringComponent
            component = ScoringComponent(self, j, spec, None)
            budget = owner_budget(self.config, spec)
            self.owner.create(partition(self.config, j), component,
                              retrieval_view={"reservation_digest": receipt["receipt_digest"]},
                              budget=budget, total_work_units=budget.max_work_units, _transaction_open=True)
            self.db.execute("INSERT INTO promotion_attempts VALUES(?,?,?,?,?,'RESERVED',NULL,NULL,NULL,NULL)",
                            (j, key, encoded, pdigest, canonical(receipt)))
            self.db.execute("UPDATE promotion_campaign SET next_j=? WHERE singleton=1", (j + 1,))
            self.db.commit()
            return receipt
        except BaseException:
            self.db.rollback()
            raise

    def audit(self):
        attempts = [self._snapshot(dict(r)) for r in self.db.execute("SELECT * FROM promotion_attempts ORDER BY j")]
        calls = [dict(r) for r in self.db.execute("SELECT * FROM promotion_calls ORDER BY j,ordinal,arm")]
        for r in calls:
            if r["raw"] is not None:
                r["raw"] = json.loads(r["raw"])
        events = [dict(r) for r in self.db.execute("SELECT * FROM promotion_events ORDER BY event")]
        for event in events:
            event["record"] = json.loads(event["record"])
        return dict(campaign=self.config, campaign_digest=self.config_digest,
                    next_j=self.frontier(), attempts=attempts, calls=calls, events=events,
                    seen=[dict(r) for r in self.db.execute("SELECT * FROM promotion_seen ORDER BY kind,source,name")],
                    owner_intents=[dict(r) for r in self.db.execute("SELECT * FROM intents ORDER BY partition,request")],
                    owner_cost_observations=[dict(r) for r in self.db.execute("SELECT * FROM attempts ORDER BY rowid")])
