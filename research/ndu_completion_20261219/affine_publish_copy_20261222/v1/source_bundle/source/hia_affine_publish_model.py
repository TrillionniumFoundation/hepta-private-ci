"""Restricted byte machine plus an independent snapshot-prefix specification."""
from .hia_safe_core import require
from .hia_affine_publish_binding import START, END, LIMITS, COPY_BYTES, SOURCE_OFFSET


class CopyModel:
    def __init__(self, z, checkpoint):
        self.z, self.ctx, self.checkpoint = z, z.Context(), checkpoint
        self.bv = lambda n: z.BitVecVal(n, 64, ctx=self.ctx)
        self.false, self.true = z.BoolVal(False, self.ctx), z.BoolVal(True, self.ctx)
        self.dst, self.work, self.dlen, self.wlen, self.k, self.address = [
            z.BitVec("publish_"+name, 64, self.ctx)
            for name in ("dst","work","dlen","wlen","k","observer")]
        byte_sort, word_sort = z.BitVecSort(8,self.ctx), z.BitVecSort(64,self.ctx)
        self.initial = z.Array("publish_initial_bytes", word_sort, byte_sort)
        self.current = z.Array("publish_induction_bytes", word_sort, byte_sort)
        self.initial_df = z.Bool("publish_initial_df", self.ctx)
        self.source = self.work+self.bv(SOURCE_OFFSET)
        self.valid = z.And(z.UGE(self.dlen,self.bv(COPY_BYTES)),
                           z.UGE(self.wlen,self.bv(SOURCE_OFFSET+COPY_BYTES)))
        self.prefix_counts = {"states":0, "steps":0, "frame_loads":0, "frame_stores":0}
        self.rows = []
        self.initial_stack = {-2400:self.dst, -2392:self.dlen,
                              -2416:self.work, -2408:self.wlen}

    def assumptions(self):
        z, b, maximum = self.z, self.bv, (1<<64)-1
        d, w, dl, wl = self.dst, self.work, self.dlen, self.wlen
        return [
            z.Or(dl == b(0), d != b(0)), z.Or(wl == b(0), w != b(0)),
            z.ULE(d,b(maximum)-dl), z.ULE(w,b(maximum)-wl),
            z.Or(z.ULE(d+dl,w),z.ULE(w+wl,d)),
        ]

    def prefix_byte(self, count, address):
        z, delta = self.z, address-self.dst
        return z.If(z.ULT(delta,count),
                    z.Select(self.initial,self.source+delta),
                    z.Select(self.initial,address))

    def reference_byte(self, address):
        z, b = self.z, self.bv
        inside = z.And(z.UGE(address,self.dst),
                       z.ULT(address,self.dst+b(COPY_BYTES)))
        return z.If(inside,
                    z.Select(self.initial,self.source+(address-self.dst)),
                    z.Select(self.initial,address))

    def move_byte(self, memory, source, destination, direction):
        z, b = self.z, self.bv
        step = z.If(direction,b(-1),b(1))
        return (z.Store(memory,destination,z.Select(memory,source)),
                source+step,destination+step)

    def run_prefix(self, code):
        z, b = self.z, self.bv
        require(not self.rows and self.prefix_counts["steps"] == 0,
                "publication prefix single construction")
        initial = {"pc":START, "path":self.true, "stack":dict(self.initial_stack),
                   "registers":{r:z.BitVec("publish_initial_"+r,64,self.ctx)
                                for r in ("rax","rcx","rdi","rsi")},
                   "flags":{f:z.Bool("publish_initial_"+f,self.ctx) for f in ("cf","zf")},
                   "df":self.initial_df}
        pending = [initial]
        while pending:
            state = pending.pop()
            self.prefix_counts["states"] += 1
            require(self.prefix_counts["states"] <= LIMITS["prefix_states"],
                    "publication prefix state cap")
            while True:
                self.checkpoint()
                pc = state["pc"]
                if pc == END:
                    self.rows.append(dict(state, outcome="empty"))
                    break
                require(pc in code, "publication prefix instruction boundary")
                self.prefix_counts["steps"] += 1
                require(self.prefix_counts["steps"] <= LIMITS["prefix_steps"],
                        "publication prefix step cap")
                op, args, following = code[pc]
                r, f, stack = state["registers"], state["flags"], state["stack"]
                if op == "load":
                    require(args[1] in stack, "publication initialized frame load")
                    self.prefix_counts["frame_loads"] += 1
                    r[args[0]] = stack[args[1]]
                elif op == "store":
                    require(args[0] in {-2424,-2432,-2448,-2464,-2480},
                            "publication allowed private frame write")
                    self.prefix_counts["frame_stores"] += 1
                    stack[args[0]] = r[args[1]]
                elif op == "imm":
                    r[args[0]] = b(args[1])
                elif op in {"cmp","add","sub","test"}:
                    lhs, rhs = r[args[0]], r[args[1]]
                    if op == "test":
                        f["cf"], f["zf"] = self.false, lhs & rhs == b(0)
                    elif op == "add":
                        value = lhs+rhs
                        f["cf"], f["zf"] = z.ULT(value,lhs), value == b(0)
                        r[args[0]] = value
                    else:
                        value = lhs-rhs
                        f["cf"], f["zf"] = z.ULT(lhs,rhs), value == b(0)
                        if op == "sub":
                            r[args[0]] = value
                elif op in {"jbe","je"}:
                    condition = z.Or(f["cf"],f["zf"]) if op == "jbe" else f["zf"]
                    other = {"pc":following, "path":z.And(state["path"],z.Not(condition)),
                             "stack":dict(stack), "registers":dict(r),
                             "flags":dict(f), "df":state["df"]}
                    pending.append(other)
                    state["path"], state["pc"] = z.And(state["path"],condition), args[0]
                    continue
                elif op == "cld":
                    state["df"] = self.false
                elif op in {"ud2","rep_movsb"}:
                    self.rows.append(dict(state, outcome="abort" if op == "ud2" else "copy"))
                    break
                else:
                    raise ValueError("unsupported fixed publication operation")
                state["pc"] = following
        require(len(self.rows) == 6 and self.prefix_counts["states"] == 6,
                "publication complete six local paths")
        return self.rows

    def prefix_violation(self):
        z, b, bad = self.z, self.bv, []
        require(len(self.rows) == 6, "publication completed prefix required")
        covered = z.Or(*[row["path"] for row in self.rows])
        abort = z.Or(*[row["path"] for row in self.rows if row["outcome"] == "abort"])
        normal = z.Or(*[row["path"] for row in self.rows if row["outcome"] != "abort"])
        bad.extend((z.Not(covered),abort != z.Not(self.valid),normal != self.valid))
        frame = dict(self.initial_stack)
        frame.update({-2424:self.wlen,-2432:self.work,-2448:b(0),-2464:b(32),-2480:b(256)})
        for row in self.rows:
            require(set(row["stack"]) == set(frame), "publication complete private frame keys")
            wrong = [row["stack"][key] != value for key,value in frame.items()]
            if row["outcome"] == "empty":
                wrong.append(self.true)
            elif row["outcome"] == "copy":
                r = row["registers"]
                wrong += [r["rdi"] != self.dst,r["rsi"] != self.source,
                          r["rcx"] != b(256),r["rax"] != b(32),row["df"] != self.false]
            bad.append(z.And(row["path"],z.Or(*wrong)))
        return z.Or(*bad)
