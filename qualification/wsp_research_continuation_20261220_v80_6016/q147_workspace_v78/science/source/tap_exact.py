"""SOURCE_ONLY. Exact arithmetic account for the fixed saved-support tap diagnostic."""
from fractions import Fraction as F

MAX_OPERATIONS = 16384
MAX_NORMALIZED_BITS = 32768
MAX_TEMP_BOUND_BITS = 65536

def need(ok, message):
    if not ok:
        raise ValueError(message)

def bits(x):
    return abs(x).bit_length()

class Exact:
    """Named rational operations, not CPU instructions or all Python intermediates."""
    def __init__(self, checkpoint, count):
        self.checkpoint, self.count = checkpoint, count
        self.operations = 0

    def gate(self, name, numerator_bound=0, denominator_bound=0):
        self.operations += 1
        need(self.operations <= MAX_OPERATIONS, "fixed exact-operation cap")
        need(max(numerator_bound, denominator_bound) <= MAX_TEMP_BOUND_BITS,
             "pre-operation integer size bound")
        c = self.count
        c["named_exact_operations"] = self.operations
        c[name] = c.get(name, 0) + 1
        c["maximum_preoperation_bit_bound"] = max(
            c.get("maximum_preoperation_bit_bound", 0),
            numerator_bound, denominator_bound)
        self.checkpoint(name, self.operations)

    def observe(self, q, cap=MAX_NORMALIZED_BITS):
        need(type(q) is F and q.denominator > 0, "normalized exact rational")
        n, d = bits(q.numerator), q.denominator.bit_length()
        need(max(n, d) <= cap, "normalized rational bit cap")
        self.count["max_normalized_numerator_bits"] = max(
            self.count.get("max_normalized_numerator_bits", 0), n)
        self.count["max_normalized_denominator_bits"] = max(
            self.count.get("max_normalized_denominator_bits", 0), d)
        return q

    def make(self, n, d=1, name="rational_constructions", cap=MAX_NORMALIZED_BITS):
        need(type(n) is int and type(d) is int and d > 0, "integer rational fields")
        self.gate(name, bits(n), d.bit_length())
        return self.observe(F(n, d), cap)

    def add(self, a, b, name):
        self.gate(name, max(bits(a.numerator)+b.denominator.bit_length(),
                           bits(b.numerator)+a.denominator.bit_length())+1,
                  a.denominator.bit_length()+b.denominator.bit_length())
        return self.observe(a+b)

    def multiply(self, a, b, name, cap=MAX_NORMALIZED_BITS):
        self.gate(name, bits(a.numerator)+bits(b.numerator),
                  a.denominator.bit_length()+b.denominator.bit_length())
        return self.observe(a*b, cap)

    def divide_positive_integer(self, a, d, name, cap=MAX_NORMALIZED_BITS):
        need(type(d) is int and 1 <= d <= 92, "fixed member-count divisor")
        self.gate(name, bits(a.numerator),
                  a.denominator.bit_length()+d.bit_length())
        return self.observe(F(a.numerator, a.denominator*d), cap)

    def sign(self, a, sign, name):
        need(sign in (-1, 1), "nonzero action incidence")
        self.gate(name, bits(a.numerator), a.denominator.bit_length())
        return self.observe(a if sign == 1 else -a)

    def equal(self, a, b, name):
        self.gate(name, max(bits(a.numerator)+b.denominator.bit_length(),
                           bits(b.numerator)+a.denominator.bit_length()))
        return a == b

    def compare(self, a, b, name):
        """One named rational ordering comparison, not a machine-operation count."""
        self.gate(name, max(bits(a.numerator)+b.denominator.bit_length(),
                           bits(b.numerator)+a.denominator.bit_length()))
        return (a > b)-(a < b)

def pack(q):
    need(type(q) is F and q.denominator > 0, "exact output rational")
    return {"numerator_hex": hex(q.numerator),
            "denominator_hex": hex(q.denominator)}

