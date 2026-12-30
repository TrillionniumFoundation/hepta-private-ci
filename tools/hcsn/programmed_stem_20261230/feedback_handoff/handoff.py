"""Offline, bounded-session fork/recovery for delayed V5. No production sink."""
from dataclasses import dataclass
from hashlib import sha256
import json

from delayed_native.iterator import Delayed, LocalHIA


class Rejected(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Rejected(reason)


def encode(data):
    return json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def digest(data):
    return sha256(data).digest()


@dataclass(frozen=True, slots=True)
class Packet:
    clock: int
    observation: tuple | None
    feedback: tuple | None

    def bytes(self):
        return encode((self.clock, self.observation, self.feedback))


@dataclass(frozen=True, slots=True)
class Delivery:
    channel: object
    branch: int
    generation: int
    packet: Packet


@dataclass(frozen=True, slots=True)
class Snapshot:
    channel: object
    frame: bytes


@dataclass(frozen=True, slots=True)
class Entry:
    packet: Packet
    before: bytes
    after: bytes
    prediction: bytes


@dataclass(frozen=True, slots=True)
class State:
    generation: int
    frame: bytes

    @property
    def cursor(self):
        return self.frame[0]


def output_hash(row):
    return digest(encode(None if row is None else (
        row.index,row.experts,row.ticks,row.scores,row.decisions)))


class Ledger:
    """One trusted local writer, in-order replay. No IPC, device, or authorization API."""
    __slots__ = ('_kernel','_source','_channel','_records','_branches','_marks')

    def __init__(self, scope='offline', authorized=False):
        if scope != 'offline' or authorized is not False:
            raise PermissionError('offline observations only')
        self._kernel = LocalHIA()
        self._source = Delayed(self._kernel)
        self._channel = object()
        self._records = []
        self._branches = {}
        self._marks = []

    @property
    def frontier(self):
        return len(self._records)

    @property
    def authority(self):
        return False

    def execute(self, *_):
        raise PermissionError('no action or promotion capability')

    def source_frame(self):
        return self._source.frame()

    def commit(self, packet):
        """Trusted replay feeder only. No future packets are available to children."""
        require(type(packet) is Packet and type(packet.clock) is int, 'source packet')
        require(packet.clock == self.frontier < 255, 'source order')
        old = self.source_frame()
        candidate = Delayed.restore(old, self._kernel)
        row = candidate.step(packet.observation, packet.feedback)
        after = candidate.frame()
        entry = Entry(packet, digest(old), digest(after), output_hash(row))
        self._records.append(entry)
        self._source = candidate
        return entry.prediction

    def mark(self):
        snap = Snapshot(self._channel, self.source_frame())
        self._marks.append(snap)
        return snap

    def _valid_mark(self, snap):
        require(type(snap) is Snapshot and snap.channel is self._channel and
                any(m is snap for m in self._marks), 'foreign or modified checkpoint')
        self._validate(snap.frame)

    def _validate(self, frame):
        require(type(frame) is bytes and len(frame) == 931 and frame[0] <= self.frontier, 'frame')
        c = frame[0]
        want = (self._records[c-1].after if c else
                (self._records[0].before if self._records else digest(self.source_frame())))
        require(digest(frame) == want, 'damaged state')

    def fork(self, snap):
        self._valid_mark(snap)
        handle = len(self._branches)
        self._branches[handle] = State(0, snap.frame)
        return handle

    def split(self, branch):
        """Create a descendant at a verified child boundary, including its pending packets."""
        previous = self.state(branch)
        self._validate(previous.frame)
        handle = len(self._branches)
        self._branches[handle] = State(0, previous.frame)
        return handle

    def state(self, branch):
        require(type(branch) is int and branch in self._branches, 'branch')
        return self._branches[branch]

    def delivery(self, branch, index):
        st = self.state(branch)
        require(type(index) is int and 0 <= index < self.frontier, 'event not released')
        return Delivery(self._channel, branch, st.generation, self._records[index].packet)

    def _replay(self, branch, st, packets):
        self._validate(st.frame)
        candidate = Delayed.restore(st.frame, self._kernel)
        for item in packets:
            require(type(item) is Delivery and item.channel is self._channel, 'foreign session')
            require(type(item.branch) is int and item.branch == branch, 'sibling delivery')
            require(type(item.generation) is int and item.generation == st.generation, 'revoked generation')
            p = item.packet
            t = candidate.cursor
            require(type(p) is Packet and type(p.clock) is int and
                    p.clock == t and t < self.frontier, 'duplicate or out of order')
            ref = self._records[t]
            require(p.bytes() == ref.packet.bytes(), 'changed observation or feedback')
            require(digest(candidate.frame()) == ref.before, 'wrong prefix')
            row = candidate.step(p.observation, p.feedback)
            require(output_hash(row) == ref.prediction, 'prediction mismatch')
            require(digest(candidate.frame()) == ref.after, 'state mismatch')
        return State(st.generation, candidate.frame())

    def deliver(self, branch, batch):
        """Publish only a completely validated batch to this local branch."""
        require(type(batch) is tuple and 0 < len(batch) <= 255, 'batch')
        st = self.state(branch)
        staged = self._replay(branch, st, batch)
        self._branches[branch] = staged

    def rollback(self, branch, snap):
        """A trusted earlier boundary revokes all outstanding deliveries to this child."""
        st = self.state(branch)
        self._valid_mark(snap)
        require(snap.frame[0] <= st.cursor, 'rollback cannot fast-forward')
        self._branches[branch] = State(st.generation+1, snap.frame)

    def catch_up(self, branch, through):
        st = self.state(branch)
        require(type(through) is int and st.cursor <= through <= self.frontier, 'catch-up target')
        batch = tuple(self.delivery(branch,i) for i in range(st.cursor,through))
        self._branches[branch] = self._replay(branch,st,batch)

    def repair(self, branch, snap, through):
        """Recover without trusting the current frame, retaining no stale generation."""
        old = self.state(branch)
        self._valid_mark(snap)
        require(type(through) is int and snap.frame[0] <= through <= self.frontier, 'repair target')
        start = State(old.generation+1,snap.frame)
        batch = tuple(Delivery(self._channel,branch,start.generation,self._records[t].packet)
                      for t in range(start.cursor, through))
        self._branches[branch] = self._replay(branch,start,batch)
