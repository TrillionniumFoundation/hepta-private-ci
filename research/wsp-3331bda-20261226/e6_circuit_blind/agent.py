"""Diagnosis from quantized anonymous records. No healthy oracle, labels or pin file."""
import decode as algo
import integer
from decode import np


class Agent:
    def __init__(self,exe,tensors,g,tables,confusion,plans,X9):
        self.n=tensors
        self.tables=algo.repair_cache(tables,algo.cache_reference(g))
        # An input trace collected before a cache repair would be stale.
        algo.need(self.tables[0] is None)
        order,slots,x=algo.decode_codes(g,tables,confusion,plans,X9)
        self.order=order
        self.slots=slots
        report,packed,tail=integer.certify(exe,tensors,x,plans)
        self.packed=packed
        self.tail=tail/integer.U

    def diagnose(self,squares,command,bits=21):
        return algo.compact(self.packed,self.tail,squares,command,bits)

    def current_network(self,response):
        pair,route,sign=response
        return algo.rewire(self.n,self.slots,route,sign,pair)

    def declared_network(self,route,sign):
        # A trusted map is separate evidence. Without it, do not guess intent.
        algo.need(route is not None and sign in (-1,1))
        algo.need(sorted(route)==list(range(4)))
        return algo.rewire(self.n,self.slots,route,sign)
