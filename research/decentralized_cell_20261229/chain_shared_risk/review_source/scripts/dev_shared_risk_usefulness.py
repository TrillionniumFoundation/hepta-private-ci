"""Shared conditional risk accounting over the existing multicontrol ledger.

Only one preserved SQLite owner allocates alpha and remembers member exposure.
Worker databases are disposable observation caches, never independent ledgers.
This local component does not authenticate an independent risk owner, survive
rollback of the complete owner database, issue permissions, or settle rewards.
"""
from dataclasses import dataclass
from fractions import Fraction
import json
from pathlib import Path
import sqlite3

from dev_clustered_usefulness import canonical, pin, require
from dev_multicontrol_usefulness import MultiControlEvidenceLedger, MultiControlTerms

SCHEMA = "trnm-shared-owner-multicontrol-usefulness-v1"
CACHE_SCHEMA = "trnm-shared-risk-observation-cache-v1"
MAX_VIEWS = 65_536
MAX_CACHED_TRIALS = 256


@dataclass(frozen=True)
class SharedRiskTerms(MultiControlTerms):
    risk_owner_sha256: str = ""

    def wire(self):
        result = super().wire()
        result.update(schema=SCHEMA, risk_owner_sha256=pin(self.risk_owner_sha256))
        return result


class _SharedLedger(MultiControlEvidenceLedger):
    schema = SCHEMA
    additional_schema = MultiControlEvidenceLedger.additional_schema + """
        CREATE TABLE risk_owner(singleton INTEGER PRIMARY KEY CHECK(singleton=1),
            identity TEXT NOT NULL);
        CREATE TABLE risk_views(identity TEXT PRIMARY KEY);
    """

    def owner_identity(self):
        row = self.db.execute("SELECT identity FROM risk_owner WHERE singleton=1").fetchone()
        require(row is not None, "SHARED_RISK_OWNER_UNINITIALIZED")
        return pin(row[0])

    def validate_terms(self, record):
        super().validate_terms(record)
        require(record["risk_owner_sha256"] == self.owner_identity(),
                "SHARED_RISK_OWNER_MISMATCH")


class SharedRiskOwner:
    """One authoritative writer using the original ledger tables/transactions.

    Other original ledgers do not acquire this owner's risk allocation. Existing
    expenditure must be accounted for externally before funding this fresh
    namespace. Creating or copying an owner file is not an independent witness.
    """

    @classmethod
    def create(cls, path, owner_sha256, alpha_total=Fraction(1, 20)):
        identity = pin(owner_sha256)
        ledger = _SharedLedger.create(path, alpha_total)
        try:
            with ledger.transaction():
                ledger.db.execute("INSERT INTO risk_owner VALUES(1,?)", (identity,))
        finally:
            ledger.close()
        return cls(path, identity)

    def __init__(self, path, owner_sha256):
        expected = pin(owner_sha256)
        self.ledger = _SharedLedger(path)
        try:
            require(self.ledger.owner_identity() == expected, "SHARED_RISK_OWNER_MISMATCH")
            self.identity = expected
        except BaseException:
            self.ledger.close()
            raise

    def close(self):
        self.ledger.close()

    def bind_view(self, view_sha256):
        identity = pin(view_sha256)
        with self.ledger.transaction():
            prior = self.ledger.db.execute("SELECT 1 FROM risk_views WHERE identity=?",
                                          (identity,)).fetchone()
            if prior is not None:
                return
            count = self.ledger.db.execute("SELECT count(*) FROM risk_views").fetchone()[0]
            require(count < MAX_VIEWS, "SHARED_RISK_VIEW_CAP")
            self.ledger.db.execute("INSERT INTO risk_views VALUES(?)", (identity,))

    def reserve(self, terms):
        require(type(terms) is SharedRiskTerms, "SHARED_RISK_TERMS_REQUIRED")
        return self.ledger.reserve(terms)

    def commit_cluster(self, trial_id, cluster_id, members):
        return self.ledger.commit_cluster(trial_id, cluster_id, members)

    def complete_cluster(self, trial_id, cluster_id, measurements):
        self.ledger.complete_cluster(trial_id, cluster_id, measurements)
        return self.observation(trial_id)

    def observation(self, trial_id):
        result = self.ledger.observation(trial_id)
        result.update(risk_owner_sha256=self.identity,
                      risk_scope="participating-views-of-one-preserved-owner",
                      independent_risk_owner_authenticated=False)
        return result

    def pending_cluster(self, trial_id):
        with self.ledger.read_snapshot():
            self.ledger.observation(trial_id)
            row = self.ledger.db.execute(
                "SELECT id,ordinal,members FROM clusters WHERE trial=? AND state='pending'",
                (pin(trial_id),)).fetchone()
            return None if row is None else dict(cluster_sha256=row["id"],
                ordinal=row["ordinal"], members=json.loads(row["members"]))

    def budget_observation(self):
        with self.ledger.read_snapshot():
            result = self.ledger.budget_observation()
            result.update(risk_owner_sha256=self.identity,
                          bound_views=self.ledger.db.execute(
                              "SELECT count(*) FROM risk_views").fetchone()[0],
                          risk_scope="participating-views-of-one-preserved-owner",
                          independent_risk_owner_authenticated=False,
                          remote_rollback_resistance=False)
            return result


