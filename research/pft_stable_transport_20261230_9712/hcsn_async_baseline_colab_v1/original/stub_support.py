"""Explicit 7D affine and graph-control-flow doubles; no real graph/library imports."""
from fractions import Fraction as F
from types import SimpleNamespace
from observed_point import OBSERVATIONS

def identity_matrix():
    return tuple(tuple(F(int(i == j)) for j in range(7)) for i in range(7))

def zeros():
    return tuple(F(0) for _ in range(7))

class AffineOracle:
    def __init__(self):
        self.calls = []

    def __call__(self, coordinates, purpose):
        self.calls.append({"purpose": purpose, "coordinates": coordinates})
        return tuple((F(7, 10) * x, F(7, 10) * x) for x in coordinates)

class FakeInterval:
    def __init__(self, endpoints):
        self._mpi_ = endpoints

def binary_tuple(value):
    value = F(value)
    if value == 0:
        return (0, 0, 0, 0)
    denominator = value.denominator
    assert denominator & (denominator - 1) == 0
    exponent = -(denominator.bit_length() - 1)
    mantissa = abs(value.numerator)
    while mantissa % 2 == 0:
        mantissa //= 2; exponent += 1
    return (int(value < 0), mantissa, exponent, mantissa.bit_length())

def interval(value):
    point = binary_tuple(value)
    return FakeInterval((point, point))

def fake_centered(fail_asset=None):
    class FakeHX:
        def __init__(self, *args, **kwargs):
            self.b = 1

        def equity(self, asset):
            return 0

        def first_hit(self, asset):
            if asset == fail_asset:
                raise RuntimeError("synthetic first-hit failure at " + asset)
            return 0, 0

    centered = SimpleNamespace(
        DESIGN={"observations": [{"asset": a, "channel": c} for a, c in OBSERVATIONS]},
        REF=SimpleNamespace(ClosedHX=FakeHX),
        M=SimpleNamespace(CDF_ARGUMENTS=[]), CACHE={})

    def point_observer(coordinates):
        assert len(coordinates) == 7
        centered.CACHE.clear()
        centered.M.CDF_ARGUMENTS.clear()
        model = centered.REF.ClosedHX(None)
        cache, selected = {}, []
        for asset, channel in OBSERVATIONS:
            if asset not in cache:
                model.equity(asset); model.first_hit(asset)
                cache[asset] = (interval(F(1, 2)), interval(F(1, 4)), interval(F(1, 8)))
            selected.append(cache[asset][("Call", "F", "G").index(channel)])
        return selected

    centered.point_observer = point_observer
    return centered

