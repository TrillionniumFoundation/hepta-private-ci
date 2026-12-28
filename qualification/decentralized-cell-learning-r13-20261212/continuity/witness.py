"""A replicated append log for a crash-stop / durable-restart research model.

Local SQLite files represent independent witnesses. Processes have no shared
lock, sequencer, cached accepted history, or authority to rewrite a witness.
A caller is trusted to execute the protocol and provide immutable messages.
"""

from contextlib import closing
from pathlib import Path
import sqlite3

MEMBERS = tuple(range(5))
QUORUM = 3
SCOPE = "hepta.development.adoption.window1.v1"


class NoQuorum(Exception):
    """Offline or contended, without a definitive negative decision."""


class LostReply(Exception):
    """The operation must be resolved using its original identity."""


def path(base, i):
    return Path(base) / f"witness-{i}.sqlite3"


def bootstrap(base):
    """Only for the first initialization of a fresh, authorized test window."""
    Path(base).mkdir(exist_ok=False)
    for i in MEMBERS:
        with closing(sqlite3.connect(path(base, i))) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE identity(window TEXT, member INTEGER)")
            db.execute("INSERT INTO identity VALUES (?,?)", (SCOPE, i))
            db.execute(
                "CREATE TABLE votes(height INTEGER PRIMARY KEY, promise INTEGER,"
                " accepted INTEGER, value BLOB)"
            )


class Log:
    """Read and write a prefix of immutable commands with Paxos per index.

    An integer ballot is minted by obtaining a strict majority of *fresh*
    promises. A stale process may try the same number but cannot obtain another
    such majority. A failed prepare is never reused for a different command.
    """

    def __init__(self, base, reachable=MEMBERS):
        ids = sorted(set(reachable))
        if not set(ids) <= set(MEMBERS):
            raise ValueError("Unregistered witness")
        self.peers = {}
        for i in ids:
            name = path(base, i)
            if not name.is_file():
                continue
            db = sqlite3.connect(name.resolve().as_uri()+"?mode=rw", uri=True, timeout=20)
            db.execute("PRAGMA synchronous=FULL")
            if db.execute("SELECT * FROM identity").fetchall() != [(SCOPE, i)]:
                db.close()
                self.close()
                raise ValueError("Incompatible window")
            self.peers[i] = db

    def close(self):
        for db in self.peers.values():
            db.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    @staticmethod
    def _read(db, index):
        row = db.execute(
            "SELECT promise,accepted,value FROM votes WHERE height=?", (index,)
        ).fetchone()
        return row or (0, 0, None)

    def prepare(self, member, index, ballot):
        db = self.peers[member]
        with db:
            db.execute("BEGIN IMMEDIATE")
            promised, accepted, old = self._read(db, index)
            if promised >= ballot:
                return None
            db.execute(
                "INSERT INTO votes VALUES(?,?,0,NULL) ON CONFLICT(height)"
                " DO UPDATE SET promise=excluded.promise", (index, ballot)
            )
            return accepted, old

    def accept(self, member, index, ballot, value):
        db = self.peers[member]
        with db:
            db.execute("BEGIN IMMEDIATE")
            promised, accepted, old = self._read(db, index)
            if promised > ballot or (accepted == ballot and old != value):
                return False
            db.execute(
                "INSERT OR REPLACE INTO votes VALUES(?,?,?,?)",
                (index, ballot, ballot, value),
            )
            return True

    def prefix(self):
        """Only identical index/ballot/value triples attest an entry.

        Separate reads are sufficient as each observed vote is historical.
        An obscured decision is recovered by preparing at the first gap.
        """
        if len(self.peers) < QUORUM:
            raise NoQuorum
        observed = {}
        high = {}
        for db in self.peers.values():
            for i, p, a, value in db.execute("SELECT * FROM votes"):
                high[i] = max(high.get(i, 0), p)
                if a:
                    bucket = observed.setdefault(i, {})
                    bucket[a, value] = bucket.get((a, value), 0) + 1
        proven = []
        while len(proven) in observed:
            matches = {v for (_, v), n in observed[len(proven)].items() if n >= QUORUM}
            if not matches:
                break
            if len(matches) != 1:
                raise RuntimeError("Conflicting prefix")
            proven.append(matches.pop())
        return proven, high.get(len(proven), 0)

    def append(self, proposal, *, cut=None, limit=300):
        """Append even repeats. The application de-duplicates by identity.

        'cut' injects a lost response after a given number of durable votes on
        the first unresolved slot. 'NoQuorum' is always an unknown outcome.
        """
        if type(proposal) is not bytes:
            raise TypeError("Immutable bytes required")
        for _ in range(limit):
            history, highest = self.prefix()
            i = len(history)
            ballot = highest + 1
            promises = []
            for member in self.peers:
                response = self.prepare(member, i, ballot)
                if response is not None:
                    promises.append(response)
                if len(promises) == QUORUM:
                    break
            if len(promises) != QUORUM:
                continue
            chosen, previous = max(promises, key=lambda row: row[0])
            value = previous if chosen else proposal
            if cut == 0:
                raise LostReply
            count = 0
            for member in self.peers:
                if self.accept(member, i, ballot, value):
                    count += 1
                    if count == cut:
                        raise LostReply
            if count >= QUORUM and not chosen:
                return history + [value]
        raise NoQuorum
