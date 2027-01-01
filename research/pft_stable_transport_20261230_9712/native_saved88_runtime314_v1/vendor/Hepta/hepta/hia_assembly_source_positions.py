"""Mechanical expansion of the native assembly frontend's 128-byte records.

This module does not parse assembly or grant Core/machine admission. Structural
indices, repeated paths and identifier grammar remain the producer/checker's
responsibility. Only the record protocol and its original UTF-8 spans are read.
"""
from __future__ import annotations

from array import array
import json
import struct

MAX_SOURCE_BYTES = 1 << 20
POSITION_RECORD_SCHEMA = 'hepta.hia.assembly-position-record.v2'
_MISSING = (1 << 64) - 1
_RECORD = struct.Struct('<16Q')
_KINDS = {
    1: 'module', 2: 'exports', 3: 'function', 4: 'block', 5: 'instruction',
    6: 'terminator', 7: 'value_definition', 8: 'value_use',
    9: 'function_reference', 10: 'block_reference', 11: 'returned_loan_origin',
    12: 'expanded_value_definition', 13: 'attributes', 14: 'expanded_attributes',
}
_FUNCTION = '/functions/{fn}'
_BLOCK = _FUNCTION + '/blocks/{block}'
_OP = _BLOCK + '/ops/{op}'
_TERM = _BLOCK + '/term'
# Each path has one kind and exactly the context indices it consumes. The
# writer sets unused item slots to zero; those slots do not affect any path.
_PATHS = {
    1: (1, '/module', ()),
    2: (2, '/exports', ()),
    3: (3, _FUNCTION, ('fn',)),
    4: (4, _BLOCK, ('fn', 'block')),
    5: (5, _OP, ('fn', 'block', 'op')),
    6: (6, _TERM, ('fn', 'block')),
    11: (7, _FUNCTION + '/params/{item}', ('fn', 'item')),
    12: (7, _BLOCK + '/params/{item}', ('fn', 'block', 'item')),
    13: (7, _OP + '/out/{item}', ('fn', 'block', 'op', 'item')),
    14: (8, _OP + '/args/{item}', ('fn', 'block', 'op', 'item')),
    15: (8, _TERM + '/values/{item}', ('fn', 'block', 'item')),
    16: (8, _TERM + '/args/{item}', ('fn', 'block', 'item')),
    17: (8, _TERM + '/then/args/{item}', ('fn', 'block', 'item')),
    18: (8, _TERM + '/else/args/{item}', ('fn', 'block', 'item')),
    19: (8, _TERM + '/cond', ('fn', 'block')),
    20: (9, _OP + '/attrs/function', ('fn', 'block', 'op')),
    21: (10, _TERM + '/target', ('fn', 'block')),
    22: (10, _TERM + '/then/target', ('fn', 'block')),
    23: (10, _TERM + '/else/target', ('fn', 'block')),
    24: (11, _FUNCTION + '/return_loans/{item}', ('fn', 'item')),
    25: (13, _OP + '/attrs', ('fn', 'block', 'op')),
    26: (12, _BLOCK + '/params/{item}', ('fn', 'block', 'item')),
    27: (14, _OP + '/attrs', ('fn', 'block', 'op')),
}
_FLAGS = {
    1: (0,), 2: (1,), 3: (1,), 4: (1,), 5: (1,), 6: (1,),
    7: (0,), 8: (0,), 9: (0, 2), 10: (0,), 11: (2, 3), 12: (0,), 13: (1,), 14: (1,),
}


def _coordinates(raw):
    try:
        raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise ValueError('native assembly positions require valid UTF-8 source') from exc
    # One bounded pass: each byte boundary stores (line << 32) | column.
    # Continuation-byte slots stay zero. Both coordinates fit in 32 bits under
    # the 1 MiB source limit; every record lookup is then constant time.
    positions = array('Q', [0]) * (len(raw) + 1)
    line = column = 1
    for offset, byte in enumerate(raw):
        if byte & 0xc0 != 0x80:
            positions[offset] = (line << 32) | column
            if byte == 10:
                line, column = line + 1, 1
            else:
                column += 1
    positions[len(raw)] = (line << 32) | column
    return positions


