"""Typed program source and input facts; no inference is implemented here."""

from dataclasses import asdict, dataclass
import hashlib
import json
from itertools import product


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class Relation:
    name: str
    types: tuple
    source: str = "derived"


@dataclass(frozen=True)
class Literal:
    relation: str
    terms: tuple
    negative: bool = False


@dataclass(frozen=True)
class Rule:
    name: str
    head: Literal
    body: tuple


@dataclass(frozen=True)
class Program:
    relations: tuple
    rules: tuple

    def data(self):
        return asdict(self)

    def validate(self, domains):
        if not domains or any(not v or len(v) != len(set(v)) for v in domains.values()):
            raise ValueError("nonempty, duplicate-free typed domains required")
        if any(not isinstance(e, str) or not e or e.startswith("?")
               for values in domains.values() for e in values):
            raise ValueError("entity identifiers must be nonempty nonvariable strings")
        relations = {r.name: r for r in self.relations}
        if len(relations) != len(self.relations) or len({r.name for r in self.rules}) != len(self.rules):
            raise ValueError("unique relation and rule names required")
        for rel in self.relations:
            if rel.source not in ("input", "temporal", "derived") or any(t not in domains for t in rel.types):
                raise ValueError("invalid relation source or type")
        for rule in self.rules:
            if not 1 <= len(rule.body) <= 8 or rule.head.negative:
                raise ValueError("rule must have one positive head and 1..8 premises")
            if rule.head.relation not in relations or relations[rule.head.relation].source != "derived":
                raise ValueError("only derived predicates may be written by rules")
            types, positive_variables = {}, set()
            for literal in (*rule.body, rule.head):
                rel = relations.get(literal.relation)
                if rel is None or len(literal.terms) != len(rel.types):
                    raise ValueError("unknown predicate or arity")
                if literal.negative and rel.source == "derived":
                    raise ValueError("negation is restricted to immutable input/temporal predicates")
                for term, kind in zip(literal.terms, rel.types):
                    if not isinstance(term, str):
                        raise ValueError("terms must be strings")
                    if term.startswith("?"):
                        if term in types and types[term] != kind:
                            raise ValueError("inconsistent variable types")
                        types[term] = kind
                        if literal in rule.body and not literal.negative:
                            positive_variables.add(term)
                    elif term not in domains[kind]:
                        raise ValueError("constant outside its declared type")
            if set(types) - positive_variables:
                raise ValueError("all variables require a positive premise binding")
        return relations


def atoms_for(program, domains):
    return tuple((rel.name, *values) for rel in program.relations
                 for values in product(*(domains[t] for t in rel.types)))


def lit(name, *terms, negative=False):
    return Literal(name, terms, negative)


