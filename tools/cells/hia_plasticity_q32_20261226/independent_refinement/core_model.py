"""Bit-vector semantics of the reviewed, pinned Q32 Core; no emitter imports."""


def q32_mul(z, a, b):
    width = 64
    value = lambda n: z.BitVecVal(n, width, ctx=a.ctx)
    traps = []

    def checked_add(left, right):
        result = left + right
        traps.append(z.ULT(result, left))
        return z.simplify(result)

    def checked_mul(left, right):
        full = z.ZeroExt(width, left) * z.ZeroExt(width, right)
        traps.append(z.Extract(127, 64, full) != 0)
        return z.simplify(z.Extract(63, 0, full))

    negative = z.Xor(a < 0, b < 0)
    am, bm = z.If(a < 0, -a, a), z.If(b < 0, -b, b)
    al, bl = am & value((1 << 32) - 1), bm & value((1 << 32) - 1)
    ah, bh = z.LShR(am, 32), z.LShR(bm, 32)
    p00, p01 = checked_mul(al, bl), checked_mul(al, bh)
    p10, p11 = checked_mul(ah, bl), checked_mul(ah, bh)
    low_pair = checked_add(p01 & value((1 << 32) - 1), p10 & value((1 << 32) - 1))
    low_sum = checked_add(low_pair, z.LShR(p00, 32))
    low = low_sum & value((1 << 32) - 1)
    high = checked_add(checked_add(checked_add(p11, z.LShR(p01, 32)),
                                   z.LShR(p10, 32)), z.LShR(low_sum, 32))
    cap = z.If(negative, value(1 << 63), value((1 << 63) - 1))
    traps.append(z.UGT(high, z.LShR(cap, 32)))
    magnitude = checked_add(high << 32, low)
    traps.append(z.UGT(magnitude, cap))
    return z.simplify(z.Or(*traps)), z.simplify(z.If(negative, -magnitude, magnitude))


def reference(z, name, words):
    if name == "q32_mul":
        return q32_mul(z, *words)
    e, m, eta, scale, lo, hi = words
    first_trap, em = q32_mul(z, e, m)
    second_trap, em_eta = q32_mul(z, em, eta)
    third_trap, delta = q32_mul(z, em_eta, scale)
    # Native ABI observes return versus abort, not individual HIA trap codes.
    # Intermediate expressions have no caller-visible memory effects.
    trap = z.Or(first_trap, second_trap, third_trap, lo > hi)
    result = z.If(delta < lo, lo, z.If(delta > hi, hi, delta))
    return z.simplify(trap), z.simplify(result)
