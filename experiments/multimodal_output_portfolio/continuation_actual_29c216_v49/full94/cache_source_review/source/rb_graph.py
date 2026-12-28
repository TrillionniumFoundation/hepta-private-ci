"""The original GraphView with a view-local immutable pool-word memo.

The original parser, graph validation, mapping checks, alias accounting,
materialization and compare_original methods are inherited without edits.
Every miss executes the original complete _pool_value checks. Only arrays
whose entire base chain ends in exact immutable bytes may hit the memo.
"""
import sys
import numpy as np
from mm4_typed import GraphView as OriginalGraphView
from rb_cache import ordered_bytes

POOL_ITEMS = 128
EXTRA_POOL_BYTES = 16 << 20
POOL_METADATA_BYTES = 1 << 20


def immutable_token(value):
    if type(value) is bytes:
        return ('bytes', id(value), len(value))
    chain = []
    current = value
    for _ in range(8):
        if type(current) is bytes:
            return tuple(chain) + (('bytes', id(current), len(current)),)
        if type(current) is not np.ndarray or current.flags.writeable:
            return None
        chain.append((id(current), current.dtype.str, tuple(current.shape),
                      tuple(current.strides), current.__array_interface__['data'][0]))
        current = current.base
    return None


def token_charge(value):
    return sys.getsizeof(value) + (sum(token_charge(x) for x in value)
                                  if type(value) is tuple else 0)


class GraphView(OriginalGraphView):
    def __init__(self, manifest, load_part):
        self._word_memo = {}
        self._extra_bytes = self._metadata_bytes = 0
        self.word_proofs_computed = self.word_proofs_reused = 0
        super().__init__(manifest, load_part)

    def _part(self, index):
        before = getattr(self, 'cache_evictions', 0)
        result = super()._part(index)
        if self.cache_evictions != before:
            live = {id(x) for x in self.cache.values()}
            for key, record in tuple(self._word_memo.items()):
                if id(record[0]) not in live:
                    self._extra_bytes -= record[5]
                    self._metadata_bytes -= record[6]
                    del self._word_memo[key]
        return result

    def _pool_value(self, row, array_value):
        slot = row['slot']
        if type(slot) is not list or len(slot) != 2 or any(type(x) is not int for x in slot):
            return super()._pool_value(row, array_value)
        part = self._part(slot[0])
        values = part['arrays' if array_value else 'byte_values']
        if not 0 <= slot[1] < len(values):
            return super()._pool_value(row, array_value)
        original = values[slot[1]]
        key = ordered_bytes([array_value, row])
        item = self._word_memo.get(key)
        if item is not None and item[0] is part and item[1] is original:
            if (immutable_token(original) == item[2]
                    and immutable_token(item[3]) == item[4]):
                self.word_proofs_reused += 1
                return item[3]
        result = super()._pool_value(row, array_value)
        self.word_proofs_computed += 1
        token, returned_token = immutable_token(original), immutable_token(result)
        extra = result.nbytes if type(result) is np.ndarray and result is not original else 0
        charge = sys.getsizeof(key) + token_charge(token) + token_charge(returned_token) + 512
        if (token is not None and returned_token is not None and key not in self._word_memo
                and len(self._word_memo) < POOL_ITEMS
                and self._extra_bytes + extra <= EXTRA_POOL_BYTES
                and self._metadata_bytes + charge <= POOL_METADATA_BYTES):
            self._word_memo[key] = (part, original, token, result, returned_token, extra, charge)
            self._extra_bytes += extra
            self._metadata_bytes += charge
        return result

    def close(self):
        self._word_memo.clear()
        self._extra_bytes = self._metadata_bytes = 0
        super().close()