def task_program():
    declarations = {
        "input": {
            "road": ("Node", "Node"), "bridge": ("Node", "Node"),
            "available": ("Node",), "blocked": ("Node",),
            "at": ("User", "Node"), "grant": ("User", "Node"),
            "delegates": ("User", "User"), "risk_seed": ("Node",),
            "isolated": ("Node",), "completed": ("Task",),
            "execution_ack": ("User", "Task"), "root_task": ("Task",),
            "prerequisite": ("Task", "Task", "Task"),
            "assigned": ("User", "Task"), "location": ("Task", "Node"),
            "request": ("User", "Task"),
        },
        "temporal": {"history_safe": (), "evidence_held": (), "ready_window": ()},
        "derived": {
            "edge": ("Node", "Node"), "route": ("Node", "Node"),
            "permit": ("User", "Node"), "affected": ("Node",),
            "done": ("Task",), "eligible": ("Task",),
            "authorized_reach": ("User", "Node"), "task_enabled": ("User", "Task"),
            "action_proposal": ("User", "Task"), "predicted_done": ("Task",),
            "predicted_at": ("User", "Node"), "review": ("User", "Task"),
            "stop": ("User", "Task"), "observe": ("User", "Task"),
            "wait": ("User", "Task"),
        },
    }
    relations = tuple(Relation(name, types, source) for source, group in declarations.items()
                      for name, types in group.items())
    x, y, z, u, v, t, p, q = ("?" + s for s in ("x", "y", "z", "u", "v", "t", "p", "q"))
    specs = [
        ("road_edge", lit("edge", x, y), (lit("road", x, y),)),
        ("bridge_edge", lit("edge", x, y), (lit("bridge", x, y),)),
        ("route_identity", lit("route", x, x), (lit("available", x),)),
        ("route_base", lit("route", x, y), (lit("edge", x, y), lit("blocked", y, negative=True))),
        ("route_transitive", lit("route", x, z), (lit("route", x, y), lit("edge", y, z), lit("blocked", z, negative=True))),
        ("permit_direct", lit("permit", u, x), (lit("grant", u, x),)),
        ("permit_delegate", lit("permit", u, x), (lit("delegates", u, v), lit("permit", v, x))),
        ("risk_direct", lit("affected", x), (lit("risk_seed", x),)),
        ("risk_flow", lit("affected", y), (lit("affected", x), lit("edge", x, y), lit("isolated", y, negative=True))),
        ("done_input", lit("done", t), (lit("completed", t),)),
        ("done_ack", lit("done", t), (lit("execution_ack", u, t),)),
        ("eligible_root", lit("eligible", t), (lit("root_task", t),)),
        ("eligible_pair", lit("eligible", t), (lit("prerequisite", t, p, q), lit("done", p), lit("done", q))),
        ("authorized_reach", lit("authorized_reach", u, y), (lit("at", u, x), lit("route", x, y), lit("permit", u, y), lit("blocked", y, negative=True))),
        ("task_enabled", lit("task_enabled", u, t), (lit("assigned", u, t), lit("location", t, x), lit("authorized_reach", u, x), lit("eligible", t))),
        ("action_proposal", lit("action_proposal", u, t), (lit("request", u, t), lit("task_enabled", u, t), lit("history_safe"), lit("evidence_held"), lit("ready_window"))),
        ("predicted_done", lit("predicted_done", t), (lit("action_proposal", u, t),)),
        ("predicted_at", lit("predicted_at", u, x), (lit("action_proposal", u, t), lit("location", t, x))),
        ("review_risk", lit("review", u, t), (lit("request", u, t), lit("location", t, x), lit("affected", x))),
        ("stop_blocked", lit("stop", u, t), (lit("request", u, t), lit("location", t, x), lit("blocked", x))),
        ("observe_evidence", lit("observe", u, t), (lit("request", u, t), lit("evidence_held", negative=True))),
        ("wait_history", lit("wait", u, t), (lit("request", u, t), lit("history_safe", negative=True))),
        ("wait_recovery", lit("wait", u, t), (lit("request", u, t), lit("ready_window", negative=True))),
    ]
    return Program(relations, tuple(Rule(*s) for s in specs))


class ScopedFacts:
    """Revocable assertions with independent scope/revision and duplicate support."""

    def __init__(self, program, domains):
        self.relations = program.validate(domains)
        self.domains = domains
        self.records, self.revisions = {}, {}

    def update(self, scope, revision, *, add=(), retract=()):
        if not isinstance(scope, str) or not scope or revision != self.revisions.get(scope, 0):
            raise ValueError("invalid scope or stale revision")
        records = dict(self.records.get(scope, {}))
        for assertion_id in retract:
            if assertion_id not in records:
                raise ValueError("unknown assertion in this scope")
            del records[assertion_id]
        for assertion_id, fact in add:
            fact = tuple(fact)
            rel = self.relations.get(fact[0]) if fact else None
            if not isinstance(assertion_id, str) or not assertion_id or assertion_id in records:
                raise ValueError("unique nonempty assertion id required")
            if rel is None or rel.source != "input" or len(fact) - 1 != len(rel.types):
                raise ValueError("only typed external input facts can be asserted")
            if any(value not in self.domains[kind] for value, kind in zip(fact[1:], rel.types)):
                raise ValueError("fact arguments violate declared entity types")
            records[assertion_id] = fact
        self.records[scope] = records
        self.revisions[scope] = revision + 1
        return revision + 1

    def facts(self, scope):
        return frozenset(self.records.get(scope, {}).values())
