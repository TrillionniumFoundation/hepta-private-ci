"""Same private ABI and integer instruction semantics, with one explicit bounded loop."""
from .hia_safe_core_x64 import State, require
from .hia_affine_leaf_machine import LeafExecutor
from .hia_affine_f10_binding import LIMITS
from .hia_affine_f10_decode import decode_f10


class LoopExecutor(LeafExecutor):
    def __init__(self, theory, text, words, decode_stats=None):
        self.t, self.z, self.ctx = theory, theory.z, theory.ctx
        z = self.z
        self.code = decode_f10(text, decode_stats)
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
        self.codebase = z.BitVec("immutable_complete_image_base",64,ctx=self.ctx)
        self.cutoff_paths, self.invariant_faults = [], []
        self.maximum_backedges = self.header_observations = 0

    def assumptions(self):
        z, bv, C = self.z,self.value,self.codebase
        text_end = C+bv(LIMITS["full_image_bytes"])
        return super().assumptions()+[
            C != 0,z.ULE(C,bv((1<<64)-1-LIMITS["full_image_bytes"])),
            z.Or(z.ULE(text_end,self.sp-bv(4096)),z.ULE(self.sp+bv(8),C)),
            z.Or(z.ULE(text_end,self.result_base),z.ULE(self.result_base+bv(8),C)),
        ]

    def run(self):
        z = self.z
        stack = {i: z.Extract(8*i+7, 8*i, self.return_address) for i in range(8)}
        initial = State(0, z.BoolVal(True, ctx=self.ctx), dict(self.initial),
            {f: z.Bool("initial_"+f, ctx=self.ctx) for f in ("cf", "zf")},
            stack, {0: self.return_address}, self.t.memory)
        pending = [(initial,0)]
        while pending:
            state,k = pending.pop()
            self.states += 1
            require(self.states <= LIMITS["machine_paths"], "f10 machine path cap")
            while not z.is_false(z.simplify(state.path)):
                self.t.check_time()
                self.steps += 1
                require(self.steps <= LIMITS["machine_steps"], "f10 machine step cap")
                key = (k,state.pc)
                require(state.pc in self.code and key not in state.visited,
                        "f10 machine unaccounted cycle or escape")
                state.visited = state.visited | {key}
                if state.pc == LIMITS["machine_header"]:
                    self.header_observations += 1
                    x = self.memory(state,state.registers[5]-self.value(64),8)
                    n = self.memory(state,state.registers[5]-self.value(80),8)
                    self.invariant_faults.append(z.And(state.path,z.Or(
                        x != z.LShR(self.words[0],self.value(k)),n != self.value(k))))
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
                    if state.pc == LIMITS["machine_backedge"]:
                        require(args[0] == LIMITS["machine_header"], "f10 exact backedge")
                        if k >= LIMITS["backedge_traversals"]:
                            self.cutoff_paths.append(state.path)
                            break
                        k += 1
                        self.maximum_backedges = max(self.maximum_backedges,k)
                    state.pc = args[0]
                    continue
                elif op == "jcc":
                    condition = self.condition(state, args[0])
                    pending.append((state.fork(args[1], z.simplify(z.And(state.path, condition))),k))
                    state.path = z.simplify(z.And(state.path, z.Not(condition)))
                else:
                    raise ValueError("unreviewed f10 machine operation: " + op)
                state.pc = nextpc
        self.t.check_time()
        return self.outcomes
