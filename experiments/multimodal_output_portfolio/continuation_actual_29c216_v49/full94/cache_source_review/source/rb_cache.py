"""Finite immutable memo storage; no retained live result or computed value.

Reports contain only ordered dictionaries and exact JSON scalar metadata. A
hit decodes fresh containers, so sharing the memo never introduces an alias
into the original fixed64 report graph. Saturation declines new insertions;
it cannot turn a miss or an exception into successful validation.
"""
from collections import OrderedDict
import json
import sys

RAW_BYTES = 32 << 20
RAW_ITEMS = 1024
REPORT_BYTES = 16 << 20
REPORT_ITEMS = 16384
DENSE_BYTES = 8 << 20
DENSE_ITEMS = 4096
ITEM_OVERHEAD = 384


def ordered_bytes(value):
    """Internal metadata key/report representation, NOT an original capture.

    Never sort dictionaries: class-count order and report insertion order are
    part of the original typed report's complete node stream.
    """
    return json.dumps(value, ensure_ascii=True, sort_keys=False,
                      separators=(',', ':'), allow_nan=False).encode('ascii')


def report_bytes(value):
    seen = set()
    def visit(v, depth):
        if depth > 128:
            raise ValueError('Bounded pure report metadata')
        if type(v) is dict:
            if id(v) in seen:
                raise ValueError('Report cache cannot introduce or erase aliases')
            seen.add(id(v))
            for k, x in v.items():
                if type(k) is not str:
                    raise TypeError('Report keys are original strings')
                visit(x, depth + 1)
        elif v is not None and type(v) not in (bool, int, str):
            raise TypeError('No arrays, floats, bytes or sequence coercion in a report memo')
    visit(value, 0)
    return ordered_bytes(value)


class ByteMemo:
    """Byte-only finite storage with explicit charge and no object-id keys."""
    def __init__(self, byte_cap, item_cap, *, lru=False):
        self.byte_cap, self.item_cap, self.lru = byte_cap, item_cap, lru
        self.values = OrderedDict()
        self.charged = self.high_water = self.hits = self.misses = self.skipped = 0

    @staticmethod
    def charge(key, value):
        return sys.getsizeof(key) + sys.getsizeof(value) + ITEM_OVERHEAD

    def get(self, key):
        if type(key) is not bytes:
            raise TypeError('Complete immutable metadata identity')
        item = self.values.get(key)
        if item is None:
            self.misses += 1
            return None
        self.hits += 1
        if self.lru:
            self.values.move_to_end(key)
        return item[0]

    def put(self, key, value):
        if type(key) is not bytes or type(value) is not bytes:
            raise TypeError('Immutable memo bytes only')
        old = self.values.get(key)
        if old is not None:
            if old[0] != value:
                raise ValueError('Identical memo inputs cannot yield different original bytes')
            return
        charge = self.charge(key, value)
        if charge > self.byte_cap:
            self.skipped += 1
            return
        if self.lru:
            while self.values and (self.charged + charge > self.byte_cap
                                   or len(self.values) >= self.item_cap):
                _, (_, removed) = self.values.popitem(last=False)
                self.charged -= removed
        if self.charged + charge > self.byte_cap or len(self.values) >= self.item_cap:
            self.skipped += 1
            return
        self.values[key] = (value, charge)
        self.charged += charge
        self.high_water = max(self.high_water, self.charged)

    def clear(self):
        self.values.clear()
        self.charged = 0

    def record(self):
        return {'items': len(self.values), 'charged_bytes': self.charged,
                'high_water_bytes': self.high_water, 'hits': self.hits,
                'misses': self.misses, 'declined_insertions': self.skipped,
                'byte_cap': self.byte_cap, 'item_cap': self.item_cap}


class DenseMemo:
    """Previously round-tripped scalar words, not a shared logical tuple.

    Each distinct marker receives a fresh tuple. Repeated references to the
    same marker are handled by the unchanged expansion walk's instance memo.
    """
    def __init__(self):
        self.values = {}
        self.charged = self.high_water = self.hits = self.misses = self.skipped = 0

    def get(self, key):
        if type(key) is not bytes:
            raise TypeError('Complete immutable dense identity')
        value = self.values.get(key)
        if value is None:
            self.misses += 1
            return None
        self.hits += 1
        return value[0]

    def put(self, key, value):
        if type(key) is not bytes or type(value) is not tuple:
            raise TypeError('Exact dense catalog identity and immutable scalar tuple')
        if key in self.values:
            return
        charge = (sys.getsizeof(key) + sys.getsizeof(value) + ITEM_OVERHEAD
                  + sum(sys.getsizeof(x) for x in value))
        if charge + self.charged > DENSE_BYTES or len(self.values) >= DENSE_ITEMS:
            self.skipped += 1
            return
        self.values[key] = (value, charge)
        self.charged += charge
        self.high_water = max(self.high_water, self.charged)

    def clear(self):
        self.values.clear()
        self.charged = 0

    def record(self):
        return {'items': len(self.values), 'charged_bytes': self.charged,
                'high_water_bytes': self.high_water, 'hits': self.hits,
                'misses': self.misses, 'declined_insertions': self.skipped,
                'byte_cap': DENSE_BYTES, 'item_cap': DENSE_ITEMS}
