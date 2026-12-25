"""One caller buffer and one result word, under explicit live-range separation."""
from .hia_safe_core_x64 import Executor, require
from .hia_affine_leaf_machine import LeafExecutor
from .hia_affine_buffer_binding import LIMITS
from .hia_affine_buffer_decode import decode_buffer


class BufferMemory(LeafExecutor):
    def __init__(self, theory, text, name, decode_stats=None):
        self.t, self.z, self.ctx = theory, theory.z, theory.ctx
        z = self.z
        require(theory.function_name == name, "same buffer model signature")
        self.code = decode_buffer(text, name, decode_stats)
        self.name, self.entry, self.calls = name, 0, {}
        self.loan, self.words = theory.loan, list(theory.words)
        self.initial = {r: z.BitVec("native_register_"+str(r), 64, ctx=self.ctx)
                        for r in range(16)}
        self.sp = z.BitVec("initial_rsp", 64, ctx=self.ctx)
        self.argument_base = z.BitVec("argument_table_base", 64, ctx=self.ctx)
        self.result_base = theory.result_base
        self.codebase = z.BitVec("immutable_complete_image_base", 64, ctx=self.ctx)
        self.return_address = z.BitVec("caller_return_address", 64, ctx=self.ctx)
        self.initial[4], self.initial[7], self.initial[6] = (
            self.sp, self.argument_base, self.result_base)
        self.argument_extent = theory.argument_extent
        self.argument_slots = dict(theory.argument_slots)
        self.argument_bytes = z.Array("initial_argument_bytes",
            z.BitVecSort(64, self.ctx), z.BitVecSort(8, self.ctx))
        for offset, word in sorted(self.argument_slots.items()):
            for b in range(8):
                self.argument_bytes = z.Store(self.argument_bytes, self.value(offset+b),
                                             z.Extract(8*b+7, 8*b, word))
        self.unknown_stack = {}
        self.outcomes, self.faults, self.abi_faults = [], [], []
        self.byte_bounds = []
        self.cutoff_paths, self.invariant_faults = [], []
        self.steps = self.states = self.result_stores = 0
        self.minimum_stack_offset = 0
        self.byte_loads = self.byte_stores = self.imul_steps = 0
        self.header_observations = self.maximum_backedges = 0

    def memory(self, state, address, size, value=None):
        if self.offset(address) is not None:
            return Executor.memory(self, state, address, size, value)
        z, bv, write = self.z, self.value, value is not None
        offset = self.displacement(address, self.argument_base)
        if offset is not None and not write and size == 8 and 0 <= offset <= self.argument_extent-8:
            if offset in self.argument_slots:
                return self.argument_slots[offset]
            return z.Concat(*reversed([
                z.Select(self.argument_bytes, bv(offset+i)) for i in range(8)]))
        offset = self.displacement(address, self.result_base)
        if offset == 0 and size == 8:
            if write:
                self.result_stores += 1
                for i in range(8):
                    state.memory = z.Store(state.memory, self.result_base+bv(i),
                                           z.Extract(8*i+7, 8*i, value))
                return None
            return z.Concat(*reversed([
                z.Select(state.memory, self.result_base+bv(i)) for i in range(8)]))
        pointer, length, permission = self.loan
        if size != 1 or (write and permission != "mutbuf"):
            self.faults.append(state.path)
            state.path = z.BoolVal(False, ctx=self.ctx)
            return z.BitVecVal(0, size*8, ctx=self.ctx)
        allowed = z.And(length != 0, z.UGE(address, pointer), z.ULT(address, pointer+length))
        fault = z.And(state.path, z.Not(allowed))
        slot = len(self.faults)
        self.faults.append(fault)
        self.byte_bounds.append((slot, state.path, address, allowed, fault))
        state.path = z.simplify(z.And(state.path, allowed))
        if write:
            self.byte_stores += 1
            state.memory = z.Store(state.memory, address, z.Extract(7, 0, value))
            return None
        self.byte_loads += 1
        return z.Select(state.memory, address)

    def assumptions(self):
        z, bv = self.z, self.value
        pointer, length, _permission = self.loan
        a, r, c, sp = self.argument_base, self.result_base, self.codebase, self.sp
        n, stack_bytes = bv(self.argument_extent), bv(LIMITS["private_stack_bytes"])
        def separate(lo, hi, other_lo, other_hi):
            return z.Or(z.ULE(hi, other_lo), z.ULE(other_hi, lo))
        nonempty = length != 0
        ranges = ((a, a+n), (r, r+bv(8)), (sp-stack_bytes, sp+bv(8)),
                  (c, c+bv(35798)))
        assumptions = [
            z.UGE(sp, stack_bytes), z.ULE(sp, bv((1<<64)-17)), sp&bv(15) == bv(8),
            a != 0, z.ULE(a, bv((1<<64)-1)-n),
            r != 0, z.ULE(r, bv((1<<64)-1-8)),
            c != 0, z.ULE(c, bv((1<<64)-1-35798)),
            z.Or(z.Not(nonempty), z.And(pointer != 0, z.UGE(pointer+length, pointer))),
        ]
        for i, (lo, hi) in enumerate(ranges):
            for other_lo, other_hi in ranges[i+1:]:
                assumptions.append(separate(lo, hi, other_lo, other_hi))
        for lo, hi in ranges:
            assumptions.append(z.Or(z.Not(nonempty), separate(pointer, pointer+length, lo, hi)))
        return assumptions
