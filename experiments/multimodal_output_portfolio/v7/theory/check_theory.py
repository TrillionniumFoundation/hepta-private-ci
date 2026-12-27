"""Standalone finite examples. Only Python standard library. Run without -O."""
from fractions import Fraction as F
from itertools import product
from math import exp, fsum, isclose, log, tanh


def frontier(rows):
    """Lower exposed vertices of (mean feature, transformed utility)."""
    hull = []
    for point in sorted(set(rows)):
        y, x = point
        if hull and (y == hull[-1][0] or x >= hull[-1][1]):
            continue
        while len(hull) >= 2:
            u, v = hull[-2]
            a, b = hull[-1]
            if (b - v) * (y - a) < (x - b) * (a - u):
                break
            hull.pop()
        hull.append(point)
    return hull


def pairs(left, right, prune):
    if not prune:
        yield from product(left, right)
        return
    # Expose both children at the same normal, a weighted Minkowski sum.
    i = j = 0
    while True:
        yield left[i], right[j]
        if i + 1 == len(left) and j + 1 == len(right):
            return
        if j + 1 == len(right):
            i += 1
        elif i + 1 == len(left):
            j += 1
        else:
            a, b = left[i]
            c, d = left[i + 1]
            e, f = right[j]
            g, k = right[j + 1]
            dl = (d - b) * (g - e)
            dr = (k - f) * (c - a)
            i += int(dl <= dr)
            j += int(dr <= dl)


def tree(profile, prune, depth=3, odds=F(1), accuracy=F(3, 4)):
    # True label is hidden. The two actions deliver text+image or text+audio.
    # Each optional public observation has sensitivity and specificity 3/4.
    p = odds / (1 + odds)
    good, bad = (F(1, 2), F(1)) if profile == "harmonic" else (exp(-2), exp(-1))
    rows = [(0, p * bad + (1 - p) * good), (1, p * good + (1 - p) * bad)]
    if depth:
        ratio = accuracy / (1 - accuracy)
        left = tree(profile, prune, depth - 1, odds / ratio, accuracy)
        right = tree(profile, prune, depth - 1, odds * ratio, accuracy)
        s = p * accuracy + (1 - p) * (1 - accuracy)
        for (y0, x0), (y1, x1) in pairs(left, right, prune):
            m = (1 - s) * x0 + s * x1
            if profile == "harmonic":
                x = m / (F(97, 100) + m / 64)
            else:
                x = exp(0.01) * m**0.97
            rows.append(((1 - s) * y0 + s * y1, x))
    return frontier(rows) if prune else rows


def constrained(profile):
    # Indicator-kernel MMD^2 = 2*(y-1/4)^2 <= 2*(1/32)^2.
    full = tree(profile, False)
    hull = tree(profile, True)
    assert len(full) == 1446
    assert hull[-1][0] == F(1, 2)
    target = F(9, 32)
    (u, v), (y, x) = next((a, b) for a, b in zip(hull, hull[1:])
                           if a[0] <= target < b[0])
    w = (target - u) / (y - u)
    slope = (v - x) / (y - u)
    assert 0 <= w <= 1 and slope >= 0 and (1 - w) * u + w * y == target
    upper = (1 - w) * v + w * x
    # Every column, including all omitted histories, must respect the bound.
    lower = min(l + slope * (a - target) for a, l in full)
    if profile == "harmonic":
        assert upper == lower
        assert hull == frontier(full)
    else:
        assert abs(upper - lower) < 1e-13
    # Check the entire nonnegative price ray via breakpoints and its last slope.
    assert hull[0][0] == min(a for a, _ in full)
    for price in [0] + [(v - x) / (y - u) for (u, v), (y, x) in zip(hull, hull[1:])]:
        ref = min(l + price * a for a, l in full)
        trial = min(l + price * a for a, l in hull)
        assert abs(ref - trial) < 1e-13
    fixed = tree(profile, False, depth=0)[0][1]
    assert upper < fixed
    print(profile, "policies", len(full), "vertices", len(hull), "means", u, y,
          "weight_right", w, "price", slope, "primal", upper,
          "lower", lower, "no_observation", fixed)
    if profile == "entropic":
        # Differentiate the optimum as the neural sensor accuracy changes.
        # Active policies are immediate 0 and stop on 0, else take signal 2.
        good, bad = exp(-2), exp(-1)
        m = 0.75 * good + 0.25 * bad

        def step(a):
            return exp(0.01) * a**0.97

        def deriv(a):
            return 0.97 * step(a) / a

        z = (m + step(m)) / 2
        assert u == 0 and isclose(x, step(z))
        dx = deriv(z) * (1 + deriv(m)) * (good - bad) / 2
        grad = w * (dx + slope * 0.5)

        def optimum(s):
            all_points = tree(profile, False, accuracy=s)
            support = frontier(all_points)
            (a, b), (c, d) = next((l, r) for l, r in zip(support, support[1:])
                                   if l[0] <= target < r[0])
            return b + (d - b) * (target - a) / (c - a)

        h = 1e-5
        fd = (optimum(0.75 + h) - optimum(0.75 - h)) / (2 * h)
        assert abs(fd - grad) < 1e-9 and abs(fd - w * dx) > 0.05
        print("constrained_derivative", grad, "central_diff", fd, "ignoring_law", w * dx)


