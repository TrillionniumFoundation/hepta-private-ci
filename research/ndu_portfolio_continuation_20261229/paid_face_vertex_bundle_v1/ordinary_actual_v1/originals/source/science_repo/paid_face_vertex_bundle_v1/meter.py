"""Fixed reservations with actual bounded integer-operation prefixes."""
from fractions import Fraction
from math import gcd
from joint_bounded_dag_v1.contract import need

BITS = 8192
RESERVATIONS = dict(session=65536, point=65536, lp_setup=16384,
                    basis=1024, final=2048)


def integer(value):
    need(type(value) is int and value.bit_length() <= BITS, "BUNDLE_INTEGER_BITS")
    return value


def ledger(work):
    return dict(reserved_units=work.units, attempted_units=work.attempted_units,
                metered_entries=work.calls, limit=work.limit,
                deadline_ns=work.deadline_ns, expired=work.expired)


class Meter:
    def __init__(self, work, progress, stage):
        self.work, self.p = work, progress
        self.record = dict(stage=stage, reservation=RESERVATIONS[stage],
            reserved=False, attempted=0, completed=0, by_kind={}, pending=None,
            last_value=None, returned=False)
        progress.phase = stage
        progress.stages.append(self.record)
        work.take("vertex_bundle." + stage, self.record["reservation"])
        self.record["reserved"] = True
        work.check()

    def perform(self, kind, function, cost=1, arguments=()):
        r = self.record
        r["pending"] = (kind, arguments, cost)
        r["attempted"] += cost
        need(r["attempted"] <= r["reservation"], "BUNDLE_STAGE_ACCOUNTING")
        self.work.check()
        out = function()
        r["last_value"] = out
        r["completed"] += cost
        r["by_kind"][kind] = r["by_kind"].get(kind, 0) + cost
        self.work.check()
        r["pending"] = None
        return out

    def op(self, name, x, y=0):
        def compute():
            a, b = integer(x), integer(y)
            if name == "mul":
                need(a.bit_length() + b.bit_length() <= BITS, "BUNDLE_PRODUCT_BITS")
                out = a * b
            elif name == "add":
                need(max(a.bit_length(), b.bit_length()) + 1 <= BITS, "BUNDLE_SUM_BITS")
                out = a + b
            elif name == "neg":
                out = -a
            elif name == "gcd":
                out = gcd(a, b)
            elif name == "div":
                need(b > 0 and a % b == 0, "BUNDLE_EXACT_DIVISION")
                out = a // b
            elif name == "cmp":
                out = (a > b) - (a < b)
            else:
                raise ValueError("BUNDLE_OPERATION")
            return integer(out)
        return self.perform(name, compute, arguments=(x, y))

    def fraction(self, n, d):
        def convert():
            integer(n)
            need(integer(d) > 0, "BUNDLE_DENOMINATOR")
            return Fraction(n, d)
        return self.perform("fraction", convert, arguments=(n, d))

    def ratio(self, value, bits):
        def check():
            need(type(value) is Fraction, "BUNDLE_FRACTION")
            n, d = value.numerator, value.denominator
            need(type(n) is int and type(d) is int and d > 0
                 and max(n.bit_length(), d.bit_length()) <= bits,
                 "BUNDLE_FRACTION_BITS")
            return n, d
        n, d = self.perform("fraction_fields", check, 2)
        need(self.op("gcd", n, d) == 1, "BUNDLE_NONCANONICAL")
        return n, d

    def scaled(self, value, denominator, bits=1024):
        n, d = self.ratio(value, bits)
        return self.op("mul", n, self.op("div", denominator, d))

    def compare(self, left, right):
        a, b = self.ratio(left, BITS)
        c, d = self.ratio(right, BITS)
        return self.op("cmp", self.op("mul", a, d), self.op("mul", c, b))

    def finish(self):
        self.perform("stage_finish", lambda: None, 32)
        self.work.check()
        self.record["returned"] = True
