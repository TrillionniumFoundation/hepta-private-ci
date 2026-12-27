"""The six synthetic entry calls and six methods map to opaque internal action slots."""
from secrets import token_hex
import numpy as np

from host import Controller, SHADOW, LEARN
from host.adapter.receiver import Endpoint
from prefix import ACTIONS, Prefix
from stream_owner import heads, opaque, require
from ..dispatch.compact import authorized
from .local import Key, SIZE, Local

DOMAIN = "airline"
LABELS = ACTIONS[DOMAIN]
ENTRIES = {f"channel_{i}": LABELS[1+i] for i in range(SIZE)}
METHOD_LABELS = LABELS[1+SIZE:1+2*SIZE]
ALIASES = {**ENTRIES, **{Key(j, 1, i).name: label for i, label in enumerate(METHOD_LABELS)
                         for j in range(SIZE)}}


def translate(label):
    return METHOD_LABELS.index(label) if label in METHOD_LABELS else None


def read_table(total):
    if not total[1, 64, 64]:
        return (None,)*SIZE
    matrix = np.asarray(heads(total)["after_tool"], dtype=np.int64)
    table = []
    for i in range(SIZE):
        p = Prefix()
        p.observe_user("")
        p.observe_action(1+i, False)
        scores = matrix @ np.asarray((*p.before("tool"), 1), dtype=np.int64)
        top = np.flatnonzero(scores == scores.max())
        table.append(translate(LABELS[int(top[0])]) if len(top) == 1 else None)
    return tuple(table)


class Author:
    """Holds only fixture-specific approval handles. All raw items stay with the volunteer."""
    def __init__(self, host):
        self.endpoint = Endpoint(host, ALIASES)
        self.source = token_hex(32)
        self.view = self.endpoint.grant(self.source, SHADOW, until=80, approved=True)
        self.sources, self.grants = [], []

    def allow_teacher(self):
        unit = token_hex(32)
        grant = self.endpoint.grant(unit, LEARN, until=80, approved=True)
        self.sources.append(unit)
        self.grants.append(grant)
        return unit, grant

    def parts(self):
        store = self.endpoint.host._store
        with self.endpoint.host._transaction():
            total = store._read()[2]
            pieces = []
            for grant in self.grants:
                fragment, = store.db.execute("SELECT contribution FROM grants WHERE id=?",
                                             (opaque(grant),)).fetchone()
                pieces.append(np.frombuffer(fragment, dtype="<u2").reshape(store.shape).astype(np.int64))
            require(np.array_equal(sum(pieces), total), "source attribution")
        return total, pieces


class Reader:
    """Only in the local service thread. Bind every forecast to the same live reference."""
    def __init__(self, path, owner, mode):
        self.host = Controller(path, DOMAIN, clock=lambda: 10)
        self.endpoint = Endpoint(self.host, ALIASES)
        self.source, self.view = opaque(owner.source), opaque(owner.view)
        self.revision = None
        self.table = ()
        try:
            with self.host._transaction():
                key, total, _ = authorized(self.endpoint, self.source, self.view, None)
                self.revision = key[-1]
                if mode == "B":
                    # Use only the first three approved contributions in the readout.
                    part = np.zeros_like(total)
                    for handle in owner.grants[:3]:
                        buf, = self.host._store.db.execute("SELECT contribution FROM grants WHERE id=?",
                                                           (opaque(handle),)).fetchone()
                        part += np.frombuffer(buf, dtype="<u2").reshape(total.shape)
                    total = part
                if mode != "S":
                    self.table = read_table(total)
        except BaseException:
            self.host.close()
            raise

    def valid(self):
        if self.revision is None:
            return False
        try:
            with self.host._transaction():
                authorized(self.endpoint, self.source, self.view, self.revision)
        except (ValueError, PermissionError):
            self.table = ()
            self.revision = None
            return False
        return True

    def read(self, context, mode):
        return self.table[(context+int(mode == "X")) % SIZE]

    def close(self):
        self.table = ()
        self.host.close()


def create(path, owner, mode, sites):
    from .local import TRAINED
    reader = Reader(path, owner, mode) if mode in TRAINED else None
    return Local(mode, sites, reader)


def stop(site):
    site.revoke()
    if site.policy is not None:
        site.policy.close()
    return site.meter
