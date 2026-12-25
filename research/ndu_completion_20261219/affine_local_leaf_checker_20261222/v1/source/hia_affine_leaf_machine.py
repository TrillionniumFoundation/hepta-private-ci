"""Actual leaf bytes under the selfhost private argument/result-table ABI."""
from .hia_safe_core_x64 import Executor, State, require
from .hia_affine_leaf_decode import decode_leaf


class LeafExecutor(Executor):
    def __init__(self, theory, text, words, decode_stats=None):
        self.t, self.z, self.ctx = theory, theory.z, theory.ctx
        z = self.z
        self.code = decode_leaf(text, decode_stats)
        self.entry, self.calls, self.loan, self.words = 0, {}, None, list(words)
        self.initial = {r: z.BitVec("native_register_"+str(r), 64, ctx=self.ctx)
                        for r in range(16)}
        self.sp = z.BitVec("initial_rsp", 64, ctx=self.ctx)
        self.argument_base = z.BitVec("argument_table_base", 64, ctx=self.ctx)
        self.result_base = z.BitVec("result_table_base", 64, ctx=self.ctx)
        self.return_address = z.BitVec("caller_return_address", 64, ctx=self.ctx)
        self.initial[4], self.initial[7], self.initial[6] = (
            self.sp, self.argument_base, self.result_base)
        self.argument_bytes = z.Array("initial_argument_bytes",
            z.BitVecSort(64, self.ctx), z.BitVecSort(8, self.ctx))
        for i, word in enumerate(words):
            for b in range(8):
                self.argument_bytes = z.Store(self.argument_bytes, self.value(16*i+b),
                                             z.Extract(8*b+7, 8*b, word))
        self.unknown_stack = {}
        self.outcomes, self.faults, self.abi_faults = [], [], []
        self.steps = self.states = self.result_stores = 0
        self.minimum_stack_offset = 0

    def stack_offset(self, state):
        delta = self.offset(state.registers[4])
        require(delta is not None and -4096 <= delta <= 8, "local stack cap")
        self.minimum_stack_offset = min(self.minimum_stack_offset, delta)
        return delta

    def displacement(self, address, base):
        result = self.z.simplify(address - base)
        return result.as_signed_long() if self.z.is_bv_value(result) else None

    def memory(self, state, address, size, value=None):
        if self.offset(address) is not None:
            return super().memory(state, address, size, value)
        z, write = self.z, value is not None
        offset = self.displacement(address, self.argument_base)
        if offset is not None and not write and size == 8 and 0 <= offset <= 16*len(self.words)-8:
            if offset % 16 == 0:
                return self.words[offset // 16]
            return z.Concat(*reversed([
                z.Select(self.argument_bytes, self.value(offset+i)) for i in range(8)]))
        offset = self.displacement(address, self.result_base)
        if offset == 0 and size == 8:
            if write:
                self.result_stores += 1
                for i in range(8):
                    state.memory = z.Store(state.memory, self.value(i),
                                           z.Extract(8*i+7, 8*i, value))
                return None
            return z.Concat(*reversed([
                z.Select(state.memory, self.value(i)) for i in range(8)]))
        self.faults.append(state.path)
        state.path = z.BoolVal(False, ctx=self.ctx)
        return z.BitVecVal(0, size*8, ctx=self.ctx)

    def assumptions(self):
        z, bv = self.z, self.value
        a, r, n, sp = self.argument_base, self.result_base, 16*len(self.words), self.sp
        valid_a = z.And(a != 0, z.ULE(a, bv((1<<64)-1-n)))
        valid_r = z.And(r != 0, z.ULE(r, bv((1<<64)-1-8)))
        separate = z.Or(z.ULE(a+bv(n), r), z.ULE(r+bv(8), a))
        a_stack = z.Or(z.ULE(a+bv(n), sp-bv(4096)), z.UGE(a, sp+bv(8)))
        r_stack = z.Or(z.ULE(r+bv(8), sp-bv(4096)), z.UGE(r, sp+bv(8)))
        return [
            z.UGE(sp, bv(4096)), z.ULE(sp, bv((1<<64)-17)),
            sp & bv(15) == bv(8), valid_a, valid_r, separate, a_stack, r_stack,
        ]

    def run(self):
        z = self.z
        stack = {i: z.Extract(8*i+7, 8*i, self.return_address) for i in range(8)}
        initial = State(0, z.BoolVal(True, ctx=self.ctx), dict(self.initial),
            {f: z.Bool("initial_"+f, ctx=self.ctx) for f in ("cf", "zf")},
            stack, {0: self.return_address}, self.t.memory)
        pending = [initial]
        while pending:
            state = pending.pop()
            self.states += 1
            require(self.states <= 4096, "local machine path cap")
            while not z.is_false(z.simplify(state.path)):
                self.t.check_time()
                self.steps += 1
                require(self.steps <= 65536, "local machine step cap")
                require(state.pc in self.code and state.pc not in state.visited,
                        "local machine cycle or escape")
                state.visited = state.visited | {state.pc}
                ins = self.code[state.pc]
                op, args, nextpc, regs = ins.op, ins.args, state.pc+ins.size, state.registers
                if op == "imm":
                    regs[args[0]] = self.value(args[1])
                elif op == "mov":
                    regs[args[0]] = regs[args[1]]
                elif op == "movzx8":
                    regs[args[0]] = z.simplify(regs[args[1]] & self.value(255))
                elif op == "cmovne":
                    regs[args[0]] = z.simplify(z.If(
                        z.Not(state.flags["zf"]), regs[args[1]], regs[args[0]]))
                elif op in ("load", "lea"):
                    dst, base, disp = args
                    address = z.simplify(regs[base] + self.value(disp))
                    regs[dst] = address if op == "lea" else self.memory(state, address, 8)
                elif op == "store":
                    base, disp, src = args
                    self.memory(state, z.simplify(regs[base]+self.value(disp)), 8, regs[src])
                elif op in ("add", "sub", "and", "or", "xor", "cmp", "test"):
                    self.alu(state, op, args[0], regs[args[1]])
                elif op == "immediate_alu":
                    self.alu(state, args[0], args[1], self.value(args[2]))
                elif op in ("shl_cl", "shr_cl"):
                    register = args[0]
                    old, count = regs[register], regs[1] & self.value(63)
                    result = old << count if op == "shl_cl" else z.LShR(old, count)
                    shifted = (z.LShR(old, self.value(64)-count) if op == "shl_cl"
                               else z.LShR(old, count-self.value(1))) & self.value(1)
                    state.flags = {
                        "zf": z.If(count == 0, state.flags["zf"], result == 0),
                        "cf": z.If(count == 0, state.flags["cf"], shifted != 0),
                    }
                    regs[register] = z.simplify(result)
                elif op == "setcc":
                    condition, register = args
                    regs[register] = z.simplify(
                        (regs[register] & self.value(~255)) |
                        z.If(self.condition(state, condition), self.value(1), self.value(0)))
                elif op == "push":
                    value = regs[args[0]]
                    regs[4] = z.simplify(regs[4]-self.value(8))
                    self.memory(state, regs[4], 8, value)
                elif op == "leave":
                    regs[4] = regs[5]
                    value = self.memory(state, regs[4], 8)
                    regs[4] = z.simplify(regs[4]+self.value(8))
                    regs[5] = value
                elif op == "ret":
                    address = self.memory(state, regs[4], 8)
                    regs[4] = z.simplify(regs[4]+self.value(8))
                    restored = z.And(address == self.return_address,
                        regs[4] == self.sp+self.value(8),
                        *[regs[r] == self.initial[r] for r in (3,5,12,13,14,15)])
                    self.abi_faults.append(z.And(state.path, z.Not(restored)))
                    value = self.memory(state, self.result_base, 8)
                    self.outcomes.append(dict(kind="return", path=state.path,
                                              value=value, memory=state.memory))
                    break
                elif op == "ud2":
                    self.outcomes.append(dict(kind="abort", path=state.path,
                                              value=self.value(0), memory=state.memory))
                    break
                elif op == "jmp":
                    state.pc = args[0]
                    continue
                elif op == "jcc":
                    condition = self.condition(state, args[0])
                    pending.append(state.fork(args[1], z.simplify(z.And(state.path, condition))))
                    state.path = z.simplify(z.And(state.path, z.Not(condition)))
                else:
                    raise ValueError("unreviewed local machine operation: " + op)
                state.pc = nextpc
        self.t.check_time()
        return self.outcomes
