"""Exact real-arithmetic row oracles for paired probability boxes (small k).

The public tensor adapter lives in probability_write.py. This dependency-free
core keeps the geometric algorithm independently testable with a different QP.
"""
import math
import sys

MAX_PAIRS = 32


def _clip(x, lo, hi):
    return max(lo, min(hi, x))


def _vector(value, size):
    if len(value) != size:
        raise ValueError("row dimension")
    out = [float(x) for x in value]
    if not all(math.isfinite(x) for x in out):
        raise ValueError("nonfinite row")
    return out


class RowWedge:
    """Absolute coordinates: sum(a)=mass, a>=|d|, and coordinate boxes."""

    def __init__(self, lo, hi, mass):
        if len(lo) % 2 or not 2 <= len(lo) <= 2 * MAX_PAIRS:
            raise ValueError("requires 1..32 pairs")
        self.k = k = len(lo) // 2
        self.lo, self.hi = _vector(lo, 2*k), _vector(hi, 2*k)
        self.mass = float(mass)
        if not math.isfinite(self.mass) or any(l > u for l, u in zip(self.lo, self.hi)):
            raise ValueError("invalid box or mass")
        self.lower = [max(self.lo[j], 0., self.lo[k+j], -self.hi[k+j]) for j in range(k)]
        # Nonnegative pair masses sum to mass, so no feasible coordinate can
        # exceed mass. Huge redundant box bounds must not weaken this geometry.
        self.upper = [min(u, self.mass) for u in self.hi[:k]]
        self.low_mass, self.high_mass = math.fsum(self.lower), math.fsum(self.upper)
        if (
            any(l > u for l, u in zip(self.lower, self.upper))
            or not self.low_mass <= self.mass <= self.high_mass
        ):
            raise ValueError("empty probability polytope")
        scale = max(1., abs(self.mass))
        self.allowance = 256 * sys.float_info.epsilon * k * scale

    def check(self, value):
        y = _vector(value, 2*self.k)
        error = max(
            abs(math.fsum(y[:self.k])-self.mass),
            max((l-v for l, v in zip(self.lo, y)), default=0.),
            max((v-u for v, u in zip(y, self.hi)), default=0.),
            max(abs(y[self.k+j])-y[j] for j in range(self.k)), 0.,
        )
        if error > self.allowance:
            raise ArithmeticError("probability constraint residual")
        return error

    def _repair_a(self, a):
        # Repair summation roundoff only, within feasible a bounds.
        a = [_clip(x, l, u) for x, l, u in zip(a, self.lower, self.upper)]
        for _ in range(3):
            residual = self.mass-math.fsum(a)
            if residual == 0:
                break
            room = [u-x if residual > 0 else x-l for x, l, u in zip(a, self.lower, self.upper)]
            j = max(range(self.k), key=room.__getitem__)
            a[j] = _clip(a[j]+residual, self.lower[j], self.upper[j])
        return a

    def project(self, value):
        """Euclidean projection, O(k log k) time and O(k) temporary storage."""
        y = _vector(value, 2*self.k)
        # Each response is constant / affine / possibly a constant kink plateau.
        specs, events = [], []
        for j, (low, high) in enumerate(zip(self.lower, self.upper)):
            u, v = y[j], y[self.k+j]
            z = _clip(v, self.lo[self.k+j], self.hi[self.k+j])
            c = abs(z)
            # b means sign(z)*v, including when v has the opposite sign.
            b = v if z > 0 else (-v if z < 0 else 0.)
            if low == high:
                specs.append((low, high, u, b, c, z, 0, 0., 0.))
            elif c <= low:
                specs.append((low, high, u, b, c, z, 1, 0., 0.))
                events.extend((u-high, u-low))
            elif c >= high:
                specs.append((low, high, u, b, c, z, 2, 0., 0.))
                events.extend((u+b-2*high, u+b-2*low))
            else:
                left = u-c
                right = left+(b-c)
                if b < c:
                    raise ArithmeticError("invalid kink ordering")
                specs.append((low, high, u, b, c, z, 3, left, right))
                events.extend((u-high, left, right, u+b-2*low))

        def response(nu):
            out = []
            for low, high, u, b, c, _, mode, left, right in specs:
                if mode == 0:
                    a = low
                elif mode == 1 or (mode == 3 and nu < left):
                    a = u-nu
                elif mode == 2 or (mode == 3 and nu > right):
                    a = (u+b-nu)/2
                else:
                    a = c
                out.append(_clip(a, low, high))
            return out

        if self.mass == self.low_mass:
            a = self.lower[:]
        elif self.mass == self.high_mass:
            a = self.upper[:]
        else:
            if not events or not all(math.isfinite(x) for x in events):
                raise ArithmeticError("unrepresentable projection breakpoints")
            events = sorted(set(events))
            left, right = 0, len(events)-1
            # Binary search over a finite list of exact breakpoints, not a
            # tolerance-stopped numerical root search.
            while right-left > 1:
                middle = (left+right)//2
                if math.fsum(response(events[middle])) > self.mass:
                    left = middle
                else:
                    right = middle
            ml = math.fsum(response(events[left]))
            mr = math.fsum(response(events[right]))
            if ml == self.mass:
                nu = events[left]
            elif mr == self.mass:
                nu = events[right]
            elif ml > self.mass > mr:
                nu = events[left] + (ml-self.mass)/(ml-mr)*(events[right]-events[left])
            else:
                raise ArithmeticError("projection mass not bracketed")
            a = response(nu)
        a = self._repair_a(a)
        d = [_clip(specs[j][5], -a[j], a[j]) for j in range(self.k)]
        out = a+d
        self.check(out)
        return out

    def linear(self, value):
        """Linear minimizer by at most two ordered marginal-cost segments/pair."""
        cost = _vector(value, 2*self.k)
        segments = []
        for j, (low, high) in enumerate(zip(self.lower, self.upper)):
            ca, cd = cost[j], cost[self.k+j]
            kink = -self.lo[self.k+j] if cd > 0 else self.hi[self.k+j]
            split = _clip(kink, low, high) if cd else low
            segments.extend(((ca-abs(cd), j, 0, split-low), (ca, j, 1, high-split)))
        if not all(math.isfinite(s[0]) for s in segments):
            raise ArithmeticError("unrepresentable segment slope")
        a = self.lower[:]
        remaining = self.mass-self.low_mass
        # Slopes within a pair cannot decrease. The phase index preserves
        # segment order in a tie; pair order deterministically breaks other ties.
        for _, j, _, capacity in sorted(segments):
            fill = min(max(remaining, 0.), capacity)
            a[j] += fill
            remaining -= fill
        a = self._repair_a(a)
        d = []
        for j in range(self.k):
            low = max(self.lo[self.k+j], -a[j])
            high = min(self.hi[self.k+j], a[j])
            cd = cost[self.k+j]
            d.append(low if cd > 0 else high if cd < 0 else _clip(0., low, high))
        out = a+d
        self.check(out)
        return out
