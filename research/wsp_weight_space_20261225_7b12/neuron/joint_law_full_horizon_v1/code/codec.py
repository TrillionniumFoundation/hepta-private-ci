"""Complete exact-value documents, interned canonical binary fractions."""
from fractions import Fraction as F
import hashlib
import json
import struct
from quantize import fraction_binary
from evidence_decode import slots


def encode_document(value):
    fractions = []
    positions = {}
    def walk(item):
        if type(item) is F:
            assert max(abs(item.numerator).bit_length(), item.denominator.bit_length()) <= 65536
            if item not in positions:
                assert len(fractions) < 4096
                positions[item] = len(fractions)
                fractions.append(item)
            return {'$fraction': positions[item]}
        if type(item) is dict:
            assert all(type(key) in (str, int) for key in item)
            assert len({str(key) for key in item}) == len(item)
            return {str(key): walk(sub) for key, sub in item.items()}
        if type(item) in (list, tuple):
            return [walk(sub) for sub in item]
        assert item is None or type(item) in (str, int, bool, float)
        return item
    tree = walk(value)
    parts = []
    for first in range(0, len(fractions), 32):
        selected = fractions[first:first + 32]
        raw = struct.pack('<8sIII', b'HPTGEV1\0', first, len(selected), 1)
        raw += b''.join(fraction_binary(item) for item in selected)
        assert len(raw) <= 20 + 32 * (9 + 2 * 8192)
        offset, decoded = slots(raw)
        assert offset == first and tuple(row[0] for row in decoded) == tuple(selected)
        parts.append(raw)
    assert len(parts) <= 128
    body = {'schema': 'exact-fraction-reference-document-v1', 'fraction_count': len(fractions),
            'fraction_parts': [{'first': i * 32, 'count': min(32, len(fractions) - i * 32),
                'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()} for i, raw in enumerate(parts)],
            'document': tree}
    raw_json = (json.dumps(body, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    assert len(raw_json) <= 2 * 1024**2
    return raw_json, parts


def store_document(writer, name, value):
    body, fractions = encode_document(value)
    pins = []
    for index, raw in enumerate(fractions):
        pins.append(writer.add(name + '.fractions.' + str(index).zfill(3) + '.bin', raw))
    record = writer.add(name + '.json', body)
    return {'document': record, 'fraction_parts': pins, 'all_parts_required': True}
