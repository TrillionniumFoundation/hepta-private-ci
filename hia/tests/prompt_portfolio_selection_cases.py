"""Deterministic typed cases for the exact original Rust selection oracle.

No expected sorting, candidate error, graph decision, or numeric result is
computed here. References come only from the frozen original Rust function.
"""
from dataclasses import dataclass, field, replace
from itertools import islice, combinations_with_replacement
import struct

I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
U64_MAX = (1 << 64) - 1
REGISTRY = bytes([0x31]) * 32
SUPPORT = bytes([0x73]) * 32
OBJECTIVE = bytes([0x4F]) * 32

@dataclass(frozen=True)
class Candidate:
    candidate_id: str
    factor_id: str
    realization_id: str = "realization"
    admitted: bool = True
    legal: bool = True
    gain: int = 1
    cost: int = 1
    registry: bytes = REGISTRY
    support: bytes = SUPPORT

@dataclass(frozen=True)
class Case:
    label: str
    candidates: tuple = ()
    conflicts: tuple = ()
    substitutes: tuple = ()
    decision_id: str = "decision"
    objective: bytes = OBJECTIVE
    registry: bytes = REGISTRY
    budget: int = 1_000_000
    maximum_selected: int = 128
    selection_domain: bool = True

def candidate(index, **changes):
    return replace(Candidate(f"candidate:{index:05}", f"factor:{index:05}"), **changes)

def long_id(prefix, index):
    text = prefix + "x" * (128 - len(prefix) - 8) + f"{index:08}"
    assert len(text.encode("ascii")) == 128
    return text

