"""Exact, recoverable local risk reservations; no evaluation or reward authority.

One trusted SQLite owner serializes allocations. This does not persist the
evaluator's data-stream prefix, prevent rollback of copied databases, or establish
distributed consensus. Retrying a reservation cannot authorize another reveal
or a fresh statistical process under the same allocated alpha.
"""

from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3

from sequential_utility import Contract, PairedUnit, Readback, Refusal, replay, risk_share

MAX_TRIALS = 4096
MAX_DATABASE_BYTES = 8 * 1024 * 1024
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_SCHEMA = (
    ("table", "risk_plan_v1",
     "CREATE TABLE risk_plan_v1 (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)"),
    ("table", "risk_reservations_v1",
     "CREATE TABLE risk_reservations_v1 (ordinal INTEGER PRIMARY KEY, "
     "trial_id TEXT NOT NULL UNIQUE, contract_sha256 TEXT NOT NULL, "
     "numerator TEXT NOT NULL, denominator TEXT NOT NULL)"),
)


class Indeterminate(RuntimeError):
    """Commit or close was uncertain; reopen and reconcile the same trial identity."""


@dataclass(frozen=True)
class RiskPlan:
    plan_id: str
    protocol_sha256: str
    global_alpha: Fraction
    maximum_trials: int


@dataclass(frozen=True)
class Allocation:
    plan_binding: str
    ordinal: int
    trial_id: str
    contract_sha256: str
    alpha: Fraction
    evaluation_execution_authorized: bool = field(default=False, init=False)
    production_adoption_authorized: bool = field(default=False, init=False)
    production_reward_authorized: bool = field(default=False, init=False)


@dataclass(frozen=True)
class Snapshot:
    plan: RiskPlan
    plan_binding: str
    allocations: tuple[Allocation, ...]
    spent_alpha: Fraction
    remaining_alpha: Fraction
    production_reward_authorized: bool = field(default=False, init=False)


@dataclass(frozen=True)
class ReservedReadback:
    allocation: Allocation
    diagnostic: Readback
    stream_prefix_persisted: bool = field(default=False, init=False)
    statistical_process_continuity_verified: bool = field(default=False, init=False)
    evaluation_execution_authorized: bool = field(default=False, init=False)
    production_adoption_authorized: bool = field(default=False, init=False)
    production_reward_authorized: bool = field(default=False, init=False)


def _identity(value, pattern, name):
    if type(value) is not str or pattern.fullmatch(value) is None:
        raise Refusal(f"{name}: malformed or unbounded identity")


def _pair(value):
    value = Fraction(value)
    return [str(value.numerator), str(value.denominator)]


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def contract_digest(contract: Contract) -> str:
    """Validate and bind every frozen Contract field except its assigned alpha."""
    replay(contract, ())
    value = asdict(contract)
    del value["alpha"]
    value["minimum_gain"] = _pair(contract.minimum_gain)
    value["stakes"] = [_pair(stake) for stake in contract.stakes]
    for item, axis in zip(value["costs"], contract.costs, strict=True):
        item["maximum"] = _pair(axis.maximum)
        item["utility_per_unit"] = _pair(axis.utility_per_unit)
    return hashlib.sha256(
        b"hepta.sequential-contract-without-alpha.v1\0" + _canonical(value).encode("ascii")
    ).hexdigest()


