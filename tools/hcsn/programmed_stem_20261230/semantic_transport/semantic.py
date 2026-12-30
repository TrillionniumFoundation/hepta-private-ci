"""A role-addressed, recurrent object-action core. Public inputs are numeric only."""
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from semantic_transport.weights import load, VERSION, ROLES, ARMS, PAIRS

W = load()
from depth_transport import batch as dynamics
from bilingual.cell import choose, params
from bilingual.lex import LABELS
from intent_control.transformer import transformer
from intent_fast.fast import ExactStream, static_scores

_TENSOR = {name: np.array(W[name], dtype=float) for name in ("K", "P", "object", "action")}
for a in _TENSOR.values():
    a.setflags(write=False)


def _linear(x, w):
    return (x[:, None, :]*w[None, :, :]).sum(-1)


def matrices(arm="full"):
    if arm not in ARMS:
        raise ValueError("unknown semantic control")
    k, p = _TENSOR["K"].copy(), _TENSOR["P"].copy()
    if arm == "reset_pair":
        k.fill(0.)
    elif arm == "no_inhibition":
        k[k<0] = 0.
    elif arm == "no_self":
        np.fill_diagonal(k, 0.)
    elif arm == "equal_self":
        np.fill_diagonal(k, W["equal_self"])
    if arm == "mismatch":
        p = np.roll(p, 1, axis=1)
    elif arm == "read_off":
        p.fill(0.)
    return k,p


def _write(q, counts, arm):
    # At current role pulses the opposite role contributes its two-clock memory.
    sizes = [len(q)] if arm == "reset_source" else counts
    m = dynamics._flow(W["input"]*q, W["clock"], sizes).mean(2)
    g = 1/(1+np.exp(-W["slope"]*(q-W["threshold"])))-1/(1+np.exp(W["slope"]*W["threshold"]))
    obj, act = _TENSOR["object"], _TENSOR["action"]
    z = W["product_gain"]*(_linear(m, obj)*_linear(g, act)+_linear(m, act)*_linear(g, obj))
    if arm=="write_off":
        z.fill(0.)
    return z


def transition(previous, event, k, p):
    """One linear state transition with exogenous nonlinear input, in row-major batches."""
    state = _linear(previous, k)+event
    return state, _linear(state, p)


def _trajectory(q, counts, arm="full", inspect=False):
    k, p = matrices(arm)
    z = _write(q, counts, arm)
    hidden, projected = np.empty_like(z), np.empty_like(z)
    current = np.zeros((counts[0], 7))
    pos = 0
    for n in counts:
        current, projected[pos:pos+n] = transition(current[:n], z[pos:pos+n], k, p)
        hidden[pos:pos+n] = current
        pos += n
    u = W["input"]*q+W["return"]*projected
    if (np.max(abs(z))>4.00000001 or np.max(abs(hidden))>12.80000001 or
            np.max(abs(u))>32.00000001):
        raise ArithmeticError("semantic range")
    tokens = 4*dynamics._flow(u, W["clock"], counts).mean(2)
    return (tokens, z, hidden, projected, u) if inspect else tokens


def _plain(token, counts):
    peak = np.full((counts[0], 7), -np.inf)
    total = np.zeros_like(peak)
    at = 0
    for t, size in enumerate(counts):
        v = token[at:at+size]*(1+W["early"]*np.exp(-t/4))
        peak[:size] = np.maximum(peak[:size], v)
        total[:size] += v
        at += size
    return W["peak"]*peak+W["total"]*total


def _score(block, arm):
    if arm=="static":
        return np.vstack([static_scores(a) for a in block])
    if arm=="transformer":
        return np.vstack([transformer(a) for a in block])
    if arm=="clock":
        return np.vstack([ExactStream().feed_scores(a).scores() for a in block])
    q, counts, undo = dynamics._pack(block)
    token = _trajectory(q, counts, arm)
    out = (_plain if arm=="no_theta" else dynamics._pool)(token, counts)
    return out[undo]


def _run(rows, arm, classify):
    if arm not in ARMS:
        raise ValueError("unknown arm")
    if isinstance(rows, (str, bytes)):
        raise ValueError("expected a batch of role matrices")
    result = []
    for group in dynamics._groups(rows):
        scores = _score(group, arm)
        if scores.shape!=(len(group),7) or not np.isfinite(scores).all():
            raise ArithmeticError("invalid readout")
        if classify:
            result.append(np.array([choose(a,b,params()) for a,b in zip(group,scores)], dtype="i1"))
        else:
            result.append(scores)
    if not result:
        return np.empty(0, dtype="i1") if classify else np.empty((0,7))
    return np.concatenate(result)


def score_batch(rows, arm="full"):
    """Iterable of role evidence arrays with shape (1..512,7) in [0,16] -> unnormalized (B,7)."""
    return _run(rows, arm, False)


def predict_batch(rows, arm="full"):
    """The original protected role chooser, returning signed int8 in [-1,6]."""
    return _run(rows, arm, True)
