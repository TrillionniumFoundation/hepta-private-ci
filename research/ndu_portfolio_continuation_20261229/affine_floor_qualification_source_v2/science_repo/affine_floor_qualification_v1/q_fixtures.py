"""Predeclared fixtures; this module never invokes a scientific entry."""
from dataclasses import dataclass, replace
from hashlib import sha256

from affine_observation_floor_v1.contract import CountEndpoint, FloorBinding, FloorRequest
from dyadic_endpoint_v1.contract import WireIdentity
from .q_contract import (ADAPTER_ERRORS, ADAPTER_POSITIVE, ADAPTER_REJECT,
                         DIRECT_ERRORS, DIRECT_POSITIVE, DIRECT_REJECT,
                         POSITIVE_WORK, SYNTHETIC_EVIDENCE, SYNTHETIC_SOURCE)

@dataclass(frozen=True, slots=True)
class Case:
    case_id: str
    entry: str
    value: object
    limit: int = 8192
    deadline_mode: str = "normal"
    expected_type: str | None = None
    expected_code: str | None = None
    attempts: int | None = None
    completed: int | None = None
    synthetic_bridge: bool = False

def binding(upstream=False):
    digests = tuple(bytes((i,)) * 32 for i in range(1, 10))
    source = WireIdentity(len(SYNTHETIC_SOURCE), sha256(SYNTHETIC_SOURCE).hexdigest())
    evidence = WireIdentity(len(SYNTHETIC_EVIDENCE), sha256(SYNTHETIC_EVIDENCE).hexdigest())
    return FloorBinding("floor35-synthetic", digests[0], digests[1:3],
                        digests[3:5], digests[5:7], digests[7:9],
                        source if upstream else None, evidence if upstream else None)

def kernel_at_zero(rows):
    n, y = len(rows), len(rows[0])
    return tuple((tuple(row),) + tuple((0,) * y for _ in range(n - 1)) for row in rows)

def request(b0, k0, b1, k1, q, r=0, upstream=False):
    y = len(k0[0][0])
    return FloorRequest(tuple("o%d" % i for i in range(y)),
                        CountEndpoint(tuple(b0), k0), CountEndpoint(tuple(b1), k1),
                        q, r, binding(upstream))

def positives():
    one = kernel_at_zero(((2,),))
    constant = kernel_at_zero(((1, 3),))
    dip0 = kernel_at_zero(((2, 0), (0, 2)))
    dip1 = kernel_at_zero(((0, 2), (2, 0)))
    interior0 = kernel_at_zero(((0, 4), (1, 3)))
    interior1 = kernel_at_zero(((3, 1), (0, 4)))
    zero = kernel_at_zero(((1, 3, 0), (1, 3, 0)))
    wide_q = 1 << 61
    wide = kernel_at_zero(((wide_q,),))
    rare = kernel_at_zero(((1, 7), (0, 8)))
    full0 = tuple(tuple((1, 1, 1, 1) for _ in range(4)) for _ in range(4))
    full1 = tuple(tuple(tuple(4 if y == (i + j) % 4 else 0 for y in range(4))
                       for j in range(4)) for i in range(4))
    return (
        request((2,), one, (2,), one, 1),
        request((4,), constant, (4,), constant, 2, 2),
        request((2, 0), dip0, (0, 2), dip1, 1),
        request((4, 0), interior0, (0, 4), interior1, 2),
        request((4,), kernel_at_zero(((0, 4),)), (4,), kernel_at_zero(((4, 0),)), 2, 1),
        request((1, 3), zero, (1, 3), zero, 2),
        request((wide_q,), wide, (wide_q,), wide, 61),
        request((1, 7), rare, (1, 7), rare, 3, 1),
        request((1, 3, 5, 7), full0, (7, 5, 3, 1), full1, 4, 3, True),
        request((8,), kernel_at_zero(((2, 6),)), (8,), kernel_at_zero(((6, 2),)), 3),
    )

def build_cases():
    from .q_bridge_fixture import bridges
    p = positives()
    one, two, dip = p[0], p[1], p[2]
    bad = (
        None, replace(one, q=True), replace(one, q=61, r=1),
        replace(one, base=replace(one.base, belief=())),
        replace(one, outcome_ids=["o0"]),
        replace(two, outcome_ids=("o0", "o0")),
        replace(one, end=None),
        replace(one, base=replace(one.base, kernel=(((2,), (0,)),))),
        replace(one, base=replace(one.base, belief=(True,))),
        replace(one, base=replace(one.base, belief=(-1,))),
        replace(one, base=replace(one.base, belief=(1 << 128,))),
        replace(dip, base=replace(dip.base, belief=(2, 1))),
        replace(one, base=replace(one.base, belief=(1,))),
        replace(one, binding=replace(one.binding, output_semantics_digest=bytes(32))),
        one, one, one, one,
    )
    out = [Case(cid, "floor", value, attempts=work, completed=work)
           for cid, value, work in zip(DIRECT_POSITIVE, p, POSITIVE_WORK[:10])]
    for index, (cid, value, expected) in enumerate(zip(DIRECT_REJECT, bad, DIRECT_ERRORS), 1):
        code, attempts, completed = expected
        kind = "dyadic_endpoint_v1.bounded.BridgeError"
        if index == 16:
            kind = "dyadic_endpoint_v1.bounded.BridgeDeadline"
        elif index == 17:
            kind = "builtins.ValueError"
        elif index == 18:
            kind = "builtins.TypeError"
        out.append(Case(cid, "floor", value, 1 if index == 15 else 0 if index == 17 else 8192,
                        "expired" if index == 16 else "invalid" if index == 18 else "normal",
                        kind, code, attempts, completed))
    good, rejected = bridges(p[1], p[8])
    out.extend(Case(cid, "adapter", value, attempts=work, completed=work, synthetic_bridge=True)
               for cid, value, work in zip(ADAPTER_POSITIVE, good, POSITIVE_WORK[10:]))
    out.extend(Case(cid, "adapter", value,
                    expected_type="dyadic_endpoint_v1.bounded.BridgeError",
                    expected_code=expected[0], attempts=expected[1], completed=expected[2],
                    synthetic_bridge=True)
               for cid, value, expected in zip(ADAPTER_REJECT, rejected, ADAPTER_ERRORS))
    return tuple(out)
