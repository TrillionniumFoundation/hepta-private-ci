"""Column-mass transport corresponding to the pinned law_step."""
from dataclasses import dataclass
from fractions import Fraction
from common import D, L, dec, exact

@dataclass(frozen=True)
class Operator:
    J: int
    delta: Fraction
    h: Fraction
    nu: Fraction
    a_plus: Fraction
    a_minus: Fraction
    kill: Fraction
    stay: tuple
    right: Fraction
    left: Fraction
    loss: Fraction

def build_operator(J, h, nu):
    if isinstance(J, bool) or not isinstance(J, int) or J < 2:
        raise ValueError("J must be integer at least two")
    h, nu = exact(h), exact(nu)
    if h <= 0:
        raise ValueError("positive h required")
    delta = L / J
    ap = D / delta**2 + nu / (2 * delta)
    am = D / delta**2 - nu / (2 * delta)
    kill = 2 * D / delta**2
    stay = tuple(1 - h * ((ap if j < J-1 else kill)
                        + (am if j > 0 else kill)) for j in range(J))
    if ap <= 0 or am <= 0 or min(stay) < 0:
        raise ValueError("strict rates and nonnegative stay required")
    return Operator(J, delta, h, nu, ap, am, kill, stay, h*ap, h*am, h*kill)

def make_operator(r, nu):
    if isinstance(r, bool) or not isinstance(r, int) or r <= 0:
        raise ValueError("positive integer refinement required")
    return build_operator(40*r, Fraction(1, 80*r*r), nu)

def exact_column_sums(op):
    return tuple(op.stay[j] + (op.right if j < op.J-1 else op.loss)
                 + (op.left if j > 0 else op.loss) for j in range(op.J))

def backward_system(op, q):
    q = dec(q)
    if not 0 < q < 1:
        raise ValueError("q in (0,1) required")
    lower = [0] + [-q*dec(op.left) for _ in range(op.J-1)]
    upper = [-q*dec(op.right) for _ in range(op.J-1)] + [0]
    diagonal = [1-q*dec(v) for v in op.stay]
    left_rhs, right_rhs = [dec(0)]*op.J, [dec(0)]*op.J
    left_rhs[0] = q*dec(op.loss)
    right_rhs[-1] = q*dec(op.loss)
    return list(map(dec, lower)), diagonal, list(map(dec, upper)), left_rhs, right_rhs

def full_transition(op, N, deposit):
    """Independent dense one-cell mass transition, including permanent escape."""
    if isinstance(N, bool) or not isinstance(N, int) or N <= 0:
        raise ValueError("positive integer age length")
    J, size = op.J, op.J+N+1
    T = [[Fraction(0) for _ in range(size)] for _ in range(size)]
    for j in range(J):
        T[j][j] = op.stay[j]
        T[j+1 if j < J-1 else J+N][j] += op.right if j < J-1 else op.loss
        T[j-1 if j > 0 else J+N-1][j] += op.left if j > 0 else op.loss
    for index, weight in zip(deposit["indices"], deposit["weights"], strict=True):
        T[index][J] += weight
    for k in range(1, N):
        T[J+k-1][J+k] = 1
    T[J+N][J+N] = 1
    for col in range(size):
        if sum(T[row][col] for row in range(size)) != 1:
            raise ValueError("full transition mass loss")
    initial = [Fraction(0)]*size
    for index, weight in zip(deposit["indices"], deposit["weights"], strict=True):
        initial[index] = weight
    return T, initial

def fifo_impulse(N, event_time=3):
    if type(N) is not int or N <= 0:
        raise ValueError("positive integer N")
    queue = [Fraction(0)]*N
    queue[-1] = 1
    rows = [{"time_index":event_time, "queue_index":N-1, "mass":Fraction(1),
             "released":Fraction(0)}]
    releases = []
    for step in range(1, N+2):
        released = queue[0]
        queue = queue[1:]+[Fraction(0)]
        occupied = [i for i, v in enumerate(queue) if v]
        t = event_time+step
        rows.append({"time_index":t, "queue_index":occupied[0] if occupied else None,
                     "mass":sum(queue), "released":released})
        if released:
            releases.append({"time_index":t, "mass":released})
    return rows, releases
