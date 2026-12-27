"""One local consumer. No prompts, parameters, business callbacks or SDK action requests."""
from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
from time import perf_counter_ns as now, process_time_ns as cpu
from typing import Literal

from pydantic import ConfigDict, create_model
from prefix import ACTIONS
from stream_owner import require
from ..trial import NAMES
from ..dispatch.benchmark import Site
from ..dispatch.compact import authorized


LABELS = frozenset(("reply", *NAMES.values()))


def role(label):
    require(label in LABELS, "unknown label")
    return "terminal" if label == "reply" else "method"


@dataclass
class Card:
    kind: str
    cls: type
    schema: dict
    elapsed: int
    cost: int
    used: bool = False

    def verify(self, label):
        item = {"label": label, "role": role(label)}
        require(self.cls.model_validate(item).model_dump() == item, "wrong type")
        require(all(self.schema["properties"][k]["const"] == v for k, v in item.items()),
                "wrong shape")


def make(label, kind):
    start, used = now(), cpu()
    cls = create_model("LocalShadow", label=(Literal[label], ...), role=(Literal[role(label)], ...),
                       __config__=ConfigDict(extra="forbid", strict=True))
    schema = cls.model_json_schema()
    return Card(kind, cls, schema, now()-start, cpu()-used)


def accounting(created):
    report = Counter()
    for card in created:
        report.update(builds=1, work=card.elapsed, work_cpu=card.cost)
        report[card.kind] += 1
        report[card.kind+"_work"] += card.elapsed
        if not card.used:
            report.update(unused=1, waste=card.elapsed, waste_cpu=card.cost)
            report[card.kind+"_unused"] += 1
    return report


class Desk(Site):
    """The single ordered thread has exclusive access to this object."""
    def __init__(self, *args):
        super().__init__(*args)
        self.bank = {}
        self.reset()

    def reset(self):
        self.created = []
        self.reserved = {}
        self.preview = {}
        self.claimed = {}
        self.samples = {}
        self.card_done = {}
        self.used_forecasts = 0
        self.fallback = 0
        self.watched = None

    def discard(self):
        self.stop()
        self.reset()
        self.bank.clear()
        self.book.clear()

    @contextmanager
    def guarded(self):
        try:
            yield
        except BaseException:
            self.discard()
            raise

    def live(self):
        with self.endpoint.host._transaction():
            key, _, _ = authorized(self.endpoint, self.source_id(), self.grants()[0][0], None)
            require(self.book.key == key, "changed snapshot")

    def build_all(self):
        with self.guarded():
            self.live()
            bank = {name: make(name, "bank") for name in sorted(LABELS)}
            self.live()
            self.bank = bank

    def register(self, mode, agent, group):
        with self.guarded():
            require(mode in ("D", "P", "J", "U") and not self.created, "card mode")
            self.strategy = mode
            super().opened("M", agent, group, self)

    def outputs(self, offset, batch):
        with self.guarded():
            super().push(offset, batch)

    def construct(self, name, kind):
        result = make(name, kind)
        self.created.append(result)
        return result

    def record(self, index, hint):
        if hint is None or self.strategy == "D":
            return
        require(index not in self.samples, "duplicate offer")
        lane = self.client.channel
        with lane.snapshot():
            prefix = deepcopy(lane._session.session._prefix)
            require(hint.version == lane._session._version and hint.label in LABELS, "foreign label")
            branch = (prefix.last, prefix.parallel)
            saved = self.reserved.get(branch)
        self.reserved.clear()
        if self.strategy == "U":
            card = self.bank[hint.label]
        elif saved is not None:
            expected, card = saved
            require(expected == hint.label, "forecast differs from same observed branch")
            self.used_forecasts += 1
        else:
            card = self.construct(hint.label, "current")
        with lane.snapshot():
            card.verify(hint.label)
        self.samples[index] = now(), hint.label
        self.preview[index] = card
        if self.strategy != "P" or hint.label == "reply":
            return
        # Only the prior approved prefix and its prediction are available here. Hold the
        # distinct candidates privately. Reuse requires an actual matching action and parallel bit.
        i = ACTIONS[self.endpoint.domain].index(hint.label)
        guesses = {}
        with lane.snapshot():
            require(i in self.endpoint.allowed, "unregistered prediction")
            for parallel in (False, True):
                after = deepcopy(prefix)
                after.observe_action(i, parallel)
                name = self.book.labels[bytes(after.before("tool"))]
                if name in LABELS:
                    guesses[(i, parallel)] = name
        cards = {name: self.construct(name, "future") for name in sorted(set(guesses.values()))}
        with lane.snapshot():
            self.reserved = {b: (name, cards[name]) for b, name in guesses.items()}

    def demand(self, index, label, *, approved=False):
        """The host reveals only the first approved alias or terminal role of this new turn."""
        with self.guarded():
            require(approved is True, "unapproved demand")
            lane = self.client.channel
            with lane.snapshot():
                require(label in LABELS, "unsupported")
                if index in self.claimed:
                    require(self.claimed[index] == label, "changed demand")
                    return
                require(index == self.client.count, "future demand")
                chosen = self.samples.get(index, (None, None))[1]
                card = self.preview.get(index) if chosen == label else None
            if card is None:
                if self.strategy == "U":
                    card = self.bank[label]
                else:
                    card = self.construct(label, "demand")
                self.fallback += int(self.strategy != "D")
            with lane.snapshot():
                card.verify(label)
            card.used = True
            self.claimed[index] = label
            self.card_done[index] = now()

    def completed(self, run):
        with self.guarded():
            require(len(self.claimed) == 3, "incomplete local work")
            self.finish(run)
            report = accounting(self.created)
            report.update(reused=self.used_forecasts, fallback=self.fallback, verified=len(self.claimed))
            marks = self.samples, self.card_done, report
            self.reset()
            return marks

    def revoke(self):
        self.withdraw()
        self.discard()
        require(not self.bank and not self.reserved and not self.preview and not self.book.labels,
                "stale local artifacts")