class CacheRefreshError(RuntimeError):
    """Owner already committed. Reconcile the original trial; do not re-fund."""

    owner_committed = True

    def __init__(self, trial_id):
        super().__init__("SHARED_RISK_OWNER_COMMITTED_CACHE_REFRESH_FAILED")
        self.trial_sha256 = trial_id


class WorkerRiskView:
    """Bounded historical cache. Every mutation and current read calls the owner.

    Owner and cache commits are deliberately separate. A cache error after an
    owner commit is explicit, with the original trial identity for recovery.
    Loss of a cache is not loss of the authoritative trial or exposure history.
    """

    @classmethod
    def create(cls, path, owner, view_sha256):
        require(type(owner) is SharedRiskOwner, "SHARED_RISK_OWNER_REQUIRED")
        view = pin(view_sha256)
        owner.bind_view(view)
        path = Path(path)
        with path.open("xb"):
            pass
        db = sqlite3.connect(path)
        try:
            db.executescript("""
                CREATE TABLE binding(schema TEXT NOT NULL, owner TEXT NOT NULL,
                    view TEXT NOT NULL);
                CREATE TABLE observations(trial TEXT PRIMARY KEY, payload TEXT NOT NULL);
            """)
            db.execute("INSERT INTO binding VALUES(?,?,?)", (CACHE_SCHEMA, owner.identity, view))
            db.commit()
        finally:
            db.close()
        return cls(path, owner, view)

    def __init__(self, path, owner, view_sha256):
        require(type(owner) is SharedRiskOwner, "SHARED_RISK_OWNER_REQUIRED")
        view = pin(view_sha256)
        self.db = sqlite3.connect(Path(path).resolve(strict=True), isolation_level=None, timeout=10)
        try:
            row = self.db.execute("SELECT schema,owner,view FROM binding").fetchone()
            require(row is not None and tuple(row) == (CACHE_SCHEMA, owner.identity, view),
                    "SHARED_RISK_CACHE_BINDING")
            owner.bind_view(view)
            self.owner, self.identity = owner, view
        except BaseException:
            self.db.close()
            raise

    def close(self):
        self.db.close()

    def _refresh(self, observation):
        trial = observation["trial_sha256"]
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.db.execute("INSERT INTO observations VALUES(?,?) "
                            "ON CONFLICT(trial) DO UPDATE SET payload=excluded.payload",
                            (trial, canonical(observation)))
            self.db.execute("DELETE FROM observations WHERE rowid NOT IN "
                            "(SELECT rowid FROM observations ORDER BY rowid DESC LIMIT ?)",
                            (MAX_CACHED_TRIALS,))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return observation

    def _after_commit(self, trial_id, observation=None):
        try:
            return self._refresh(self.owner.observation(trial_id)
                                 if observation is None else observation)
        except Exception as error:
            raise CacheRefreshError(trial_id) from error

    def reserve(self, terms):
        trial = self.owner.reserve(terms)
        self._after_commit(trial)
        return trial

    def commit_cluster(self, trial_id, cluster_id, members):
        ordinal = self.owner.commit_cluster(trial_id, cluster_id, members)
        self._after_commit(trial_id)
        return ordinal

    def complete_cluster(self, trial_id, cluster_id, measurements):
        result = self.owner.complete_cluster(trial_id, cluster_id, measurements)
        return self._after_commit(trial_id, result)

    def observation(self, trial_id):
        return self._refresh(self.owner.observation(trial_id))

    def pending_cluster(self, trial_id):
        return self.owner.pending_cluster(trial_id)

    def cached_observation(self, trial_id):
        row = self.db.execute("SELECT payload FROM observations WHERE trial=?",
                              (pin(trial_id),)).fetchone()
        require(row is not None, "SHARED_RISK_CACHE_MISS")
        return dict(authoritative=False, currentness_verified=False,
                    historical_observation=json.loads(row[0]))
