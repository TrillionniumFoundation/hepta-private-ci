"""Only the opted-in two-tool, one-input, cue-free synthetic SHADOW profile."""
from contextlib import contextmanager
from copy import deepcopy

import numpy as np

from host import SHADOW, Suggestion
from host.controller import _copy_event, _time
from host.adapter.live import VisibleRun
from host.adapter.receiver import Channel
from prefix import ACTIONS, Prefix
from stream_owner import heads, opaque, require
from ..observer import Batch, Projection30


def predict(domain, support, weights, features):
    if not support:
        return None
    scores = weights @ np.asarray((*features, 1), dtype=np.int64)
    winners = np.flatnonzero(scores == scores.max())
    return ACTIONS[domain][int(winners[0])] if winners.size == 1 else None


def reachable(indices):
    """All nonterminal tool boundaries, exact closure once all turn flags saturate."""
    first = Prefix()
    first.observe_user("")
    yield first.before("user")
    frontier = {first.before("user"): first}
    for turn in range(1, 14):
        after = {}
        for history in frontier.values():
            for i in sorted(indices):
                for parallel in (False, True):
                    updated = deepcopy(history)
                    updated.observe_action(i, parallel)
                    after[updated.before("tool")] = updated
        if turn == 13:
            require(after.keys() == frontier.keys(), "saturated state set changed")
        else:
            yield from after
        frontier = after


def check_profile(endpoint):
    require(not endpoint.cues and len(endpoint.allowed) == 2 and
            len(endpoint.names) == 2 and 0 not in endpoint.allowed, "unsupported vocabulary")


def authorized(endpoint, source_id, grant_id, expected):
    """Called only inside an existing Controller._transaction with the write lock."""
    store = endpoint.host._store
    row = store.db.execute("""
        SELECT a.until FROM adapter_consent a JOIN leases l
        ON a.id=l.id AND a.source=l.source AND a.purpose=l.purpose AND a.until=l.until
        WHERE l.source=? AND l.id=? AND l.purpose=? AND a.policy=?
        """, (source_id, grant_id, SHADOW, endpoint.policy)).fetchone()
    if not row:
        raise PermissionError("inactive shadow")
    _, _, total, version = store._read()
    require(expected is None or version == expected, "outdated snapshot")
    return (source_id, grant_id, endpoint.policy, version), total, row[0]


class Book:
    def __init__(self):
        self.clear()

    def clear(self):
        self.key = None
        self.labels = {}

    def build(self, endpoint, source, shadow):
        check_profile(endpoint)
        self.clear()
        with endpoint.host._transaction():
            key, stats, _ = authorized(endpoint, opaque(source), opaque(shadow), None)
            model = heads(stats)
            labels = {}
            for x in reachable(endpoint.allowed):
                role = "after_tool" if x[0] else "after_user"
                weights = np.asarray(model[role], dtype=np.int64)
                labels[bytes(x)] = predict(endpoint.domain, stats[x[0], 64, 64], weights, x)
        self.key, self.labels = key, labels
        return len(labels)


class View:
    """Private proxy over one existing shadow session. Only push uses the packet snapshot."""
    def __init__(self, original, book):
        self.session, self.book = original, book
        self._version = original._version
        self.total = None
        require(original._learn is None and original._shadow is not None and not original._replay,
                "shadow only")

    def cancel(self):
        self.session.cancel()

    def finish(self, *, success):
        require(self.total is None, "terminal outside packet only")
        return self.session.finish(success=success)

    def push(self, event):
        s = self.session
        require(s._events is not None and self.total is not None, "closed shadow")
        item = _copy_event(event, s._domain)
        if s._events and item == s._events[-1]:
            return s._last
        require(item["seq"] == len(s._events), "sequence")
        old = s._events[-1]["kind"] if s._events else None
        kind = item["kind"]
        if kind == "user":
            require(old is None and not item["cues"], "single input")
            s._prefix.observe_user("")
        elif kind == "assistant":
            require(old in ("user", "tool"), "turn order")
            s._prefix.observe_action(ACTIONS[s._domain].index(item["action"]), item["parallel"])
        else:
            require(old in ("assistant", "tool") and s._prefix.last != 0, "tool order")
        s._events.append(item)
        s._last = None
        if kind != "assistant":
            x = s._prefix.before(kind)
            if self.book is not None:
                label = self.book.labels[bytes(x)]
            elif self.total[x[0], 64, 64]:
                matrix = np.asarray(heads(self.total)["after_"+kind], dtype=np.int64)
                label = predict(s._domain, True, matrix, x)
            else:
                label = None
            if label is not None:
                s._last = Suggestion(label, item["seq"], s._version)
        return s._last


class Once(Channel):
    """One packet, one snapshot. Neither a transferable grant nor a permit for the next packet."""
    def __init__(self, initial, book):
        check_profile(initial.endpoint)
        super().__init__(initial.endpoint, View(initial._session, book),
                         initial._source, initial._grants)
        self.book = book
        self.start = self.deadline = None

    def discard(self):
        self.abort()
        if self.book is not None:
            self.book.clear()

    def check(self):
        if self.start is None:
            try:
                return super().check()
            except BaseException:
                self.discard()
                raise
        require(self.phase != "closed", "closed packet")
        tick = _time(self.endpoint.host._clock())
        require(tick >= self.start, "clock reversed")
        if tick >= self.deadline:
            raise PermissionError("expired during packet")

    @contextmanager
    def snapshot(self):
        require(self.start is None and self.phase != "closed", "invalid packet")
        try:
            with self.endpoint.host._transaction() as tick:
                key, total, until = authorized(self.endpoint, self._source, self._session.session._shadow,
                                               self._session._version)
                if self.book is not None:
                    require(key == self.book.key, "different compiled source or version")
                self._session.total, self.start, self.deadline = total, tick, until
                self.check()
                yield
                self.check()
        except BaseException:
            self.discard()
            raise
        finally:
            self.start = self.deadline = self._session.total = None


def begin(endpoint, agent, source, group, grant, book, *, input_approved=False):
    require(input_approved is True, "explicit input")
    try:
        lane = Once(endpoint.start(source, group, 0, shadow=grant), book)
        with lane.snapshot():
            observer = Batch(VisibleRun(Projection30.for_sdk(lane, agent)))
            initial = observer.live.begin(accepted=True)
        return observer, initial
    except BaseException:
        if book is not None:
            book.clear()
        raise


def packet(observer, identity, offset, events, *, approved=False):
    """Local immutable-by-contract SDK fixture objects only. No externally supplied callbacks."""
    lane = observer.channel
    try:
        require(type(events) is tuple and 0 < len(events) <= 16 and approved is True, "unapproved packet")
        with lane.snapshot():
            result = observer.deliver(identity, offset, tuple((True, lambda e=e: e) for e in events))
        return result
    except BaseException:
        observer.stop()
        if lane.book is not None:
            lane.book.clear()
        raise
