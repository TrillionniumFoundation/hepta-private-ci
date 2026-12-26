"""Independent finite reference; no import of the producer or its helpers."""
from fractions import Fraction as Q
import struct

S = 1 << 20
GRID = 256
E = 1 << 128

def decoded_reference(word):
    raw = bytes.fromhex(word)
    value = struct.unpack(">d", raw)[0]
    # Qualification uses only the twelve fixed finite nonnegative valid words.
    n, d = value.as_integer_ratio()
    return Q(n, d)

def grid_reference(p, q0, q1, *, check, retain):
    """Enumerate every grid point, retaining partial/completed reference in finally."""
    actual = (1-p)*Q(q0,S) + p*Q(q1,S)
    rows = []
    answer = None
    error = None
    try:
        for n in range(257):
            check()
            mixture = Q((256-n)*q0+n*q1,256*S)
            rows.append({"n": n, "mixture": mixture, "is_upper": mixture >= actual})
        candidates = [row for row in rows if row["is_upper"]]
        best = min(row["mixture"] for row in candidates)
        minimizers = tuple(row["n"] for row in candidates if row["mixture"] == best)
        answer = {"actual_quantized_mixture": actual, "best_upper_mixture": best,
                  "minimizers": minimizers, "grid_points": tuple(rows)}
        return answer
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        retain({"stage": "reference_grid_final", "p": p, "q0": q0, "q1": q1,
                "rows": tuple(rows), "answer": answer, "error": error})

def _ceil_q(q, scale):
    integer, remainder = divmod(q.numerator*scale, q.denominator)
    return integer + int(remainder != 0)

def reference_request(request, *, check, retain):
    p = decoded_reference(request["p_word"])
    q0 = _ceil_q(request["child0"],S)
    q1 = _ceil_q(request["child1"],S)
    qp = (request["parent"].numerator*S)//request["parent"].denominator
    upper = Q(request["exp_evidence"]["upper_numerator"], E)
    lower = Q(request["exp_evidence"]["lower_numerator"], E)
    fn = _ceil_q(upper, 1024)
    grid = grid_reference(p,q0,q1,check=check,retain=retain)
    if q0 == q1:
        n = next(k for k in range(257) if Q(k,256) >= p)
    else:
        if len(grid["minimizers"]) != 1:
            raise ArithmeticError("Independent affine grid should have one minimum")
        n = grid["minimizers"][0]
    a = (1-p)*request["child0"]+p*request["child1"]
    safe = grid["best_upper_mixture"]
    original_margin_at_lower = request["parent"]-lower*a
    original_margin_at_upper = request["parent"]-upper*a
    gate_margin = Q(qp,S)-Q(fn,1024)*safe
    return {"p": p, "q0":q0, "q1":q1, "qp":qp, "fn":fn, "n":n,
            "arguments":(n+512*256,fn+65536*1024,q0,q1,qp),
            "gate_word":int(gate_margin>=0), "grid":grid,
            "gate_margin":gate_margin,
            "loss_at_lower":original_margin_at_lower-gate_margin,
            "loss_at_upper":original_margin_at_upper-gate_margin}
