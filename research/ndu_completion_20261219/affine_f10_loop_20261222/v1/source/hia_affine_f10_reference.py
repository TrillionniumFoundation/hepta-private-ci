"""Whole original f10 Core with a visible cutoff obligation, not silent truncation."""
from .hia_safe_core import _Theory, require
from .hia_affine_f10_binding import LIMITS


class LoopTheory(_Theory):
    def bit_length_spec(self, word):
        value = self.bv(0)
        for shift in range(64):
            self.check_time()
            value = self.z.If(self.z.LShR(word,self.bv(shift)) != 0,
                              self.bv(shift+1),value)
        return value

    def reference(self, fn, blocks):
        z = self.z
        outcomes = []
        pending = [(fn["entry"],dict(self.inputs),z.BoolVal(True,ctx=self.ctx),0)]
        self.cutoff_paths, self.invariant_faults = [], []
        self.core_counts = {"started":True,"complete":False,"popped_states":0,
                            "processed_blocks":0,"processed_operations":0,
                            "pruned_false_paths":0,"terminal_outcomes":0,
                            "cutoff_paths":0,"maximum_backedges":0}

        def outcome(kind, path, value=None):
            path = z.simplify(path)
            if z.is_false(path):
                self.core_counts["pruned_false_paths"] += 1
                return
            memory = self.memory
            if kind == "return":
                for i in range(8):
                    memory = z.Store(memory,self.bv(i),z.Extract(8*i+7,8*i,value))
            outcomes.append({"kind":kind,"path":path,"memory":memory,
                             "value":self.bv(0) if value is None else value})
            self.core_counts["terminal_outcomes"] += 1

        while pending:
            ident,env,path,k = pending.pop()
            self.check_time()
            self.core_counts["popped_states"] += 1
            path = z.simplify(path)
            if z.is_false(path):
                self.core_counts["pruned_false_paths"] += 1
                continue
            self.core_counts["processed_blocks"] += 1
            self.core_counts["maximum_backedges"] = max(k,self.core_counts["maximum_backedges"])
            require(self.core_counts["processed_blocks"] <= LIMITS["core_processed_blocks"]
                    and 0 <= k <= LIMITS["backedge_traversals"], "f10 Core work cap")
            if ident == "b1":
                self.invariant_faults.append(z.And(path,z.Or(
                    env["v2"] != z.LShR(self.words[0],self.bv(k)),
                    env["v3"] != self.bv(k))))
            block = blocks[ident]
            for ins in block["ops"]:
                self.check_time()
                self.core_counts["processed_operations"] += 1
                require(self.core_counts["processed_operations"] <= LIMITS["core_processed_operations"],
                        "f10 Core operation cap")
                args = [env[name] for name in ins["args"]]
                op,out = ins["op"],ins["out"][0]
                if op == "const":
                    value = self.bv(int(ins["attrs"]["value"]))
                elif op == "compare.ne":
                    value = z.If(args[0] != args[1],self.bv(1),self.bv(0))
                elif op == "int.add.wrap":
                    value = args[0]+args[1]
                elif op == "int.shr.checked":
                    bad = z.UGE(args[1],self.bv(64))
                    outcome("abort",z.And(path,bad))
                    path = z.simplify(z.And(path,z.Not(bad)))
                    value = z.LShR(args[0],args[1])
                else:
                    raise ValueError("unreviewed f10 Core operation:"+op)
                env[out["name"]] = self.normalized(value,out["type"])
            term = block["term"]
            if term["op"] == "ret":
                outcome("return",path,env[term["values"][0]])
                continue
            edges = [(term,path)] if term["op"] == "jump" else [
                (term["then"],z.And(path,env[term["cond"]] != 0)),
                (term["else"],z.And(path,env[term["cond"]] == 0))]
            for edge,guard in edges:
                guard = z.simplify(guard)
                if z.is_false(guard):
                    self.core_counts["pruned_false_paths"] += 1
                    continue
                next_k = k+int(ident == "b2" and edge["target"] == "b1")
                if next_k > LIMITS["backedge_traversals"]:
                    self.cutoff_paths.append(guard)
                    self.core_counts["cutoff_paths"] += 1
                    continue
                values = [env[name] for name in edge["args"]]
                params = blocks[edge["target"]]["params"]
                require(len(values) == len(params), "f10 Core edge arity")
                pending.append((edge["target"],{p["name"]:v for p,v in zip(params,values)},
                                guard,next_k))
        self.check_time()
        self.core_counts["complete"] = True
        return outcomes
