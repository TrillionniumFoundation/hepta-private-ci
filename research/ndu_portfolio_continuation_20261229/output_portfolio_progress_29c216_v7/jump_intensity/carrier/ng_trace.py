"""Lossless contiguous JSONL segments; a prefix is never a full trace."""
import hashlib
from ng_io import PART, META, need, read, pin, parse, encode, same


class Trace:
    def __init__(self, writer, case_index):
        self.writer = writer
        self.prefix = 'case%02d' % case_index
        self.names = []
        self.total = self.records = 0
        self.complete = False
        self.closed = False

    def emit(self, row):
        raw = encode(row)
        need(len(raw) <= 1 << 20 and self.total + len(raw) <= 30 << 20, 'TRACE_BYTE_CAP')
        if not self.names:
            self.names.append(self.prefix + '/part00')
            self.writer.append(self.names[-1], b'')
        left = raw
        while left:
            offset = self.total % PART
            if offset == 0 and self.total:
                self.writer.close_file(self.names[-1])
                self.names.append(self.prefix + '/part%02d' % len(self.names))
                self.writer.append(self.names[-1], b'')
            take = min(len(left), PART - offset)
            self.writer.append(self.names[-1], left[:take])
            self.total += take
            left = left[take:]
        self.records += 1
        self.complete = row.get('type') == 'final'

    def close(self):
        if self.closed:
            return None
        for name in self.names:
            self.writer.close_file(name)
        parts, h, offset = [], hashlib.sha256(), 0
        for index, name in enumerate(self.names):
            raw, t = read(self.writer.root / name, PART)
            parts.append({'index': index, 'name': name, 'offset': offset, 'pin': pin(raw), 'token': t})
            h.update(raw)
            offset += len(raw)
        value = {'schema': 'ng.trace.v1', 'complete': self.complete,
                 'record_count': self.records, 'logical': {'bytes': offset, 'sha256': h.hexdigest()},
                 'parts': parts, 'file_eof_read': True, 'partial_record_possible': not self.complete}
        self.writer.json(self.prefix + '/TRACE.json', value, closing=True)
        self.closed = True
        return value


def load_trace(root, case_index, *, record_cap=14345):
    need(type(record_cap) is int and 1 <= record_cap <= 14345, 'REGISTERED_TRACE_CAP')
    prefix = 'case%02d' % case_index
    raw, _ = read(root / prefix / 'TRACE.json', META)
    value = parse(raw)
    need(type(value) is dict and set(value) == {'schema', 'complete', 'record_count', 'logical',
         'parts', 'file_eof_read', 'partial_record_possible'} and value['schema'] == 'ng.trace.v1'
         and value['complete'] is True and value['partial_record_possible'] is False
         and value['file_eof_read'] is True and type(value['record_count']) is int
         and 1 <= value['record_count'] <= record_cap and type(value['parts']) is list
         and 1 <= len(value['parts']) <= 10, 'FULL_TRACE_SCHEMA')
    blocks, offset = [], 0
    for index, part in enumerate(value['parts']):
        need(type(part) is dict and set(part) == {'index', 'name', 'offset', 'pin', 'token'}
             and type(part['index']) is int and part['index'] == index
             and type(part['offset']) is int and part['offset'] == offset
             and part['name'] == prefix + '/part%02d' % index, 'CONTIGUOUS_TRACE')
        block, t = read(root / part['name'], PART)
        need(same(pin(block), part['pin']) and same(t, part['token'])
             and 0 < len(block) <= PART and (index == len(value['parts']) - 1 or len(block) == PART),
             'TRACE_PART_IDENTITY')
        offset += len(block)
        blocks.append(block)
    whole = b''.join(blocks)
    need(offset <= 30 << 20 and same(pin(whole), value['logical']) and whole.endswith(b'\n'),
         'WHOLE_TRACE_EOF')
    lines = whole.splitlines(keepends=True)
    need(len(lines) == value['record_count'] and all(len(x) <= 1 << 20 and x.endswith(b'\n') for x in lines),
         'TRACE_RECORD_COUNT')
    records = [parse(x) for x in lines]
    need(all(encode(r) == line for r, line in zip(records, lines)), 'CANONICAL_TRACE_RECORDS')
    return records, value
