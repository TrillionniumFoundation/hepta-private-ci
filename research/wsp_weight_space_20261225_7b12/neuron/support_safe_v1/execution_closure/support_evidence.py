"""Fixed output envelopes for support-safe values and joint payoff/call PMFs."""
from fractions import Fraction as F
from math import gcd, lcm
import struct
import evidence as ev
import evidence_decode as old_decode
import quantize

MAX_ATOMS = 108


def values(rows):
    assert len(rows) == 396 and all(len(row) == 2 for row in rows)
    parts = ev.slots('VALUES', rows, 8, 50, 2)
    layout = dict(schema='hepta-support-safe-value-table-v1', rows=396, columns=['mean', 'inclusive_calls'],
                  parts=parts, all_parts_required=True, fraction_bits=65536)
    return ev.atomic('VALUES_LAYOUT.private.json', layout)


def pmf(name, values):
    assert 1 <= len(values) <= MAX_ATOMS and sum(values.values(), F(0)) == 1
    denominator = 1
    for probability in values.values():
        assert 0 < ev.checked(probability) <= 1
        denominator = lcm(denominator, probability.denominator)
        assert denominator.bit_length() <= 65536
    body = denominator.to_bytes((denominator.bit_length() + 7) // 8, 'big')
    raw = bytearray(struct.pack('<8sII', b'HPTSPM1\0', len(values), len(body)) + body)
    for (reward, calls), probability in sorted(values.items()):
        assert max(abs(reward.numerator).bit_length(), reward.denominator.bit_length()) <= 128
        assert type(calls) is int and 1 <= calls <= 7
        numerator = probability.numerator * (denominator // probability.denominator)
        encoded = numerator.to_bytes(max(1, (numerator.bit_length() + 7) // 8), 'big')
        assert len(encoded) <= 8192
        raw.extend(quantize.fraction_binary(reward))
        raw.extend(struct.pack('<BI', calls, len(encoded)))
        raw.extend(encoded)
    assert len(raw) <= 897912
    return dict(atoms=len(values), common_probability_denominator_bits=denominator.bit_length(),
                **ev.atomic(name + '.private.bin', bytes(raw), binary=True))


def decode_pmf(raw):
    assert len(raw) >= 16
    magic, count, size = struct.unpack_from('<8sII', raw)
    assert magic == b'HPTSPM1\0' and 1 <= count <= MAX_ATOMS and 1 <= size <= 8192
    assert 16 + size <= len(raw)
    encoded = raw[16:16 + size]
    assert encoded[0] != 0
    denominator = int.from_bytes(encoded, 'big')
    position, prior, common_gcd, answer = 16 + size, None, denominator, {}
    for _ in range(count):
        reward, position = old_decode.fraction(raw, position)
        assert max(abs(reward.numerator).bit_length(), reward.denominator.bit_length()) <= 128
        assert position + 5 <= len(raw)
        calls, length = struct.unpack_from('<BI', raw, position)
        position += 5
        assert 1 <= calls <= 7 and 1 <= length <= 8192 and position + length <= len(raw)
        encoded = raw[position:position + length]
        position += length
        assert encoded[0] != 0
        numerator = int.from_bytes(encoded, 'big')
        assert 0 < numerator <= denominator
        common_gcd = gcd(common_gcd, numerator)
        key = (reward, calls)
        assert prior is None or prior < key
        prior = key
        answer[key] = F(numerator, denominator)
    assert position == len(raw) and common_gcd == 1 and sum(answer.values(), F(0)) == 1
    return answer
