"""Durable per-family statistical allocations; no labels, scoring or authority."""

from contextlib import contextmanager
from fractions import Fraction
import json
from pathlib import Path
import re
import sqlite3

SCHEMA = "hepta.eval-risk-family.v1"
APPLICATION_ID = 0x48524531
OUTCOMES = {"UNKNOWN", "HOLD", "ACCEPT", "REJECT", "FAILED"}
TERMINAL = OUTCOMES - {"UNKNOWN"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("ascii")


def identifier(value):
    require(
        type(value) is str
        and 1 <= len(value) <= 160
        and re.fullmatch(r"[A-Za-z0-9_.:/+-]+", value) is not None,
        "bounded identifier required",
    )
    return value


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def exact_fraction(value):
    require(
        type(value) is list
        and len(value) == 2
        and all(type(x) is str and re.fullmatch(r"[1-9][0-9]{0,79}", x) for x in value),
        "positive exact fraction required",
    )
    result = Fraction(int(value[0]), int(value[1]))
    require(pair(result) == value, "fraction must be reduced and canonical")
    return result


def family_bytes(family):
    require(type(family) is dict, "family object required")
    fields = {
        "family_id",
        "objective_id",
        "evaluation_unit",
        "data_owner_id",
        "numeric_profile_id",
    }
    require(
        set(family) == fields | {"schema", "alpha", "max_rounds"},
        "complete family fields",
    )
    require(family["schema"] == SCHEMA, "family schema")
    for name in fields:
        identifier(family[name])
    require(0 < exact_fraction(family["alpha"]) < 1, "alpha must be below one")
    require(
        type(family["max_rounds"]) is int and 1 <= family["max_rounds"] <= 1000000,
        "bounded round capacity required",
    )
    return canonical(family)


def plan_bytes(plan):
    require(type(plan) is dict, "plan object required")
    fields = {
        "request_id",
        "panel_id",
        "candidate_set_id",
        "source_freeze_id",
        "evaluation_profile_id",
    }
    require(
        set(plan) == fields | {"claims", "sample_count"}, "complete allocation fields"
    )
    for name in fields:
        identifier(plan[name])
    claims = plan["claims"]
    require(type(claims) is list and 1 <= len(claims) <= 1024, "bounded claims")
    for claim in claims:
        identifier(claim)
    require(claims == sorted(set(claims)), "distinct sorted claims required")
    require(
        type(plan["sample_count"]) is int and 1 <= plan["sample_count"] <= 100000000,
        "positive fixed sample count required",
    )
    return canonical(plan)


@contextmanager
def transaction(connection):
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield
        connection.commit()
    except BaseException:
        connection.rollback()
        raise


class RiskLedger:
    """One immutable risk family per file; allocations never refund or reset."""

    def __init__(self, path, family, *, create=False):
        self.path = Path(path).resolve()
        self.expected_family = family_bytes(family)
        self.alpha = exact_fraction(self.family["alpha"])
        if create:
            # Keep an incomplete initialization on failure; never replace a file.
            with self.path.open("xb"):
                pass
        require(self.path.is_file(), "existing ledger required")
        self.connection = sqlite3.connect(
            self.path.as_uri() + "?mode=rw", uri=True, timeout=10, isolation_level=None
        )
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys=ON")
        self.connection.execute("PRAGMA synchronous=FULL")
        try:
            if create:
                require(
                    self.connection.execute("PRAGMA journal_mode=WAL").fetchone()[0]
                    == "wal",
                    "WAL mode required",
                )
                with transaction(self.connection):
                    self.connection.execute(f"PRAGMA application_id={APPLICATION_ID}")
                    self.connection.execute("PRAGMA user_version=1")
                    self.connection.execute(
                        "CREATE TABLE family (singleton INTEGER PRIMARY KEY CHECK(singleton=1), manifest BLOB NOT NULL)"
                    )
                    self.connection.execute(
                        "CREATE TABLE allocation (round INTEGER PRIMARY KEY CHECK(round>0), request_id TEXT NOT NULL UNIQUE, panel_id TEXT NOT NULL UNIQUE, plan BLOB NOT NULL, alpha_n TEXT NOT NULL, alpha_d TEXT NOT NULL)"
                    )
                    self.connection.execute(
                        "CREATE TABLE outcome (event INTEGER PRIMARY KEY, round INTEGER NOT NULL REFERENCES allocation(round), status TEXT NOT NULL, result_id TEXT NOT NULL)"
                    )
                    self.connection.execute(
                        "INSERT INTO family VALUES (1, ?)", (self.expected_family,)
                    )
            self._check_family()
        except BaseException:
            self.connection.close()
            raise

    @property
    def family(self):
        return json.loads(self.expected_family)

    def close(self):
        self.connection.close()

    def _check_family(self):
        require(
            self.connection.execute("PRAGMA application_id").fetchone()[0]
            == APPLICATION_ID
            and self.connection.execute("PRAGMA user_version").fetchone()[0] == 1
            and self.connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal",
            "ledger schema identity",
        )
        rows = self.connection.execute(
            "SELECT singleton, manifest FROM family"
        ).fetchall()
        require(
            len(rows) == 1
            and rows[0]["singleton"] == 1
            and bytes(rows[0]["manifest"]) == self.expected_family,
            "immutable family mismatch",
        )

    def _ticket(self, row):
        plan = json.loads(bytes(row["plan"]))
        require(plan_bytes(plan) == bytes(row["plan"]), "stored allocation plan")
        require(
            row["request_id"] == plan["request_id"]
            and row["panel_id"] == plan["panel_id"],
            "stored request/panel binding",
        )
        ordinal = row["round"]
        require(1 <= ordinal <= self.family["max_rounds"], "stored round range")
        alpha = self.alpha / (ordinal * (ordinal + 1))
        require([row["alpha_n"], row["alpha_d"]] == pair(alpha), "stored exact alpha")
        events = self.connection.execute(
            "SELECT status, result_id FROM outcome WHERE round=? ORDER BY event",
            (ordinal,),
        ).fetchall()
        previous = None
        for event in events:
            require(event["status"] in OUTCOMES, "stored outcome status")
            identifier(event["result_id"])
            require(
                previous is None or previous == "UNKNOWN", "stored terminal rewrite"
            )
            require(
                not (previous == event["status"] == "UNKNOWN"),
                "duplicate unknown event",
            )
            previous = event["status"]
        return {
            "schema": "hepta.eval-risk-allocation.v1",
            "family": self.family,
            "plan": plan,
            "round": ordinal,
            "alpha_round": pair(alpha),
            "alpha_per_claim": pair(alpha / len(plan["claims"])),
            "status": "RESERVED" if not events else events[-1]["status"],
            "result_id": None if not events else events[-1]["result_id"],
            "budget_spent": True,
            "authorizes_execution_or_data_release": False,
            "establishes_independence_or_validates_decision": False,
        }

    def readback(self, request_id):
        identifier(request_id)
        self._check_family()
        row = self.connection.execute(
            "SELECT * FROM allocation WHERE request_id=?", (request_id,)
        ).fetchone()
        return None if row is None else self._ticket(row)

    def allocate(self, plan):
        frozen = plan_bytes(plan)
        plan = json.loads(frozen)
        with transaction(self.connection):
            self._check_family()
            row = self.connection.execute(
                "SELECT * FROM allocation WHERE request_id=?", (plan["request_id"],)
            ).fetchone()
            if row is not None:
                require(bytes(row["plan"]) == frozen, "request binding mismatch")
                result = self._ticket(row)
            else:
                size, last = self.connection.execute(
                    "SELECT COUNT(*), COALESCE(MAX(round), 0) FROM allocation"
                ).fetchone()
                require(size == last, "allocation sequence gap")
                ordinal = last + 1
                require(
                    ordinal <= self.family["max_rounds"], "round capacity exhausted"
                )
                require(
                    self.connection.execute(
                        "SELECT 1 FROM allocation WHERE panel_id=?", (plan["panel_id"],)
                    ).fetchone()
                    is None,
                    "panel identity already allocated",
                )
                alpha = self.alpha / (ordinal * (ordinal + 1))
                self.connection.execute(
                    "INSERT INTO allocation VALUES (?, ?, ?, ?, ?, ?)",
                    (
                        ordinal,
                        plan["request_id"],
                        plan["panel_id"],
                        frozen,
                        *pair(alpha),
                    ),
                )
                result = self._ticket(
                    self.connection.execute(
                        "SELECT * FROM allocation WHERE round=?", (ordinal,)
                    ).fetchone()
                )
        # Return only after the durable commit; a lost reply must use readback.
        return result

    def record_outcome(self, request_id, status, result_id):
        identifier(request_id)
        identifier(result_id)
        require(type(status) is str and status in OUTCOMES, "declared outcome status")
        with transaction(self.connection):
            self._check_family()
            row = self.connection.execute(
                "SELECT * FROM allocation WHERE request_id=?", (request_id,)
            ).fetchone()
            require(row is not None, "allocation required before outcome")
            old = self._ticket(row)
            if (old["status"], old["result_id"]) != (status, result_id):
                require(old["status"] not in TERMINAL, "terminal outcome is immutable")
                require(
                    not (old["status"] == status == "UNKNOWN"),
                    "unknown result identity mismatch",
                )
                self.connection.execute(
                    "INSERT INTO outcome(round, status, result_id) VALUES (?, ?, ?)",
                    (row["round"], status, result_id),
                )
            result = self._ticket(row)
        return result

    def audit(self):
        with transaction(self.connection):
            self._check_family()
            require(
                self.connection.execute("PRAGMA quick_check").fetchone()[0] == "ok",
                "SQLite check",
            )
            require(
                not self.connection.execute("PRAGMA foreign_key_check").fetchall(),
                "foreign keys",
            )
            rows = self.connection.execute(
                "SELECT * FROM allocation ORDER BY round"
            ).fetchall()
            require(
                [r["round"] for r in rows] == list(range(1, len(rows) + 1)),
                "contiguous allocations",
            )
            tickets = [self._ticket(row) for row in rows]
            spent = sum(
                (
                    Fraction(int(t["alpha_round"][0]), int(t["alpha_round"][1]))
                    for t in tickets
                ),
                Fraction(0),
            )
            expected = self.alpha * len(rows) / (len(rows) + 1)
            require(spent == expected and spent < self.alpha, "telescoping budget")
            return {
                "family": self.family,
                "rounds": len(rows),
                "spent": pair(spent),
                "remaining_infinite_schedule": pair(self.alpha - spent),
                "outcomes_do_not_refund": True,
                "tickets": tickets,
            }