class RiskLedger:
    """A finite local reservation owner; existing trial IDs can only be reconciled."""

    def __init__(self, path, plan: RiskPlan, *, timeout_ms=5000):
        if type(plan) is not RiskPlan:
            raise Refusal("plan: exact RiskPlan type required")
        _identity(plan.plan_id, _LABEL, "plan_id")
        _identity(plan.protocol_sha256, _DIGEST, "protocol_sha256")
        risk_share(plan.global_alpha, 1)
        if type(plan.maximum_trials) is not int or not 1 <= plan.maximum_trials <= MAX_TRIALS:
            raise Refusal("maximum_trials: expected integer in [1,4096]")
        if type(timeout_ms) is not int or not 0 <= timeout_ms <= 10000:
            raise Refusal("timeout_ms: expected integer in [0,10000]")
        self._path = Path(path).absolute()
        self._plan = plan
        self._timeout_ms = timeout_ms
        self._payload = _canonical({
            "schema": "hepta-sequential-risk-plan-v1",
            "plan_id": plan.plan_id,
            "protocol_sha256": plan.protocol_sha256,
            "global_alpha": _pair(plan.global_alpha),
            "maximum_trials": plan.maximum_trials,
        })
        self._binding = hashlib.sha256(self._payload.encode("ascii")).hexdigest()

    @classmethod
    def create(cls, path, plan: RiskPlan, *, timeout_ms=5000):
        ledger = cls(path, plan, timeout_ms=timeout_ms)
        try:
            descriptor = os.open(ledger._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(descriptor)
        except OSError as error:
            raise Refusal("create requires an exclusive new local file") from error
        # A failed initialization leaves its file for reconciliation, never a reset.
        with ledger._transaction(write=True) as connection:
            for _, _, statement in _SCHEMA:
                connection.execute(statement)
            connection.execute("INSERT INTO risk_plan_v1 VALUES (1, ?)", (ledger._payload,))
            ledger._state(connection)
        return ledger

    @classmethod
    def open(cls, path, plan: RiskPlan, *, timeout_ms=5000):
        ledger = cls(path, plan, timeout_ms=timeout_ms)
        ledger.snapshot()
        return ledger

    @contextmanager
    def _transaction(self, *, write):
        connection = None
        try:
            if self._path.is_symlink() or not self._path.is_file():
                raise Refusal("an existing regular local ledger file is required")
            if self._path.stat().st_size > MAX_DATABASE_BYTES:
                raise Refusal("ledger exceeds bounded file size")
            connection = sqlite3.connect(
                self._path.as_uri() + "?mode=rw", uri=True,
                timeout=self._timeout_ms / 1000, isolation_level=None,
            )
            connection.execute("PRAGMA synchronous = EXTRA")
            if connection.execute("PRAGMA synchronous").fetchone() != (3,):
                raise Refusal("synchronous=EXTRA is required")
            if connection.execute("PRAGMA journal_mode").fetchone() != ("delete",):
                raise Refusal("DELETE journal mode is required")
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
            if write:
                try:
                    connection.commit()
                except Exception as error:
                    raise Indeterminate("commit uncertain; reconcile the same trial ID") from error
            else:
                connection.rollback()
        except (sqlite3.Error, OSError) as error:
            raise Refusal("local SQLite operation refused") from error
        finally:
            if connection is not None:
                try:
                    connection.close()
                except Exception as error:
                    raise Indeterminate("close uncertain; reconcile the same trial ID") from error

    def _state(self, connection) -> Snapshot:
        schema = connection.execute(
            "SELECT type, name, sql FROM sqlite_master "
            "WHERE substr(name, 1, 7) != 'sqlite_' ORDER BY name"
        ).fetchall()
        if schema != list(_SCHEMA):
            raise Refusal("foreign or changed ledger schema")
        if connection.execute(
            "SELECT id, payload FROM risk_plan_v1 LIMIT 2"
        ).fetchall() != [(1, self._payload)]:
            raise Refusal("frozen risk plan changed")
        rows = connection.execute(
            "SELECT ordinal, trial_id, contract_sha256, numerator, denominator "
            "FROM risk_reservations_v1 ORDER BY ordinal LIMIT ?",
            (self._plan.maximum_trials + 1,),
        ).fetchall()
        if len(rows) > self._plan.maximum_trials:
            raise Refusal("reservation count exceeds frozen limit")
        allocations, identities, spent = [], set(), Fraction(0)
        for ordinal, row in enumerate(rows, 1):
            number, trial_id, digest, numerator, denominator = row
            if type(number) is not int or number != ordinal:
                raise Refusal("reservation ordinals must be a complete contiguous prefix")
            _identity(trial_id, _LABEL, "retained trial_id")
            _identity(digest, _DIGEST, "retained contract_sha256")
            if trial_id in identities:
                raise Refusal("duplicate retained trial identity")
            identities.add(trial_id)
            alpha = risk_share(self._plan.global_alpha, ordinal)
            if [numerator, denominator] != _pair(alpha):
                raise Refusal("retained alpha differs from its exact ordinal share")
            spent += alpha
            if spent > self._plan.global_alpha:
                raise Refusal("global risk budget exceeded")
            allocations.append(Allocation(self._binding, ordinal, trial_id, digest, alpha))
        expected = self._plan.global_alpha * Fraction(len(rows), len(rows) + 1)
        if spent != expected:
            raise Refusal("cumulative allocation invariant failed")
        return Snapshot(self._plan, self._binding, tuple(allocations), spent,
                        self._plan.global_alpha - spent)

    def snapshot(self) -> Snapshot:
        with self._transaction(write=False) as connection:
            return self._state(connection)

    def reserve(self, trial_id: str, contract_sha256: str) -> Allocation:
        """Commit one new reservation, or recover the identical old reservation.

        Neither outcome permits a new reveal or resetting an existing e-process.
        """
        _identity(trial_id, _LABEL, "trial_id")
        _identity(contract_sha256, _DIGEST, "contract_sha256")
        with self._transaction(write=True) as connection:
            state = self._state(connection)
            for allocation in state.allocations:
                if allocation.trial_id == trial_id:
                    if allocation.contract_sha256 != contract_sha256:
                        raise Refusal("trial ID conflicts with its frozen contract")
                    return allocation
            ordinal = len(state.allocations) + 1
            if ordinal > self._plan.maximum_trials:
                raise Refusal("frozen trial count is exhausted")
            alpha = risk_share(self._plan.global_alpha, ordinal)
            if state.spent_alpha + alpha > self._plan.global_alpha:
                raise Refusal("global risk budget would be exceeded")
            connection.execute(
                "INSERT INTO risk_reservations_v1 VALUES (?, ?, ?, ?, ?)",
                (ordinal, trial_id, contract_sha256, *_pair(alpha)),
            )
            return Allocation(self._binding, ordinal, trial_id, contract_sha256, alpha)

    def replay_reserved(self, contract: Contract, units: tuple[PairedUnit, ...]) -> ReservedReadback:
        """Check contract/alpha and return only a caller-supplied prefix diagnostic.

        The owner must retain the same frozen statistical process and complete
        prefix across recovery. This ledger does not persist/compare unit streams:
        different streams or reset e-processes cannot reuse this alpha as new
        qualifying proofs. Persistent evaluator-prefix fencing remains open.
        """
        digest = contract_digest(contract)
        for allocation in self.snapshot().allocations:
            if allocation.trial_id == contract.trial_id:
                if allocation.contract_sha256 != digest or allocation.alpha != contract.alpha:
                    raise Refusal("replay differs from its reserved contract or alpha")
                return ReservedReadback(allocation, replay(contract, units))
        raise Refusal("trial ID has no committed reservation")
