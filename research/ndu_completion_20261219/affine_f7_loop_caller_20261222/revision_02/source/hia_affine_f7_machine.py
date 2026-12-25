"""Complete f7 instructions with one summary call and two visible bounded backedges."""
from .hia_safe_core_x64 import State,require
from .hia_affine_leaf_machine import LeafExecutor
from .hia_affine_f7_binding import LIMITS
from .hia_affine_f7_decode import decode_f7
from .hia_affine_f7_summary import apply_call,validate_caller_frame


class LoopCallerExecutor(LeafExecutor):
    def __init__(self,theory,item,words,decode_stats=None):
        self.t,self.z,self.ctx = theory,theory.z,theory.ctx
        z = self.z
        self.code = decode_f7(item["text"],decode_stats)
        self.frame_validation = validate_caller_frame(self.code)
        self.call_sites = dict(item["calls"])
        self.entry,self.calls,self.loan,self.words = 0,{},None,list(words)
        self.initial = {r:z.BitVec("native_register_"+str(r),64,ctx=self.ctx) for r in range(16)}
        self.sp = z.BitVec("initial_rsp",64,ctx=self.ctx)
        self.argument_base = z.BitVec("argument_table_base",64,ctx=self.ctx)
        self.result_base = z.BitVec("result_table_base",64,ctx=self.ctx)
        self.return_address = z.BitVec("caller_return_address",64,ctx=self.ctx)
        self.initial[4],self.initial[7],self.initial[6] = self.sp,self.argument_base,self.result_base
        self.argument_bytes = z.Array("initial_argument_bytes",
            z.BitVecSort(64,self.ctx),z.BitVecSort(8,self.ctx))
        for i,word in enumerate(words):
            for b in range(8):
                self.argument_bytes = z.Store(self.argument_bytes,self.value(16*i+b),
                                               z.Extract(8*b+7,8*b,word))
        self.unknown_stack = {}
        self.outcomes,self.faults,self.abi_faults = [],[],[]
        self.steps = self.states = self.result_stores = 0
        self.minimum_stack_offset = 0
        self.codebase = z.BitVec("immutable_complete_image_base",64,ctx=self.ctx)
        self.cutoff_paths,self.invariant_faults = [],[]
        self.maximum_high_backedges = self.maximum_low_backedges = 0
        self.header_observations = 0
        self.cutoff_counts = {k:0 for k in ("high","low","low_after_high")}
        self.summary_events = []
        self.summary_counts = {k:0 for k in ("attempted","completed","push_word_writes",
            "argument_word_reads","abort_outcomes","result_scratch_word_writes",
            "return_word_reads","private_havoc_regions")}

    def assumptions(self):
        z,bv,C = self.z,self.value,self.codebase
        N = LIMITS["combined_stack_bytes"]
        text_end = C+bv(LIMITS["full_image_bytes"])
        combined = self.sp-bv(N)
        return super().assumptions()+[
            z.UGE(self.sp,bv(N)),
            z.Or(z.ULE(self.argument_base+bv(16*len(self.words)),combined),
                 z.UGE(self.argument_base,self.sp+bv(8))),
            z.Or(z.ULE(self.result_base+bv(8),combined),z.UGE(self.result_base,self.sp+bv(8))),
            C != 0,z.ULE(C,bv((1<<64)-1-LIMITS["full_image_bytes"])),
            z.Or(z.ULE(text_end,combined),z.ULE(self.sp+bv(8),C)),
            z.Or(z.ULE(text_end,self.result_base),z.ULE(self.result_base+bv(8),C)),
        ]

    def run(self):
        z = self.z
        stack = {i: z.Extract(8*i+7, 8*i, self.return_address) for i in range(8)}
        initial = State(0, z.BoolVal(True, ctx=self.ctx), dict(self.initial),
            {f: z.Bool("initial_"+f, ctx=self.ctx) for f in ("cf", "zf")},
            stack, {0: self.return_address}, self.t.memory)
        pending = [(initial,0,0)]
        while pending:
            state,h,l = pending.pop()
            self.states += 1
            require(self.states <= LIMITS["machine_paths"], "f7 machine path cap")
            while not z.is_false(z.simplify(state.path)):
                self.t.check_time()
                self.steps += 1
                require(self.steps <= LIMITS["machine_steps"], "f7 machine step cap")
                key = (h,l,state.pc)
                require(state.pc in self.code and key not in state.visited,
                        "f7 machine unadmitted cycle or escape")
                state.visited = state.visited | {key}
                if state.pc in (272,704):
                    offsets,kind = (([-128,-144,-160],"high") if state.pc == 272
                                    else ([-304,-320,-336],"low"))
                    words = [self.memory(state,state.registers[5]+self.value(d),8) for d in offsets]
                    self.invariant_faults.append(z.And(
                        state.path,self.t.header_fault(kind,words,h,l)))
                    self.header_observations += 1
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
                elif op == "call":
                    apply_call(self,state,state.pc,args[0])
                elif op == "ud2":
                    self.outcomes.append(dict(kind="abort", path=state.path,
                                              value=self.value(0), memory=state.memory))
                    break
                elif op == "jmp":
                    nh = h+int(state.pc == 699)
                    nl = l+int(state.pc == 1177)
                    if state.pc in (699,1177):
                        require(args[0] == (272 if state.pc == 699 else 704),"f7 exact machine backedge")
                        reason = ("high" if nh > LIMITS["high_backedges"] else
                                  "low" if nl > LIMITS["low_backedges"] else
                                  "low_after_high" if nh and nl > LIMITS["low_backedges_after_high"] else None)
                        if reason is not None:
                            self.cutoff_paths.append(state.path)
                            self.cutoff_counts[reason] += 1
                            break
                        h,l = nh,nl
                        self.maximum_high_backedges = max(h,self.maximum_high_backedges)
                        self.maximum_low_backedges = max(l,self.maximum_low_backedges)
                    state.pc = args[0]
                    continue
                elif op == "jcc":
                    condition = self.condition(state, args[0])
                    pending.append((state.fork(args[1],z.simplify(z.And(state.path,condition))),h,l))
                    state.path = z.simplify(z.And(state.path, z.Not(condition)))
                else:
                    raise ValueError("unreviewed f7 machine operation: " + op)
                state.pc = nextpc
        self.t.check_time()
        return self.outcomes
