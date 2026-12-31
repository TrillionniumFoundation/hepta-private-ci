"""One-class acoustic veto. Only unlabelled mono 8 kHz s16le bytes enter here."""
import numpy as np
from human_digit import _features, _dtw

SCALES = (.94, 1., 1.06)
HEADS = ("main", "absolute", "order", "static")
T, BAD = 20, (1 << 32)-1
PENALTY = .12*np.abs(np.log(SCALES))[:, None]


def descriptor(pcm):
    if type(pcm) is not bytes or not 480 <= len(pcm) <= 128000 or len(pcm) % 2:
        return None
    f = _features(pcm, SCALES)
    if f is None or not np.isfinite(f).all() or f.shape[1] < 2:
        return None
    t = np.linspace(0, f.shape[1]-1, T)
    i = t.astype(int)
    w = (t-i)[None, :, None]
    return f[:, i]*(1-w) + f[:, np.minimum(i+1, f.shape[1]-1)]*w


def ranks(cal):
    if (len(cal) != 120 or any(len(row) != len(HEADS) or
            any(type(t) is not int or not 0 <= t < BAD for t in row) for row in cal)):
        raise ValueError("calibration")
    # 1-based ceil(.8 * 121), lower is more typical. Ties admitted.
    return tuple(sorted(x)[96] for x in zip(*cal, strict=True))


def combine(d, rev, static):
    ratio = (d+.04)/(rev+.04)
    row = tuple(round(float(z)*(1 << 20)) for z in (d*ratio, d, ratio, static))
    if min(row) < 0 or max(row) >= BAD:
        raise ArithmeticError("Q20")
    return row


def score(f, bank):
    if f is None:
        return (BAD,)*len(HEADS)

    def pool(mat):
        d = np.min(mat + PENALTY, axis=0)
        return float(np.mean(np.partition(d, 2)[:3]))

    # Warp only the query. Both directions use the same local costs.
    b = len(bank)
    dot = f.reshape(3*T, -1) @ bank.reshape(b*T, -1).T
    sq = ((f*f).sum(-1)[:, None, :, None] + (bank*bank).sum(-1)[None, :, None, :]
          - 2*dot.reshape(3, T, b, T).transpose(0, 2, 1, 3))
    np.maximum(sq, 0, out=sq)
    local = sq / (1+.45*sq)
    d, rev = (pool(_dtw(z.reshape(-1, T, T)).reshape(3, b))
              for z in (local, local[..., ::-1]))
    delta = f.mean(1)[:, None, :] - bank.mean(1)[None, :, :]
    static = pool((delta*delta).sum(-1))
    return combine(d, rev, static)


class Gate:
    def __init__(self, support, calibration):
        if (len(support) != 360 or len(calibration) != 120 or
                len(set(support).union(calibration)) != 480):
            raise ValueError("disjoint enrollment")
        feats = [descriptor(pcm) for pcm in support]
        if any(f is None for f in feats):
            raise ValueError("invalid support")
        self.bank = np.stack([f[1] for f in feats])
        self.bank.setflags(write=False)
        self.cut = ranks([self.scores(pcm) for pcm in calibration])

    def scores(self, pcm):
        return score(descriptor(pcm), self.bank)

    def vote(self, pcm):
        # Only the primary comparison runs on V9. All descriptor arithmetic is CPU.
        from hia_action import choose_receipt
        row = self.scores(pcm)
        a, b = row[0], self.cut[0]+1
        limbs = [list(divmod(t, 65536)) for t in (a, b)]
        r = choose_receipt(limbs, [-65536, -1], -(1 << 32), 1)
        winner = 0 if a < b else 1 if a > b else -1
        if (r["status"] != "returned" or r["word_bits"] != 64 or
                r["values"] != [winner, -a, -b]):
            raise ArithmeticError("VM veto")
        return row, (r["values"][0] == 0,) + tuple(
            x <= y for x, y in zip(row[1:], self.cut[1:], strict=True)), r
