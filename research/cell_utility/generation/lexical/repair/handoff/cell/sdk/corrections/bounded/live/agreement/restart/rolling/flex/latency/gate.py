"""A byte comparison can replace reconstruction only after a full validated read."""
from collections import Counter
from contextlib import ExitStack
from time import perf_counter_ns as wall, process_time_ns as cpu

from host import SHADOW
from stream_owner import require, opaque
from ..policy import Advisor, PARTS
from ..cross import PURPOSE


def image(owner):
    # Include contributor identities and full blobs. Never compare only revision numbers.
    return (tuple(owner.db.execute("SELECT * FROM state")),
            tuple(owner.db.execute("SELECT id,purpose,contribution FROM grants ORDER BY id")))


def image_size(saved):
    # Value payload of the state and grants, not Python heap use or database pages.
    return sum(len(x) if isinstance(x,bytes) else len(str(x).encode())
               for table in saved for row in table for x in row)


class Gate:
    def __init__(self,config,stack,*,compact):
        t,c = wall(),cpu()
        self.reader = Advisor(config,stack)
        self.compact = compact
        self.cache, self.usage = {}, Counter()
        self.validate()
        self.start = dict(ns=wall()-t,cpu_ns=cpu()-c,
                          saved=sum(image_size(x) for x in self.cache.values()),
                          work={k:m.work for k,(m,_,_) in self.reader.snapshot.items()})

    def validate(self):
        with ExitStack() as transaction:
            for part in PARTS:
                owner,grant,expected = self.reader.snapshot[part]
                transaction.enter_context(owner.host._transaction())
                owner._authorize(grant,SHADOW)
                row = owner.db.execute("SELECT purpose FROM priority_scope WHERE reader=?",
                                       (opaque(grant[2]),)).fetchone()
                require(row == (PURPOSE,),"priority consent")
                epoch = owner._epoch()
                require(expected[:2] == (owner.policy,epoch),"stale table")
                saved = image(owner) if self.compact else None
                if self.compact and saved == self.cache.get(part):
                    self.usage.update(equal=1)
                else:
                    ident,version,_,digest = owner.host._store._read()
                    require((ident,version,digest)==expected[2:], "changed inventory")
                    self.usage.update(full=1)
                    if self.compact:
                        self.cache[part] = saved

    def choose(self,feedback,hand):
        try:
            self.validate()
        except (PermissionError,ValueError):
            self.cache.clear()
            self.usage.update(fallback=1)
            return "S"
        self.usage.update(selected=1)
        return ("DS" if hand else self.reader.choice)["EP".index(feedback)]
