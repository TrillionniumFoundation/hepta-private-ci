"""A pre-score cap on squared-error exposure under unknown integer targets."""
import numpy as np

from tick_math import check, settlement

Q = 1 << 24


def bound(x, d, lo, hi):
    distance = np.where(d > 0, x-lo, hi-x)
    return int(np.sum(d*d + 2*np.abs(d)*distance, dtype=np.int64))


def order(x, endpoint, lo, hi, credit, units=Q):
    """Inputs include the model code, requested endpoint and visible surplus only."""
    check(type(credit) is int and 0 <= credit and type(units) is int and 1 <= units <= Q, "budget")
    check(x.dtype == endpoint.dtype == np.int64 and x.ndim == 1 and x.shape == endpoint.shape
          and len(x) <= 16000 and -32768 <= lo < hi <= 32767 and
          (x >= lo).all() and (x <= hi).all() and (endpoint >= lo).all() and (endpoint <= hi).all(),
          "box")
    delta = endpoint-x
    direction = np.where(delta > 0, x-lo, hi-x)
    def cost(d):
        u = np.abs(d)
        return int(u @ (u+2*direction))
    def move(k):
        return settlement(x, endpoint, 0, k, units)-x
    full = cost(delta)
    if full <= credit:
        return units, full, delta
    left, right = 0, units
    while right-left > 1:
        k = (left+right)//2
        if cost(move(k)) <= credit:
            left = k
        else:
            right = k
    d = move(left)
    used = cost(d)
    check(used == bound(x, d, lo, hi) and used <= credit < bound(x, move(right), lo, hi), "maximal share")
    return left, used, d


def layout():
    image = np.zeros((32,32,3), bool)
    image[8:24,8:24] = True
    sound = np.zeros(16000, bool)
    sound[4000:12000] = True
    video = np.zeros((4,32,32,3), bool)
    video[1:3] = True
    return image.ravel(), sound, video.ravel()


def decide(code, visible, mask, endpoints, lo, hi):
    """One row of the ledger. No target or participant address."""
    check(visible.dtype == np.int64 and visible.shape == code[~mask].shape and
          np.all((visible >= lo) & (visible <= hi)), "visible")
    surplus = visible-code[~mask]
    credit = int(surplus @ surplus)
    current = code[mask]
    return credit, {k:order(current, b, lo, hi, credit) for k,b in endpoints.items()}
