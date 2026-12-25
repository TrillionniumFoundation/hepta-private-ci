"""Original four-block Core with visible eight-backedge cutoffs and byte effects."""
from .hia_safe_core import _Theory, require
from .hia_affine_buffer_binding import LIMITS, SUBJECTS


def result_store(t, memory, word):
    for i in range(8):
        memory = t.z.Store(memory, t.result_base+t.bv(i),
                           t.z.Extract(8*i+7, 8*i, word))
    return memory


class BufferTheory(_Theory):
    def arguments(self, fn):
        super().arguments(fn)
        require(fn["name"] in SUBJECTS and self.loan is not None, "one buffer descriptor")
        self.function_name = fn["name"]
        self.result_base = self.z.BitVec("result_table_base", 64, ctx=self.ctx)
        self.argument_slots = {0: self.words[0], 8: self.words[1], 16: self.words[2]}
        if self.function_name == "f3":
            self.argument_slots[32] = self.words[3]
        self.argument_extent = 16*len(fn["params"])

    def reference(self, fn, blocks):
        z, bv = self.z, self.bv
        pending = [(fn["entry"], dict(self.inputs), self.memory,
                    z.BoolVal(True, ctx=self.ctx), 0)]
        outcomes, self.cutoff_paths, self.invariant_faults = [], [], []
        self.core_counts = {"started": True, "complete": False, "popped_states": 0,
            "processed_blocks": 0, "processed_operations": 0, "byte_loads": 0,
            "byte_stores": 0, "terminal_outcomes": 0, "pruned_false_paths": 0,
            "cutoff_paths": 0, "maximum_backedges": 0, "header_observations": 0}

        def outcome(kind, path, memory, value=None):
            path = z.simplify(path)
            if z.is_false(path):
                self.core_counts["pruned_false_paths"] += 1
                return
            if kind == "return":
                memory = result_store(self, memory, value)
            outcomes.append(dict(kind=kind, path=path, memory=memory,
                                 value=bv(0) if value is None else value))
            self.core_counts["terminal_outcomes"] += 1

        while pending:
            ident, env, memory, path, turns = pending.pop()
            self.check_time()
            self.core_counts["popped_states"] += 1
            require(self.core_counts["popped_states"] <= LIMITS["core_popped_states"],
                    "buffer Core popped-state cap")
            path = z.simplify(path)
            if z.is_false(path):
                self.core_counts["pruned_false_paths"] += 1
                continue
            self.core_counts["processed_blocks"] += 1
            self.core_counts["maximum_backedges"] = max(
                turns, self.core_counts["maximum_backedges"])
            require(self.core_counts["processed_blocks"] <= LIMITS["core_processed_blocks"]
                    and 0 <= turns <= LIMITS["backedges"], "buffer Core block/backedge cap")
            if ident == "b1":
                index = env[SUBJECTS[self.function_name]["header_index"]]
                self.invariant_faults.append(z.And(path, index != bv(turns)))
                self.core_counts["header_observations"] += 1
            for ins in blocks[ident]["ops"]:
                self.check_time()
                self.core_counts["processed_operations"] += 1
                require(self.core_counts["processed_operations"] <=
                        LIMITS["core_processed_operations"], "buffer Core operation cap")
                op, args = ins["op"], [env[n] for n in ins["args"]]
                out = ins["out"][0] if ins["out"] else None
                value = None
                if op == "const":
                    value = bv(int(ins["attrs"]["value"]))
                elif op == "int.add.wrap":
                    value = args[0]+args[1]
                elif op == "int.mul.wrap":
                    value = args[0]*args[1]
                elif op == "int.cast":
                    require(ins["attrs"]["mode"] == "wrap", "wrapping cast only")
                    value = args[0]
                elif op in ("bit.and", "bit.or"):
                    value = args[0]&args[1] if op == "bit.and" else args[0]|args[1]
                elif op == "compare.lt":
                    value = z.If(z.ULT(args[0], args[1]), bv(1), bv(0))
                elif op in ("int.shl.checked", "int.shr.checked"):
                    bad = z.UGE(args[1], bv(64))
                    outcome("abort", z.And(path, bad), memory)
                    path = z.simplify(z.And(path, z.Not(bad)))
                    value = args[0]<<args[1] if op == "int.shl.checked" else z.LShR(args[0], args[1])
                elif op in ("buffer.load", "buffer.store"):
                    pointer, length, permission = args[0]
                    bad = z.UGE(args[1], length)
                    outcome("abort", z.And(path, bad), memory)
                    path = z.simplify(z.And(path, z.Not(bad)))
                    address = pointer+args[1]
                    if op == "buffer.load":
                        self.core_counts["byte_loads"] += 1
                        value = z.ZeroExt(56, z.Select(memory, address))
                    else:
                        require(permission == "mutbuf" and out is None, "only mutable byte stores")
                        self.core_counts["byte_stores"] += 1
                        memory = z.Store(memory, address, z.Extract(7, 0, args[2]))
                else:
                    raise ValueError("unreviewed buffer Core operation: "+op)
                if out is not None:
                    require(value is not None, "buffer Core scalar result")
                    env[out["name"]] = self.normalized(value, out["type"])
            term = blocks[ident]["term"]
            if term["op"] == "ret":
                outcome("return", path, memory, env[term["values"][0]])
                continue
            edges = [(term, path)] if term["op"] == "jump" else [
                (term["then"], z.And(path, env[term["cond"]] != 0)),
                (term["else"], z.And(path, env[term["cond"]] == 0))]
            for edge, guard in edges:
                guard = z.simplify(guard)
                if z.is_false(guard):
                    continue
                new_turns = turns+int(ident == "b2" and edge["target"] == "b1")
                if new_turns > LIMITS["backedges"]:
                    self.cutoff_paths.append(guard)
                    self.core_counts["cutoff_paths"] += 1
                    continue
                values = [env[n] for n in edge["args"]]
                params = blocks[edge["target"]]["params"]
                require(len(values) == len(params), "buffer Core edge arity")
                incoming = {p["name"]: v for p, v in zip(params, values)}
                pending.append((edge["target"], incoming, memory, guard, new_turns))
        self.check_time()
        self.core_counts["complete"] = True
        return outcomes

    def word_specification(self):
        """Eight-byte rule; offsets are u64 modular sums, not Python indices."""
        z, bv = self.z, self.bv
        pointer, length, permission = self.loan
        offset = self.words[2]
        original = self.words[3] if permission == "mutbuf" else None
        memory, path, pieces, outcomes = self.memory, z.BoolVal(True, ctx=self.ctx), [], []
        self.specification_counts = {"started": True, "complete": False,
                                    "positions": 0, "terminal_outcomes": 0}
        for i in range(8):
            self.check_time()
            self.specification_counts["positions"] += 1
            index = offset+bv(i)
            bad = z.UGE(index, length)
            outcomes.append(dict(kind="abort", path=z.And(path, bad), value=bv(0), memory=memory))
            path = z.And(path, z.Not(bad))
            if permission == "readbuf":
                pieces.append(z.Select(memory, pointer+index))
            else:
                memory = z.Store(memory, pointer+index, z.Extract(8*i+7, 8*i, original))
        value = z.Concat(*reversed(pieces)) if permission == "readbuf" else bv(0)
        outcomes.append(dict(kind="return", path=path, value=value,
                             memory=result_store(self, memory, value)))
        self.specification_counts.update(complete=True, terminal_outcomes=len(outcomes))
        return outcomes
