"""The finite joint target law, with explicit visible-pixel constants."""
from dataclasses import dataclass
from fractions import Fraction as Q
from exact_arithmetic import Invalid

DIMENSION = 32
MSE_DENOMINATOR = 64
ETA = Q(4)
A = ETA/Q(128)
ITERATIONS = 32
ITERATE_BITS = 48
ITERATE_SCALE = 1 << ITERATE_BITS


@dataclass(frozen=True)
class Problem:
    identity: str
    beta: tuple
    labels: tuple
    images: tuple
    visible_errors: tuple

    def __post_init__(self):
        if type(self.identity) is not str or not self.identity:
            raise Invalid("A named retained or synthetic problem is required")
        if not all(type(x) is tuple for x in (self.beta,self.labels,self.images,self.visible_errors)):
            raise Invalid("Immutable tuple contracts")
        n = len(self.beta)
        if not 1 <= n <= 3 or len(self.labels)!=n or len(self.images)!=n or len(self.visible_errors)!=n:
            raise Invalid("At most three complete joint target atoms")
        if any(type(x) is not Q or x < 0 for x in self.beta) or sum(self.beta,Q()) != 1:
            raise Invalid("An exact normalized nonnegative target law")
        if any(type(x) is not int or not 0 <= x < 10 for x in self.labels):
            raise Invalid("A ten-token label is required")
        for row in self.images:
            if type(row) is not tuple or len(row)!=DIMENSION:
                raise Invalid("Exactly 32 missing pixels")
            if any(type(x) is not Q or not 0 <= x <= 1 for x in row):
                raise Invalid("Missing image support is in the unit cube")
        if any(type(c) is not Q or not 0 <= c <= 32 for c in self.visible_errors):
            raise Invalid("Explicit nonnegative visible squared-error constants")

    @property
    def candidate_tokens(self):
        return tuple(sorted({j for j,b in zip(self.labels,self.beta) if b > 0}))


def check_image(u):
    if type(u) is not tuple or len(u)!=DIMENSION:
        raise Invalid("Exactly 32 free pixel coordinates")
    if any(type(x) is not Q or not 0 <= x <= 1 for x in u):
        raise Invalid("The free pixel action must be in the cube")


def nearest_iterate(x):
    if type(x) is not Q or not 0 <= x <= 1:
        raise Invalid("Fixed-point midpoint outside its cube")
    y = x*ITERATE_SCALE
    n, d = y.numerator, y.denominator
    lower = n//d
    word = lower + (2*(n-lower*d) > d)
    return Q(word,ITERATE_SCALE)
