"""Pre-operation rational bounds for the unexecuted fixed teacher proposal."""
from fractions import Fraction as F
import time


class ExactBudgetExceeded(RuntimeError):
    pass


class ExactBudget:
    def __init__(self, *, operations, cpu_seconds, wall_seconds, value_bits=16384, intermediate_bits=32770):
        self.cap = operations
        self.cpu_limit, self.wall_limit = cpu_seconds, wall_seconds
        self.value_bits, self.intermediate_bits = value_bits, intermediate_bits
        self.cpu0, self.wall0 = time.process_time(), time.monotonic()
        self.operations = self.max_value_bits = self.max_pre_bits = 0

    def tick(self):
        if time.process_time()-self.cpu0 > self.cpu_limit or time.monotonic()-self.wall0 > self.wall_limit:
            raise ExactBudgetExceeded('fixed phase elapsed budget')

    def value(self, x):
        if type(x) is not F:
            raise TypeError('exact Fraction operands only')
        bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length())
        if bits > self.value_bits:
            raise ExactBudgetExceeded('exact value bits')
        self.max_value_bits = max(self.max_value_bits, bits)
        return x

    def debit(self, bits):
        if bits > self.intermediate_bits or self.operations >= self.cap:
            raise ExactBudgetExceeded('pre-operation integer/operation limit')
        self.operations += 1
        self.max_pre_bits = max(self.max_pre_bits, bits)
        if self.operations % 256 == 0:
            self.tick()

    def binary(self, a, b, operation):
        self.value(a); self.value(b)
        an, ad = abs(a.numerator).bit_length(), a.denominator.bit_length()
        bn, bd = abs(b.numerator).bit_length(), b.denominator.bit_length()
        if operation in ('add', 'sub'):
            pre = max(an+bd, bn+ad)+1
            pre = max(pre, ad+bd)
        elif operation == 'mul':
            pre = max(an+bn, ad+bd)
        elif operation == 'div':
            if b == 0:
                raise ZeroDivisionError('exact denominator')
            pre = max(an+bd, ad+bn)
        else:
            raise ValueError('fixed arithmetic operation')
        self.debit(pre)
        if operation == 'add':
            value = a+b
        elif operation == 'sub':
            value = a-b
        elif operation == 'mul':
            value = a*b
        else:
            value = a/b
        return self.value(value)

    def add(self, a, b):
        return self.binary(a, b, 'add')

    def sub(self, a, b):
        return self.binary(a, b, 'sub')

    def mul(self, a, b):
        return self.binary(a, b, 'mul')

    def div(self, a, b):
        return self.binary(a, b, 'div')

    def sum(self, values):
        result = F(0)
        for value in values:
            result = self.add(result, value)
        return result

    def result(self):
        self.tick()
        return dict(arithmetic_operations=self.operations, max_value_bits=self.max_value_bits,
            max_pre_operation_bits=self.max_pre_bits, operation_cap=self.cap,
            cpu_seconds=time.process_time()-self.cpu0, wall_seconds=time.monotonic()-self.wall0,
            finite_operands_bound_fraction_comparisons=True)
