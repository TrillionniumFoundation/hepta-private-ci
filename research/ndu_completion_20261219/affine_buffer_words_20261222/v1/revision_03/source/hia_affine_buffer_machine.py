"""The actual f1/f3 bytes, including byte-memory instructions and abort prefixes."""
from .hia_safe_core_x64 import State, require
from .hia_affine_buffer_binding import LIMITS, SUBJECTS
from .hia_affine_buffer_memory import BufferMemory


class BufferExecutor(BufferMemory):
    def run(self):
        self.run_complete = False
        z = self.z
        stack = {i: z.Extract(8*i+7, 8*i, self.return_address) for i in range(8)}
        initial = State(0, z.BoolVal(True, ctx=self.ctx), dict(self.initial),
            {f: z.Bool("initial_"+f, ctx=self.ctx) for f in ("cf", "zf")},
            stack, {0: self.return_address}, self.t.memory)
        pending = [(initial, 0)]
        backedge = tuple(SUBJECTS[self.name]["backedge"])
        while pending:
            state, turns = pending.pop()
            self.states += 1
            require(self.states <= LIMITS["machine_states"], "buffer machine state cap")
            while not z.is_false(z.simplify(state.path)):
                self.t.check_time()
                self.steps += 1
                require(self.steps <= LIMITS["machine_steps"], "buffer machine step cap")
                token = (turns, state.pc)
                require(state.pc in self.code and token not in state.visited,
                        "buffer machine unexpected cycle or escape")
                state.visited = state.visited | {token}
                if state.pc == backedge[1]:
                    slot = SUBJECTS[self.name]["index_slot"]
                    index = self.memory(state, z.simplify(state.registers[5]+self.value(slot)), 8)
                    self.invariant_faults.append(z.And(state.path, index != self.value(turns)))
                    self.header_observations += 1
                self.maximum_backedges = max(turns, self.maximum_backedges)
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
                elif op == "imul":
                    destination, source = args
                    full = z.SignExt(64, regs[destination]) * z.SignExt(64, regs[source])
                    product = z.Extract(63, 0, full)
                    regs[destination] = z.simplify(product)
                    state.flags = {"cf": full != z.SignExt(64, product),
                        "zf": z.Bool("buffer_imul_undefined_zf_step_"+str(self.steps), ctx=self.ctx)}
                    self.imul_steps += 1
                elif op == "load8":
                    destination, base, disp = args
                    byte = self.memory(state, z.simplify(regs[base]+self.value(disp)), 1)
                    regs[destination] = z.ZeroExt(56, byte)
                elif op == "store8":
                    base, disp, source = args
                    self.memory(state, z.simplify(regs[base]+self.value(disp)), 1, regs[source])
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
                    if (state.pc, args[0]) == backedge:
                        if turns == LIMITS["backedges"]:
                            self.cutoff_paths.append(state.path)
                            break
                        turns += 1
                    state.pc = args[0]
                    continue
                elif op == "jcc":
                    condition = self.condition(state, args[0])
                    pending.append((state.fork(args[1], z.simplify(z.And(state.path, condition))), turns))
                    state.path = z.simplify(z.And(state.path, z.Not(condition)))
                else:
                    raise ValueError("unreviewed local machine operation: " + op)
                state.pc = nextpc
        self.t.check_time()
        self.run_complete = True
        return self.outcomes
