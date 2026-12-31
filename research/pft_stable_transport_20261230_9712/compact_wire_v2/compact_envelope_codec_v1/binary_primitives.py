"""Canonical bounded unsigned LEB128, exact Fraction and ASCII components."""
from fractions import Fraction as F
from math import gcd
from pathlib import Path
import sys

LEDGER = Path(__file__).resolve().parent.parent / 'envelope_ledger_v1'
if str(LEDGER) not in sys.path:
    sys.path.insert(0, str(LEDGER))
from affine_exact import Rejected, BudgetRejected
from ledger_model import validate_tag


class Writer:
    def __init__(self, work):
        self.work, self.data = work, bytearray()

    def block(self, data):
        self.work.begin('binary_block_write')
        self.work.counts['binary_bytes_write_attempted'] = self.work.counts.get('binary_bytes_write_attempted', 0) + len(data)
        if len(self.data) + len(data) > self.work.budget.max_payload_bytes:
            raise BudgetRejected('binary payload byte cap exceeded')
        self.data.extend(data)
        self.work.counts['binary_bytes_written'] = len(self.data)
        self.work.end('binary_block_write')

    def uint(self, value, max_bits):
        self.work.begin('binary_uint_write')
        if type(value) is not int or value < 0 or value.bit_length() > max_bits:
            raise BudgetRejected('unsigned integer bit cap exceeded')
        while True:
            self.work.begin('binary_varint_byte_write')
            part = value & 127
            value >>= 7
            self.block(bytes((part | (128 if value else 0),)))
            self.work.end('binary_varint_byte_write')
            if not value:
                break
        self.work.end('binary_uint_write')

    def fraction(self, value):
        self.work.begin('binary_fraction_write')
        self.work.fraction(value)
        n, d = value.numerator, value.denominator
        self.uint(2 * n if n >= 0 else -2 * n - 1, self.work.budget.max_fraction_bits + 1)
        self.uint(d, self.work.budget.max_fraction_bits)
        self.work.end('binary_fraction_write')

    def tag(self, value):
        validate_tag(value, self.work.budget, self.work)
        data = value.encode('ascii')
        self.uint(len(data), self.work.budget.max_tag_bytes.bit_length())
        self.block(data)


class Reader:
    def __init__(self, data, work):
        if type(data) is not bytes:
            raise Rejected('immutable bytes packet required')
        if len(data) > work.budget.max_payload_bytes:
            raise BudgetRejected('binary payload byte cap exceeded')
        self.data, self.work, self.position = data, work, 0
        work.counts['binary_frame_bytes'] = len(data)
        work.counts['binary_bytes_consumed'] = 0

    def block(self, length):
        self.work.begin('binary_block_read')
        self.work.counts['binary_bytes_read_attempted'] = self.work.counts.get('binary_bytes_read_attempted', 0) + length
        if type(length) is not int or length < 0 or length > len(self.data) - self.position:
            raise Rejected('truncated binary packet')
        value = self.data[self.position:self.position + length]
        self.position += length
        self.work.counts['binary_bytes_consumed'] = self.position
        self.work.end('binary_block_read')
        return value

    def uint(self, max_bits):
        self.work.begin('binary_uint_read')
        value, count = 0, 0
        max_bytes = (max_bits + 6) // 7
        while True:
            self.work.begin('binary_varint_byte_read')
            if count >= max_bytes:
                raise BudgetRejected('unsigned varint byte cap exceeded')
            byte = self.block(1)[0]
            value |= (byte & 127) << (7 * count)
            count += 1
            if value.bit_length() > max_bits:
                raise BudgetRejected('unsigned varint bit cap exceeded')
            self.work.end('binary_varint_byte_read')
            if byte < 128:
                if count > 1 and byte == 0:
                    raise Rejected('nonminimal unsigned varint')
                break
        self.work.end('binary_uint_read')
        return value

    def fraction(self):
        self.work.begin('binary_fraction_read')
        z = self.uint(self.work.budget.max_fraction_bits + 1)
        n = z // 2 if z % 2 == 0 else -(z + 1) // 2
        d = self.uint(self.work.budget.max_fraction_bits)
        if d <= 0 or gcd(abs(n), d) != 1:
            raise Rejected('Fraction denominator must be positive and pair reduced')
        q = self.work.fraction(F(n, d))
        self.work.end('binary_fraction_read')
        return q

    def tag(self):
        length = self.uint(self.work.budget.max_tag_bytes.bit_length())
        if not 1 <= length <= self.work.budget.max_tag_bytes:
            raise BudgetRejected('binary tag length cap exceeded')
        try:
            value = self.block(length).decode('ascii')
        except UnicodeDecodeError as error:
            raise Rejected('tag must be ASCII') from error
        validate_tag(value, self.work.budget, self.work)
        return value

    def finish(self):
        if self.position != len(self.data):
            raise Rejected('trailing binary bytes')
