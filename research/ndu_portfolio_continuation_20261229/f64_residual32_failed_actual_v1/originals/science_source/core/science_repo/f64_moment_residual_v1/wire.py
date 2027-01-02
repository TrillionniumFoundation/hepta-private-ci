"""Canonical bounded binary evidence; no filesystem access."""
from .arithmetic import NORMAL_BITS
from .contract import MAX_WIRE_BYTES


def input_wire(problem, work):
    work.begin("wire_input")
    p = problem.profile
    words = (p.delta, p.rho, p.lam, p.beta, p.bound, p.reward_bound,
             problem.reward, problem.candidate)
    out = bytearray(b"MNI1")
    out.extend(bytes((1, len(problem.atoms))))
    for word in words:
        out.extend(word.to_bytes(8, "big"))
    for atom in problem.atoms:
        out.extend(atom.count.to_bytes(4, "big"))
        out.extend(atom.value.to_bytes(8, "big"))
    if len(out) != 70 + 12 * len(problem.atoms) or len(out) > 118:
        work.fail("INPUT_WIRE_SIZE")
    work.done()
    return bytes(out)


def output_wire(source, values, upper_word, a):
    w = a.work
    w.check(type(source) is bytes and len(source) <= 118, "SOURCE_WIRE")
    w.check(type(values) is tuple and len(values) == 20, "RESULT_COORDINATES")
    out = bytearray(b"MNE1")
    out.extend(len(source).to_bytes(2, "big"))
    out.extend(source)
    out.extend(bytes((20,)))
    for value in values:
        w.begin("wire_rational")
        if value is None:
            out.extend(b"\x00")
        else:
            a._q(value)
            numerator, denominator = value.numerator, value.denominator
            nb = (abs(numerator).bit_length() + 7) // 8
            db = (denominator.bit_length() + 7) // 8
            if max(nb, db) > (NORMAL_BITS + 7) // 8:
                w.fail("WIRE_INTEGER_BITS")
            if len(out) + 10 + nb + db + 8 > MAX_WIRE_BYTES:
                w.fail("WIRE_BYTES")
            out.extend(bytes((1, int(numerator < 0))))
            out.extend(nb.to_bytes(4, "big"))
            out.extend(abs(numerator).to_bytes(nb, "big"))
            out.extend(db.to_bytes(4, "big"))
            out.extend(denominator.to_bytes(db, "big"))
        w.done()
    w.begin("wire_finish")
    out.extend(upper_word.to_bytes(8, "big"))
    if len(out) > MAX_WIRE_BYTES:
        w.fail("WIRE_BYTES")
    raw = bytes(out)
    w.done()
    return raw
