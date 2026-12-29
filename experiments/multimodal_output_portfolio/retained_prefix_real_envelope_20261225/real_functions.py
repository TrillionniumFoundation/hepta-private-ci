"""Exp/log enclosures from fixed rational series, not host libm calls."""
from fractions import Fraction as F
from interval_core import ArithmeticLimit, Engine, Interval, MAX_TRANSCENDENTALS, fraction, point, wire

EXP_TERMS, LOG_TERMS = 32, 40
MAX_ABS_EXP_ARGUMENT = F(512)


class RealEngine(Engine):
    def __init__(self, journal=None):
        super().__init__(journal)
        self.log_two = None

    def start_special(self, name, value):
        self.enter(name)
        self.transcendentals += 1
        if self.transcendentals > MAX_TRANSCENDENTALS:
            raise ArithmeticLimit('Fixed transcendental quota exhausted')
        if self.journal is not None:
            self.journal('before_real_function', function=name,
                         argument=wire(value), function_sequence=self.transcendentals)

    def finish_special(self, name, value):
        if self.journal is not None:
            self.journal('real_function_returned', function=name,
                         enclosure=wire(value), function_sequence=self.transcendentals)
        return self.leave(name, value)

    def exp_point(self, x):
        x = fraction(x)
        if abs(x) > MAX_ABS_EXP_ARGUMENT:
            raise ArithmeticLimit('Exp argument exceeds the frozen real-domain limit')
        self.start_special('exp_point', point(x))
        if x == 0:
            return self.finish_special('exp_point', point(1))
        t, squares = abs(x), 0
        while t > F(1, 2):
            t /= 2
            squares += 1
        term = total = F(1)
        for j in range(1, EXP_TERMS+1):
            self.enter('exp_series_term')
            term = fraction(term*t/j)
            total = fraction(total+term)
            self.completed['exp_series_term'] = self.completed.get('exp_series_term', 0)+1
        omitted = fraction(term*t/(EXP_TERMS+1))
        tail = fraction(omitted/(1-t/F(EXP_TERMS+2)))
        value = self.rounded(total, total+tail)
        for _ in range(squares):
            value = self.mul(value, value)
        if x < 0:
            value = self.div(point(1), value)
        return self.finish_special('exp_point', value)

    def exp(self, value):
        left = self.exp_point(value.lo)
        if value.lo == value.hi:
            return left
        return Interval(left.lo, self.exp_point(value.hi).hi)

    def log_unit(self, m):
        m = fraction(m)
        if not 1 <= m <= 2:
            raise ValueError('Log unit interval must lie in[1,2]')
        y = fraction((m-1)/(m+1))
        square = fraction(y*y)
        term, total = y, F(0)
        for j in range(LOG_TERMS):
            self.enter('log_series_term')
            total = fraction(total+term/(2*j+1))
            term = fraction(term*square)
            self.completed['log_series_term'] = self.completed.get('log_series_term', 0)+1
        tail = fraction(2*term/((2*LOG_TERMS+1)*(1-square)))
        return self.rounded(2*total, 2*total+tail)

    def log_point(self, x):
        x = fraction(x)
        if x <= 0:
            raise ValueError('Log requires a strictly positive real argument')
        self.start_special('log_point', point(x))
        if x == 1:
            return self.finish_special('log_point', point(0))
        k = x.numerator.bit_length()-x.denominator.bit_length()
        m = x/F(1 << k) if k >= 0 else x*F(1 << -k)
        if m < 1:
            k, m = k-1, m*2
        elif m >= 2:
            k, m = k+1, m/2
        unit = self.log_unit(m)
        if self.log_two is None:
            self.log_two = self.log_unit(F(2))
        value = self.add(unit, self.mul(point(k), self.log_two))
        return self.finish_special('log_point', value)

    def log(self, value):
        if value.lo <= 0:
            raise ValueError('Log interval reaches a nonpositive argument')
        left = self.log_point(value.lo)
        if value.lo == value.hi:
            return left
        return Interval(left.lo, self.log_point(value.hi).hi)

    def sigmoid_point(self, x):
        x = fraction(x)
        tail = self.exp_point(-abs(x))
        denominator = self.add(point(1), tail)
        value = self.div(point(1) if x >= 0 else tail, denominator)
        return self.clip(value, 0, 1)

    def sigmoid(self, value):
        left = self.sigmoid_point(value.lo)
        if value.lo == value.hi:
            return left
        return Interval(left.lo, self.sigmoid_point(value.hi).hi)
