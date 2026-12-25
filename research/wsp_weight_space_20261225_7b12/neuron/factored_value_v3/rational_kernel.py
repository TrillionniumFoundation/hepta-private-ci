"""Exact rational linear algebra using a shared integer denominator."""
from collections import OrderedDict
from fractions import Fraction
from math import gcd, lcm

PACK_DENOMINATOR_BITS = 65536
PACK_NUMERATOR_BITS = 131072
OPERATION_BITS = 262208
CACHE_VECTORS = 1024


class Kernel:
    def __init__(self, counts):
        self.counts = counts
        self.cache = OrderedDict()
        self.maximum_denominator_bits = 0
        self.maximum_numerator_bits = 0
        self.maximum_operation_bits = 0

    def operation(self, number):
        bits = abs(number).bit_length()
        assert bits <= OPERATION_BITS, 'shared-denominator operation bit limit'
        self.maximum_operation_bits = max(self.maximum_operation_bits, bits)
        return number

    def pack(self, values):
        values = tuple(values)
        assert values and all(type(value) is Fraction for value in values)
        key = tuple((value.numerator, value.denominator) for value in values)
        self.counts['shared_denominator_pack_dispatches'] += 1
        if key in self.cache:
            self.counts['shared_denominator_pack_cache_hits'] += 1
            self.cache.move_to_end(key)
            return self.cache[key]
        denominator = 1
        for value in values:
            denominator = lcm(denominator, value.denominator)
            self.counts['shared_denominator_lcm_calls'] += 1
            assert denominator.bit_length() <= PACK_DENOMINATOR_BITS
        numerators = tuple(value.numerator * (denominator // value.denominator) for value in values)
        assert all(abs(n).bit_length() <= PACK_NUMERATOR_BITS for n in numerators)
        self.maximum_denominator_bits = max(self.maximum_denominator_bits, denominator.bit_length())
        self.maximum_numerator_bits = max(self.maximum_numerator_bits,
                                         max(abs(n).bit_length() for n in numerators))
        packed = (numerators, denominator)
        # The input Fractions are canonical, so this common-denominator vector
        # is already primitive: gcd(denominator, *numerators) equals one.
        assert gcd(denominator, *numerators) == 1
        self.cache[key] = packed
        if len(self.cache) > CACHE_VECTORS:
            self.cache.popitem(last=False)
            self.counts['shared_denominator_pack_evictions'] += 1
        self.counts['shared_denominator_pack_completions'] += 1
        return packed

    def matrix(self, rows):
        rows = tuple(tuple(row) for row in rows)
        assert rows and rows[0] and all(len(row) == len(rows[0]) for row in rows)
        flat, denominator = self.pack(tuple(x for row in rows for x in row))
        n = len(rows[0])
        self.counts['shared_denominator_matrix_compilations'] += 1
        return tuple(flat[i*n:(i+1)*n] for i in range(len(rows))), denominator

    def dot(self, left, right):
        left, left_denominator = self.pack(left)
        right, right_denominator = self.pack(right)
        assert len(left) == len(right)
        numerator = 0
        for x, y in zip(left, right):
            if x:
                numerator += self.operation(x * y)
                self.counts['shared_denominator_dot_integer_multiply_adds'] += 1
        self.operation(numerator)
        denominator = self.operation(left_denominator * right_denominator)
        self.counts['shared_denominator_dot_final_reductions'] += 1
        return Fraction(numerator, denominator)

    def advance(self, vector, matrix):
        vector, vector_denominator = self.pack(vector)
        rows, matrix_denominator = matrix
        assert len(vector) == len(rows)
        columns = len(rows[0])
        denominator = self.operation(vector_denominator * matrix_denominator)
        output = []
        for column in range(columns):
            numerator = 0
            for row, coefficient in enumerate(vector):
                if coefficient:
                    numerator += self.operation(coefficient * rows[row][column])
                    self.counts['shared_denominator_forward_integer_multiply_adds'] += 1
            self.operation(numerator)
            output.append(Fraction(numerator, denominator))
            self.counts['shared_denominator_forward_final_reductions'] += 1
        return tuple(output)

    def statistics(self):
        return dict(maximum_denominator_bits=self.maximum_denominator_bits,
                    maximum_numerator_bits=self.maximum_numerator_bits,
                    maximum_operation_bits=self.maximum_operation_bits,
                    retained_packed_vectors=len(self.cache))