def cases():
    yield Case("empty")
    yield Case("single", (candidate(0),))
    yield Case("gain-cost-id-sort", (
        candidate(4, gain=2, cost=3), candidate(3, gain=3, cost=4),
        candidate(2, gain=2, cost=2), candidate(1, gain=2, cost=2),
        candidate(0, gain=-1, cost=1)))
    yield Case("signed-extremes", tuple(candidate(i, gain=g, cost=U64_MAX)
        for i, g in enumerate((I64_MIN, -1, 0, 1, I64_MAX))))
    yield Case("full-128-byte-ids", tuple(
        candidate(i, candidate_id=long_id("c", 5-i), factor_id=long_id("f", i),
                  realization_id=long_id("r", i), gain=1, cost=1)
        for i in range(6)))
    yield Case("same-prefix-final-byte", (
        candidate(1, candidate_id="x"*127+"b", factor_id="f"*127+"b"),
        candidate(0, candidate_id="x"*127+"a", factor_id="f"*127+"a")))
    # Exercise byte ordering on both sides of every word and tail boundary.
    # Expected complete receipts still come from the unchanged original Rust.
    for length in (1, 7, 8, 9, 15, 16, 17, 31, 32, 33, 63, 64, 65, 127, 128):
        for position in sorted({0, min(7, length - 1), min(8, length - 1), length - 1}):
            left = "x" * position + "a" + "x" * (length - position - 1)
            right = "x" * position + "z" + "x" * (length - position - 1)
            yield Case(f"word-byte-order-{length}-{position}", (
                candidate(1, candidate_id=right, factor_id=right),
                candidate(0, candidate_id=left, factor_id=left)),
                conflicts=((left, right),))
        if length > 1:
            short, long = "x" * (length - 1), "x" * length
            yield Case(f"word-prefix-length-{length}", (
                candidate(1, candidate_id=long, factor_id=long),
                candidate(0, candidate_id=short, factor_id=short)),
                substitutes=((short, long),))
    for first_bad in (False, True):
        first = candidate(0, candidate_id="duplicate", gain=5,
                          registry=bytes(32) if first_bad else REGISTRY)
        second = candidate(1, candidate_id="duplicate", gain=5, registry=bytes(32))
        yield Case(f"stable-equal-key-first-bad-{int(first_bad)}", (first, second))
    yield Case("duplicate-nonadjacent-rank", (
        candidate(0, candidate_id="duplicate", gain=10),
        candidate(1, gain=5),
        candidate(2, candidate_id="duplicate", gain=1, registry=bytes(32), support=bytes(32), cost=0)))
    yield Case("registry-before-future-duplicate", (
        candidate(0, gain=10, registry=bytes(32)),
        candidate(1, candidate_id="dup"), candidate(2, candidate_id="dup")))
    for fault in ("registry", "support", "cost"):
        changes = {"registry": bytes(32), "support": bytes(32), "cost": 0}
        if fault == "support":
            del changes["registry"]
        if fault == "cost":
            del changes["registry"]; del changes["support"]
        yield Case("validation-priority-"+fault, (candidate(0, **changes),))
    for fault, changes in (("registry", {"registry": bytes(32)}),
                           ("support", {"support": bytes(32)}), ("cost", {"cost": 0})):
        yield Case("full-validation-before-sum-overflow-"+fault, (
            candidate(0, gain=I64_MAX), candidate(1, gain=I64_MAX),
            candidate(2, gain=1, **changes)))
    yield Case("gain-sum-exact-max", (candidate(0, gain=I64_MAX-1), candidate(1, gain=1)))
    yield Case("gain-sum-overflow", (candidate(0, gain=I64_MAX), candidate(1, gain=1)))
    # A second i64MAX must not be accumulated when its earlier disposition rejects it.
    for reason in ("not-admitted","illegal","conflict","substitute","limit","budget"):
        second = candidate(1, gain=I64_MAX,
                           admitted=reason!="not-admitted", legal=reason!="illegal",
                           cost=U64_MAX if reason=="budget" else 1)
        edge=(("factor:00000","factor:00001"),)
        yield Case("overflow-only-if-selected-"+reason, (candidate(0,gain=I64_MAX),second),
            conflicts=edge if reason=="conflict" else (),
            substitutes=edge if reason=="substitute" else (),
            maximum_selected=1 if reason=="limit" else 128,
            budget=1 if reason=="budget" else 2)
    yield Case("zero-budget", (candidate(0, gain=7), candidate(1, gain=3)), budget=0)
    yield Case("full-u64-cost", (candidate(0, cost=U64_MAX), candidate(1, cost=1)), budget=1)
    yield Case("selection-limit-before-over-budget", (
        candidate(0, gain=8), candidate(1, gain=4, cost=U64_MAX)), maximum_selected=1, budget=1)
    yield Case("excluded-marginal", (
        candidate(0, gain=90, admitted=False), candidate(1, gain=80, legal=False),
        candidate(2, gain=70, cost=1), candidate(3, gain=60, cost=U64_MAX),
        candidate(4, gain=-1)), maximum_selected=1, budget=1)
    yield Case("same-factor-many-selected", tuple(candidate(i, factor_id="same") for i in range(129)))
    for admitted, legal, gain in ((False,False,-1),(False,True,10),(True,False,-1),(True,True,0),(True,True,-1)):
        yield Case(f"early-disposition-{admitted}-{legal}-{gain}", (
            candidate(0, gain=100), candidate(1, admitted=admitted, legal=legal, gain=gain)),
            conflicts=(("factor:00000","factor:00001"),),
            substitutes=(("factor:00000","factor:00001"),), maximum_selected=1, budget=1)
    for relation in ("conflict","substitute","both"):
        edge=(("factor:00000","factor:00001"),)
        yield Case("graph-before-limit-budget-"+relation, (
            candidate(0, gain=100), candidate(1, gain=90, cost=U64_MAX)),
            conflicts=edge if relation in ("conflict","both") else (),
            substitutes=edge if relation in ("substitute","both") else (),
            maximum_selected=1, budget=1)
    yield Case("all-conflicts-before-any-substitute", (
        candidate(0, factor_id="a", gain=100),
        candidate(1, factor_id="z", gain=90),
        candidate(2, factor_id="m", gain=80)),
        conflicts=(("m","z"),), substitutes=(("a","m"),))
    yield Case("self-factor-conflict", (
        candidate(0, factor_id="same", gain=100), candidate(1, factor_id="same", gain=90)),
        conflicts=(("same","same"),))
    yield Case("same-factor-no-edge", (
        candidate(0, factor_id="same", gain=100), candidate(1, factor_id="same", gain=90)))
    # Additional bounded internal-set behavior probes; these are not a claim to
    # cover the arbitrary unbounded private mathematical domain.
    yield Case("bounded-irrelevant-edge", (candidate(0), candidate(1)),
        conflicts=(("absent","other"),))
    yield Case("bounded-reversed-pair-not-canonicalized", (candidate(0), candidate(1)),
        conflicts=(("factor:00001","factor:00000"),))
    yield Case("bounded-irrelevant-edges-between-relevant", (candidate(0),candidate(1)),
        conflicts=(("a","a"),("a","factor:00000"),
                   ("factor:00000","factor:00001"),("factor:00000","z"),("z","z")))
    for n in (127, 128, 129, 4096):
        yield Case(f"candidate-count-{n}", tuple(candidate(i, gain=(i % 17)-8, cost=(i % 5)+1)
            for i in range(n)), budget=97)
    for size in (3071,3072,3073):
        cs=tuple(candidate(i, factor_id=f"f:{i:04}", gain=500-i) for i in range(80))
        edges=tuple(islice(combinations_with_replacement((x.factor_id for x in cs),2),size))
        yield Case(f"edge-boundary-{size}",cs,conflicts=edges)
        # Single input page crosses the kind boundary after its first row.
        yield Case(f"edge-kind-crossing-{size}",cs,conflicts=edges[:1],substitutes=edges[1:])
    cs=tuple(candidate(i,factor_id=f"f:{i:04}",gain=500-i) for i in range(80))
    edges=tuple(islice(combinations_with_replacement((x.factor_id for x in cs),2),3073))
    for conflict_count in (3071,3072):
        yield Case(f"kind-switch-at-{conflict_count}",cs,
                   conflicts=edges[:conflict_count],substitutes=edges[conflict_count:])
    cs=tuple(candidate(i,candidate_id=long_id("c",4095-i),factor_id=long_id("f",i),
                       realization_id=long_id("r",i),gain=1,cost=1) for i in range(4096))
    edges=tuple(islice(combinations_with_replacement((x.factor_id for x in cs),2),262144))
    yield Case("full-public-domain-4096-262144-cross-kind",cs,
               conflicts=edges[:1],substitutes=edges[1:])
    # The already-existing validator remains before the selection kernel.
    yield Case("request-candidate-limit",tuple(candidate(i) for i in range(4097)),
               maximum_selected=0,budget=U64_MAX,objective=bytes(32),registry=bytes(32),selection_domain=False)
    yield Case("request-selection-zero",maximum_selected=0,budget=U64_MAX,
               objective=bytes(32),registry=bytes(32),selection_domain=False)
    yield Case("request-selection-129",maximum_selected=129,selection_domain=False)
    yield Case("request-budget-limit",budget=1_000_001,objective=bytes(32),registry=bytes(32),selection_domain=False)
    yield Case("request-objective-zero",objective=bytes(32),registry=bytes(32),selection_domain=False)
    yield Case("request-registry-zero",registry=bytes(32),selection_domain=False)

def pack_id(text):
    raw=text.encode("ascii")
    assert 1 <= len(raw) <= 128
    return struct.pack("<I",len(raw))+raw

def original_input(case):
    raw=bytearray(struct.pack("<Q",1))
    raw+=pack_id(case.decision_id)+case.objective+case.registry
    raw+=struct.pack("<QQI",case.budget,case.maximum_selected,len(case.candidates))
    for c in case.candidates:
        raw+=pack_id(c.candidate_id)+pack_id(c.factor_id)+pack_id(c.realization_id)
        raw+=struct.pack("<BBqQ",c.admitted,c.legal,c.gain,c.cost)+c.registry+c.support
    for pairs in (case.conflicts,case.substitutes):
        assert tuple(sorted(set(pairs)))==pairs
        raw+=struct.pack("<I",len(pairs))
        for left,right in pairs: raw+=pack_id(left)+pack_id(right)
    assert len(raw)<=80*1024*1024
    return bytes(raw)