def decode_positions(raw: bytes, records: bytes) -> list[dict]:
    """Expand ordered little-endian 16Q records into source-map node dicts.

    Offsets are zero-based original UTF-8 bytes; columns are one-based Unicode
    code points and ends are exclusive. Bad protocol data raises ValueError.
    No structural index is checked against a Core inventory, and no duplicate
    node/path is removed. Returned null origins omit ``value`` as the existing
    source-map shape does; JSON strings retain their actual native item index.
    """
    if type(raw) is not bytes or type(records) is not bytes:
        raise ValueError('native assembly source and position records must be bytes')
    if len(raw) > MAX_SOURCE_BYTES:
        raise ValueError('native assembly position source exceeds 1 MiB')
    if len(records) % _RECORD.size:
        raise ValueError('native assembly position records must be multiples of 128 bytes')
    if len(records) // _RECORD.size > len(raw) + 1:
        raise ValueError('native assembly position count exceeds its source bound')
    coordinates = _coordinates(raw)
    ascii_values, json_values = {}, {}
    nodes = []

    def reject(index, reason):
        raise ValueError(f'native assembly position record {index}: {reason}')

    def span(index, start, end, label):
        if not 0 <= start <= end <= len(raw):
            reject(index, label + ' is outside the original source')
        first, last = coordinates[start], coordinates[end]
        if not first or not last:
            reject(index, label + ' is not on UTF-8 boundaries')
        return first >> 32, first & 0xffffffff, last >> 32, last & 0xffffffff

    def ascii_value(index, start, end, label):
        span(index, start, end, label)
        key = (start, end)
        if key not in ascii_values:
            try:
                ascii_values[key] = raw[start:end].decode('ascii')
            except UnicodeDecodeError:
                reject(index, label + ' must identify ASCII bytes')
        return ascii_values[key]

    for index, row in enumerate(_RECORD.iter_unpack(records)):
        (kind, path_code, fn, block, op, item, start, end, value_start,
         value_end, declared_line, flags, fn_start, fn_end, block_start, block_end) = row
        spec = _PATHS.get(path_code)
        if spec is None or spec[0] != kind:
            reject(index, 'unknown or incompatible kind/path code')
        if flags not in _FLAGS[kind]:
            reject(index, 'unknown or incompatible value flags')
        _, template, required = spec
        indices = {'fn': fn, 'block': block, 'op': op, 'item': item}
        for name in ('fn', 'block', 'op'):
            if (indices[name] != _MISSING) != (name in required):
                reject(index, name + ' context index disagrees with its path')
        if 'item' in required and item == _MISSING:
            reject(index, 'missing item index')
        line, column, end_line, end_column = span(index, start, end, 'span')
        if declared_line != line:
            reject(index, 'line disagrees with the original source')
        node = {'path': template.format(**indices), 'kind': _KINDS[kind],
                'line': line, 'column': column, 'end_line': end_line,
                'end_column': end_column, 'byte_start': start, 'byte_end': end}
        for name, output_name, first, last in (
                ('fn', 'function', fn_start, fn_end),
                ('block', 'block', block_start, block_end)):
            if name in required:
                if first == _MISSING or last == _MISSING:
                    reject(index, 'missing ' + output_name + ' name span')
                node[output_name] = ascii_value(index, first, last, output_name + ' name')
            elif first != _MISSING or last != _MISSING:
                reject(index, output_name + ' name without its context')
        if flags in (1, 3):
            if value_start != _MISSING or value_end != _MISSING:
                reject(index, 'absent value requires two missing offsets')
        elif flags == 0:
            node['value'] = ascii_value(index, value_start, value_end, 'value')
        else:
            span(index, value_start, value_end, 'JSON string value')
            if (value_start == 0 or value_end >= len(raw)
                    or raw[value_start - 1] != 34 or raw[value_end] != 34):
                reject(index, 'JSON string value must exclude its surrounding quotes')
            key = (value_start, value_end)
            if key not in json_values:
                try:
                    value = json.loads(raw[value_start - 1:value_end + 1])
                except (ValueError, UnicodeError):
                    reject(index, 'invalid complete JSON string value')
                if type(value) is not str:
                    reject(index, 'returned loan value is not a JSON string')
                json_values[key] = value
            node['value'] = json_values[key]
        if path_code == 26:
            node['origin_path'] = f'/functions/{fn}/params/{item}'
        nodes.append(node)
    return nodes