def binary(logit, x0, x1, gamma):
    """Conditional CE, derivative in the second payoff, derivative in the logit."""
    p = 1 / (1 + exp(-logit))
    if gamma == 0:
        return (1 - p) * x0 + p * x1, p, p * (1 - p) * (x1 - x0)
    a, b = (1 - p) * exp(-gamma * x0), p * exp(-gamma * x1)
    q = b / (a + b)
    return -log(a + b) / gamma, q, (p - q) / gamma


def model(w, gamma, hard):
    # A fixed input, a shared encoder, random generator state, two output heads.
    enc, kernel, core, text, audio, actor = w
    z = tanh(0.8 * enc)
    channels = []
    for sign in (-1, 1):
        h = tanh(core * z + 0.4 * sign)
        t, a = tanh(text * h), tanh(audio * h)
        score = 1 - 0.5 * (t - 0.65)**2 - 0.3 * (a - 0.5)**2 - 0.2 * (t - a)**2
        dt = (0.65 - t - 0.4 * (t - a)) * (1 - t*t)
        da = (0.6 * (0.5 - a) + 0.4 * (t - a)) * (1 - a*a)
        dh = (dt * text + da * audio) * (1 - h*h)
        channels.append((score, [dh * core, 0, dh * z, dt * h, da * h, 0]))
    (low, dl), (high, dh) = channels
    ce, q, dp = binary(kernel * z, low, high, gamma)
    refine = -0.03 + 0.93 * ce
    t = tanh(text * z)
    stop = 0.4 - 0.5 * (t - 0.65)**2
    dt = (0.65 - t) * (1 - t*t)
    ds = [dt * text, 0, 0, dt * z, 0, 0]
    if hard:
        value, prob, policy = max(stop, refine), float(refine > stop), 0
    else:
        value, prob, policy = binary(actor * z, stop, refine, gamma)
    grad = [(1 - prob) * a + prob * 0.93 * ((1 - q) * b + q * c)
            for a, b, c in zip(ds, dl, dh)]
    grad[0] += prob * 0.93 * dp * kernel + policy * actor
    grad[0] *= 0.8 * (1 - z*z)
    grad[1] = prob * 0.93 * dp * z
    grad[5] = policy * z
    return value, grad, refine - stop


def gradients():
    start = [0.7, 0.3, 0.8, 0.6, 0.4, 0.9]
    worst = 0.0
    for gamma, hard in product([0, 0.6, 2], [False, True]):
        value, grad, margin = model(start, gamma, hard)
        assert margin > 0.01 and abs(grad[1]) > 0.001
        for j, g in enumerate(grad):
            h = 1e-5
            lo, hi = start.copy(), start.copy()
            lo[j] -= h
            hi[j] += h
            diff = (model(hi, gamma, hard)[0] - model(lo, gamma, hard)[0]) / (2*h)
            worst = max(worst, abs(diff - g))
    assert worst < 1e-9
    w = start.copy()
    for _ in range(40):
        value, grad, _ = model(w, 0.6, False)
        w = [x + 0.2 * dx for x, dx in zip(w, grad)]
        assert model(w, 0.6, False)[0] >= value
    print("gradients", 36, "max_abs_error", worst,
          "single_input_value", model(start, 0.6, False)[0], model(w, 0.6, False)[0])


def controls():
    outside = 0.5 * binary(0, 0, 2, 1)[0]
    inside = binary(0, 0, 1, 1)[0]
    assert outside < inside
    assert isclose(outside, binary(0, 0, 1, 2)[0])
    # Positive definite covariance and individually unprofitable actions.
    cov = F(-3, 4)
    assert 1 - cov**2 > 0 and F(1, 2) - 1 < 0
    assert 1 - (2 + 2 * cov) == F(1, 2)
    assert F(1, 4)**2 - 8**2 < 0
    # A variance-penalized backup can reject a pathwise improvement.
    assert fsum([0, 4]) / 2 - 4 < 0 < binary(0, 0, 4, 1)[0]
    # Shared latent may hide the sign that determines the best second action.
    assert binary(0, 1, 1, 1)[0] > binary(0, 0, 1, 1)[0]
    print("discount_outside_CE", outside, "discount_inside_CE", inside)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled.")
    controls()
    gradients()
    constrained("harmonic")
    constrained("entropic")
