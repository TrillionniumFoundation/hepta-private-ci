"""Copy-on-write task updates with evidence bound to one immutable parent.

The registry is local and in-memory. Persist its serial counter and state changes
atomically before using it as a shared production authority.
"""
from copy import deepcopy
from fractions import Fraction as F

from protocol import Book, Manifest, digest
from retention import preserve


class Lineage:
    def __init__(self, root, protected, total_alpha=F(1, 20)):
        self.anchor = deepcopy(root)
        self.current = deepcopy(root)
        self.protected = tuple(protected)
        self.total_alpha = total_alpha
        self.serial = 0
        self.attempts = {}

    def propose(self, child, task, costs, strata=1, margin=F(0),
                reward_prediction=F(1, 2), gain_prediction=F(0)):
        held = deepcopy(child)
        checks = preserve(self.anchor, held, self.protected)
        if not all(row["equal"] for row in checks.values()):
            raise ValueError("protected task execution changed")
        if task not in held["tasks"] or task not in self.current["tasks"]:
            raise ValueError("undeclared task")
        self.serial += 1
        manifest = Manifest(parent=digest(self.current), child=digest(held),
                            parent_state=digest(self.current["tasks"][task]),
                            child_state=digest(held["tasks"][task]),
                            engine=digest(held["engine"]), environment=digest(held["environment"]),
                            costs=costs, task=task, generation=self.serial, strata=strata,
                            total_alpha=self.total_alpha, margin=margin,
                            reward_prediction=reward_prediction, gain_prediction=gain_prediction)
        book = Book(manifest)
        self.attempts[manifest.sha] = (book, held, False)
        return book

    def apply(self, book):
        key = book.manifest.sha
        if key not in self.attempts or self.attempts[key][0] is not book:
            raise ValueError("evidence was not issued by this lineage")
        _, child, used = self.attempts[key]
        if used:
            raise ValueError("evidence has already been applied")
        if book.manifest.parent != digest(self.current):
            raise ValueError("parent changed while this candidate was being assessed")
        if not book.report()["mean_lower"] > book.manifest.margin:
            raise ValueError("the declared improvement margin is not established")
        # No new evaluation observations may be attached to a new program version.
        book.close()
        self.current = deepcopy(child)
        self.attempts[key] = (book, child, True)
        return digest(self.current)
