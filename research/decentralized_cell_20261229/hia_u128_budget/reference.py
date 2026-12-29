"""Exact oracle and u64-limb model for checked u128 budget subtraction.

Research verification only: this file does not invoke HIA or integrate Rust.
The independent oracle uses one Python integer square and subtraction.
"""
from dataclasses import dataclass

U64 = (1 << 64) - 1
U128 = (1 << 128) - 1
MASK32 = (1 << 32) - 1
MASK31 = (1 << 31) - 1
MAX_THI = (1 << 33) - 4
MAX_PHI_BASE = (1 << 64) - 3
MAX_PHI = (1 << 64) - 2


class BudgetAbort(ArithmeticError):
    """The exact squared charge exceeds the full original u128 budget."""


def u64(value, name="value"):
    if type(value) is not int or not 0 <= value <= U64:
        raise ValueError("ABI_U64_" + name)
    return value


def abi(hi, lo, delta, part):
    u64(hi, "hi")
    u64(lo, "lo")
    u64(delta, "delta")
    if type(part) is not bool:
        raise ValueError("ABI_BOOL_part")


def checked_add(a, b):
    value = a + b
    if not 0 <= value <= U64:
        raise BudgetAbort("u64 checked addition overflow")
    return value


def checked_sub(a, b):
    value = a - b
    if not 0 <= value <= U64:
        raise BudgetAbort("u64 checked subtraction underflow")
    return value


@dataclass(frozen=True)
class SquareLimbs:
    a: int
    b: int
    t: int
    aa: int
    bb: int
    tlo: int
    thi: int
    plo: int
    carry: int
    phi_base: int
    phi: int


def square_limbs(delta):
    """Model the HIA u64 operations; no direct delta*delta shortcut."""
    u64(delta, "delta")
    a = delta & MASK32
    b = delta >> 32
    t = (a * b) & U64
    aa = (a * a) & U64
    bb = (b * b) & U64
    tlo = (t & MASK31) << 33
    thi = t >> 31
    plo = (aa + tlo) & U64
    carry = 1 if plo < aa else 0
    phi_base = checked_add(bb, thi)
    phi = checked_add(phi_base, carry)
    return SquareLimbs(a, b, t, aa, bb, tlo, thi, plo, carry, phi_base, phi)


def candidate_limb(hi, lo, delta, part):
    """False returns low; True returns high. Both calls are read-only.

    Both checked high subtractions execute before part selection, so a request
    for the low limb also aborts on an insufficient original budget.
    """
    abi(hi, lo, delta, part)
    square = square_limbs(delta)
    newlo = (lo - square.plo) & U64
    borrow = 1 if lo < square.plo else 0
    hi_without_borrow = checked_sub(hi, square.phi)
    newhi = checked_sub(hi_without_borrow, borrow)
    return newhi if part else newlo


def bigint_reference(hi, lo, delta, part):
    """Independent arithmetic oracle, without splitting the product."""
    abi(hi, lo, delta, part)
    budget = (hi << 64) | lo
    charge = delta ** 2
    if charge > budget:
        raise BudgetAbort("insufficient exact u128 budget")
    remaining = budget - charge
    return remaining >> 64 if part else remaining & U64


def split_budget(value):
    if type(value) is not int or not 0 <= value <= U128:
        raise ValueError("U128_BUDGET")
    return value >> 64, value & U64


def check_case(hi, lo, delta):
    """Compare both ABI calls and emit an exact JSON-safe semantic vector."""
    square = square_limbs(delta)
    assert square.a * square.b == square.t <= MASK32 ** 2
    assert square.a ** 2 == square.aa <= MASK32 ** 2
    assert square.b ** 2 == square.bb <= MASK32 ** 2
    assert 0 <= square.tlo <= (MASK31 << 33)
    assert 0 <= square.thi <= MAX_THI
    assert 0 <= square.phi_base <= MAX_PHI_BASE
    assert 0 <= square.phi <= MAX_PHI
    assert ((square.phi << 64) | square.plo) == delta ** 2
    outputs = []
    for part in (False, True):
        try:
            expected = bigint_reference(hi, lo, delta, part)
        except BudgetAbort:
            expected = None
        try:
            actual = candidate_limb(hi, lo, delta, part)
        except BudgetAbort:
            actual = None
        assert actual == expected, (hi, lo, delta, part, expected, actual)
        outputs.append(actual)
    assert (outputs[0] is None) == (outputs[1] is None)
    if outputs[0] is not None:
        assert ((outputs[1] << 64) | outputs[0]) + delta ** 2 == (hi << 64) | lo
    return dict(hi=str(hi), lo=str(lo), delta=str(delta),
                abort=outputs[0] is None,
                newhi=None if outputs[1] is None else str(outputs[1]),
                newlo=None if outputs[0] is None else str(outputs[0]),
                square_high=str(square.phi), square_low=str(square.plo))
