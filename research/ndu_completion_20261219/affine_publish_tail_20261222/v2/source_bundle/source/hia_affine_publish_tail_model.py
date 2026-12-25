"""One linear tail with one explicitly conditional, byte-writing f3 summary."""
from .hia_safe_core import require
from .hia_affine_publish_tail_binding import START, CALL, CONTINUE, END, CALLEE_ENTRY

MODEL_LIMITS = {"runs": 4, "instruction_steps": 96, "summary_applications": 4,
                "word_loads": 128, "word_stores": 128,
                "byte_loads": 1024, "byte_stores": 1024}


class TailModel:
    def __init__(self, z, checkpoint):
        self.z, self.ctx, self.checkpoint = z, z.Context(), checkpoint
        self.bv = lambda n: z.BitVecVal(n, 64, self.ctx)
        self.true, self.false = z.BoolVal(True, self.ctx), z.BoolVal(False, self.ctx)
        self.frame, self.work, self.wlen, self.output, self.olen, self.result, self.codebase = [
            z.BitVec("tail_"+n, 64, self.ctx)
            for n in ("frame", "work", "wlen", "output", "olen", "result", "code")]
        self.saved_rbp, self.return_pc, self.address = [
            z.BitVec("tail_"+n, 64, self.ctx) for n in ("saved_rbp", "return_pc", "observer")]
        self.initial = z.Array("tail_initial_bytes", z.BitVecSort(64, self.ctx),
                               z.BitVecSort(8, self.ctx))
        self.work_counts = {key: 0 for key in MODEL_LIMITS}
        self.complete_runs = 0
        self.memory_ledger_events = 0
        self.stack_lo, self.stack_hi = self.frame-self.bv(7480), self.frame+self.bv(16)
        self.initial_saved = {r: z.BitVec("tail_initial_"+r, 64, self.ctx)
                              for r in ("rbx", "r12", "r13", "r14", "r15")}
        self.h = self._assumptions()
        self.spec = self.store8(self.store8(self.initial, self.work+self.bv(24),
                                           self.bv(1)), self.result, self.bv(256))

    def count(self, key):
        self.work_counts[key] += 1
        self.checkpoint()
        require(self.work_counts[key] <= MODEL_LIMITS[key], "tail model cap:"+key)

    def load8(self, memory, address):
        self.count("word_loads")
        pieces = []
        for i in range(8):
            self.count("byte_loads")
            pieces.append(self.z.Select(memory, address+self.bv(i)))
        return self.z.Concat(*reversed(pieces))

    def store8(self, memory, address, value):
        self.count("word_stores")
        for i in range(8):
            self.count("byte_stores")
            memory = self.z.Store(memory, address+self.bv(i),
                                 self.z.Extract(8*i+7, 8*i, value))
        return memory

    def separate(self, lo, hi, other_lo, other_hi):
        return self.z.Or(self.z.ULE(hi, other_lo), self.z.ULE(other_hi, lo))

    def inside(self, address, length, lo, hi):
        b, z = self.bv, self.z
        return z.And(z.ULE(lo, address), z.ULE(address, hi),
                     z.ULE(b(length), hi-address))

    def _assumptions(self):
        z, b, f = self.z, self.bv, self.frame
        maximum = b((1 << 64)-1)
        ranges = [(self.work, self.work+self.wlen),
                  (self.output, self.output+self.olen),
                  (self.result, self.result+b(8)),
                  (self.codebase, self.codebase+b(35798)),
                  (self.stack_lo, self.stack_hi)]
        h = [z.UGE(f, b(7480)), z.ULE(f, maximum-b(16)), f&b(15) == b(0),
             self.work != b(0), z.UGE(self.wlen, b(288)),
             z.ULE(self.work, maximum-self.wlen),
             self.output != b(0), z.UGE(self.olen, b(256)),
             z.ULE(self.output, maximum-self.olen),
             self.result != b(0), z.ULE(self.result, maximum-b(8)),
             self.codebase != b(0), z.ULE(self.codebase, maximum-b(35798))]
        for i, (lo, hi) in enumerate(ranges):
            h.extend(self.separate(lo, hi, a, e) for a, e in ranges[i+1:])
        for offset, word in ((-2416, self.work), (-2408, self.wlen),
                             (-8, self.result), (0, self.saved_rbp), (8, self.return_pc)):
            h.append(self.load8(self.initial, f+b(offset)) == word)
        require(len(h) == 28, "tail complete caller assumption inventory")
        return h

    def callee_assumptions(self, call):
        z, b, maximum = self.z, self.bv, self.bv((1 << 64)-1)
        p, length, _offset, _value = call["words"]
        a, r, c, sp = call["arguments"], call["result"], self.codebase, call["sp"]
        n, stack = b(48), b(4096)
        ranges = ((a, a+n), (r, r+b(8)), (sp-stack, sp+b(8)), (c, c+b(35798)))
        nonempty = length != b(0)
        h = [z.UGE(sp, stack), z.ULE(sp, b((1 << 64)-17)), sp&b(15) == b(8),
             a != b(0), z.ULE(a, maximum-n),
             r != b(0), z.ULE(r, maximum-b(8)),
             c != b(0), z.ULE(c, maximum-b(35798)),
             z.Or(z.Not(nonempty), z.And(p != b(0), z.UGE(p+length, p)))]
        for i, (lo, hi) in enumerate(ranges):
            h.extend(self.separate(lo, hi, x, y) for x, y in ranges[i+1:])
        h.extend(z.Or(z.Not(nonempty), self.separate(p, p+length, lo, hi))
                 for lo, hi in ranges)
        require(len(h) == 20, "tail same retained buffer caller assumptions")
        return h

    def run(self, code, mutant=None):
        require(mutant in (None, "offset_8", "completion_0", "return_255"),
                "tail finite mutant inventory")
        self.count("runs")
        run = self.work_counts["runs"]
        z, b, memory = self.z, self.bv, self.initial
        r = dict(self.initial_saved, rbp=self.frame, rsp=self.frame-b(3376))
        for name in ("rax", "rcx", "rdx", "rsi", "rdi", "r8", "r9", "r10", "r11"):
            r[name] = z.BitVec("tail_run"+str(run)+"_initial_"+name, 64, self.ctx)
        faults, calls, trace, pc, normal = [], [], [], START, self.true
        post_call_reads, memory_events = [], []

        def record_word(event):
            self.memory_ledger_events += 1
            self.checkpoint()
            require(self.memory_ledger_events <= 100, "tail word ledger event cap")
            memory_events.append(event)

        def read_word(address):
            value = self.load8(memory, address)
            record_word(("load", memory, address, value, memory))
            return value

        def write_word(address, value):
            nonlocal memory
            before = memory
            memory = self.store8(memory, address, value)
            record_word(("store", before, address, value, memory))

        def access(address, writing=False):
            allowed = self.inside(address, 8, self.stack_lo, self.stack_hi)
            if writing:
                allowed = z.Or(allowed, address == self.result)
            faults.append(z.Not(allowed))
            if not writing and calls:
                post_call_reads.append(address)

        while pc != END:
            self.count("instruction_steps")
            require(pc in code, "tail exact instruction boundary")
            op, args, following = code[pc]
            trace.append(pc)
            if op == "imm":
                value = args[1]
                if mutant == "offset_8" and pc == START:
                    value = 8
                elif mutant == "completion_0" and pc == 8177:
                    value = 0
                elif mutant == "return_255" and pc == 8283:
                    value = 255
                r[args[0]] = b(value)
            elif op == "load":
                address = r[args[1]]+b(args[2])
                access(address)
                r[args[0]] = read_word(address)
            elif op == "store":
                address = r[args[0]]+b(args[1])
                access(address, True)
                write_word(address, r[args[2]])
            elif op == "lea":
                r[args[0]] = r[args[1]]+b(args[2])
            elif op == "call":
                require(pc == CALL and args == (CALLEE_ENTRY,) and following == CONTINUE,
                        "tail one retained callee only")
                self.count("summary_applications")
                pre_sp, r["rsp"] = r["rsp"], r["rsp"]-b(8)
                access(r["rsp"], True)
                write_word(r["rsp"], self.codebase+b(following))
                arg, result = r["rdi"], r["rsi"]
                words = []
                for offset in (0, 8, 16, 32):
                    access(arg+b(offset))
                    words.append(read_word(arg+b(offset)))
                pointer, length, offset, value = words
                valid = z.And(*[z.ULT(offset+b(i), length) for i in range(8)])
                call = {"pc": pc, "arguments": arg, "result": result, "sp": r["rsp"],
                        "words": words, "continuation": self.codebase+b(following),
                        "valid": valid}
                calls.append(call)
                normal = z.And(normal, valid)
                # Normal-case instantiation of the retained complete f3 theorem.
                # Abort behavior is not replaced by rollback or claimed on invalid inputs.
                write_word(pointer+offset, value)
                access(result, True)
                write_word(result, b(0))
                # Omitted callee-private writes are unobserved and never subsequently read.
                for name in ("rax", "rcx", "rdx", "rsi", "rdi", "r8", "r9", "r10", "r11"):
                    r[name] = z.BitVec("tail_run"+str(run)+"_callee_"+name, 64, self.ctx)
                r["rsp"] = pre_sp
            elif op == "leave":
                r["rsp"] = r["rbp"]
                access(r["rsp"])
                r["rbp"] = read_word(r["rsp"])
                r["rsp"] = r["rsp"]+b(8)
            elif op == "ret":
                access(r["rsp"])
                return_pc = read_word(r["rsp"])
                r["rsp"] = r["rsp"]+b(8)
                require(following == END, "tail final return boundary")
            else:
                raise ValueError("unsupported exact tail operation")
            pc = following
        require(len(trace) == 24 and len(calls) == 1, "tail complete linear path")
        self.complete_runs += 1
        return {"memory": memory, "registers": r, "return_pc": return_pc,
                "calls": calls, "faults": faults, "trace": trace, "normal": normal,
                "mutant": mutant, "private_callee_writes_projected_out": True,
                "post_call_reads": post_call_reads, "memory_events": memory_events}

    def byte_mismatch(self, row):
        a, z = self.address, self.z
        return z.And(z.Not(self.inside(a, 1, self.stack_lo, self.stack_hi)),
                     z.Select(row["memory"], a) != z.Select(self.spec, a))

