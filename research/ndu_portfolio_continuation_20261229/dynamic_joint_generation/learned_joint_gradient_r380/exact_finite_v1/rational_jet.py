"""First-order rational jets; no numerical root/model evaluation at import."""
from fractions import Fraction as Q
DIMENSION = 9
MAX_BITS = 4096
MAX_OPERATIONS = 20000

class Work:
    def __init__(self):
        self.operations = 0
        self.maximum_bits = 0
    def inspect(self, values):
        self.operations += 1
        if self.operations > MAX_OPERATIONS:
            raise ArithmeticError("fixed rational-jet operation cap")
        for value in values:
            if not isinstance(value, Q):
                raise TypeError("Fraction-only jet")
            bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
            self.maximum_bits = max(self.maximum_bits, bits)
            if bits > MAX_BITS:
                raise ArithmeticError("fixed rational bit cap")

class Jet:
    def __init__(self, value, derivative, work):
        if isinstance(value, (float, bool)) or not isinstance(value, (int, Q)):
            raise TypeError("exact jet scalar")
        if len(derivative) != DIMENSION:
            raise ValueError("fixed complete parameter dimension")
        if any(isinstance(x, (float, bool)) or not isinstance(x, (int, Q))
               for x in derivative):
            raise TypeError("exact jet derivative")
        self.value = Q(value)
        self.derivative = tuple(Q(x) for x in derivative)
        self.work = work
        work.inspect((self.value,) + self.derivative)
    def coerce(self, other):
        if isinstance(other, Jet):
            if other.work is not self.work:
                raise ValueError("jets belong to the same frozen calculation")
            return other
        return constant(other, self.work)
    def __add__(self, other):
        other = self.coerce(other)
        return Jet(self.value + other.value,
                   tuple(a + b for a, b in zip(self.derivative, other.derivative)),
                   self.work)
    __radd__ = __add__
    def __neg__(self):
        return Jet(-self.value, tuple(-x for x in self.derivative), self.work)
    def __sub__(self, other):
        return self + (-self.coerce(other))
    def __rsub__(self, other):
        return self.coerce(other) - self
    def __mul__(self, other):
        other = self.coerce(other)
        return Jet(self.value * other.value,
                   tuple(a * other.value + self.value * b
                         for a, b in zip(self.derivative, other.derivative)), self.work)
    __rmul__ = __mul__
    def __truediv__(self, other):
        other = self.coerce(other)
        if other.value == 0:
            raise ZeroDivisionError("jet denominator")
        return Jet(self.value / other.value,
                   tuple((a * other.value - self.value * b) / (other.value * other.value)
                         for a, b in zip(self.derivative, other.derivative)), self.work)
    def positive_sqrt_at(self, declared_root):
        """Differentiate an algebraic square at a predeclared exact base root."""
        root = Q(declared_root)
        if root <= 0 or root * root != self.value:
            raise ValueError("declared positive rational root does not square to input")
        return Jet(root, tuple(x / (2 * root) for x in self.derivative), self.work)

def constant(value, work):
    return Jet(value, (Q(0),) * DIMENSION, work)
def variable(index, work):
    if type(index) is not int or not 0 <= index < DIMENSION:
        raise ValueError("parameter index")
    return Jet(Q(0), tuple(Q(int(i == index)) for i in range(DIMENSION)), work)
def encoded(value):
    value = Q(value)
    return str(value.numerator) if value.denominator == 1 else str(value)
def vector(values):
    return [encoded(x) for x in values]
def describe(jet):
    return {"value": encoded(jet.value), "derivative": vector(jet.derivative)}
