"""Independent symbolic interpretation of the original three scalar Core bodies."""
from .hia_safe_core import _Theory, require
from .hia_affine_leaf_binding import LIMITS


class LeafTheory(_Theory):
    def reference(self, fn, blocks):
        z = self.z
        outcomes = []
        pending = [(fn["entry"], dict(self.inputs), z.BoolVal(True, ctx=self.ctx))]
        paths, operations = 0, 0
        self.core_counts = {"started": True, "complete": False, "processed_blocks": 0,
                            "processed_operations": 0, "terminal_outcomes": 0}

        def outcome(kind, path, value=None):
            memory = self.memory
            if kind == "return":
                for i in range(8):
                    memory = z.Store(memory, self.bv(i),
                                     z.Extract(8*i+7, 8*i, value))
            self.core_counts["terminal_outcomes"] += 1
            outcomes.append({
                "kind": kind, "path": z.simplify(path), "memory": memory,
                "value": self.bv(0) if value is None else value,
            })

        while pending:
            ident, env, path = pending.pop()
            self.check_time()
            paths += 1
            self.core_counts["processed_blocks"] = paths
            require(paths <= 1024, "local Core path cap")
            block = blocks[ident]
            for ins in block["ops"]:
                self.check_time()
                operations += 1
                self.core_counts["processed_operations"] = operations
                require(operations <= LIMITS["executed_core_operations_per_leaf"],
                        "local Core executed operation cap")
                op, attrs = ins["op"], ins["attrs"]
                args = [env[name] for name in ins["args"]]
                out = ins["out"][0]
                typ = out["type"]
                if op == "const":
                    value = self.bv(int(attrs["value"]))
                elif op in ("int.add.wrap", "int.sub.wrap"):
                    value = args[0] + args[1] if op == "int.add.wrap" else args[0] - args[1]
                elif op in ("bit.and", "bool.and", "bit.or", "bool.or"):
                    value = args[0] & args[1] if op.endswith("and") else args[0] | args[1]
                elif op in ("int.shl.checked", "int.shr.checked"):
                    bad = z.UGE(args[1], self.bv(64))
                    outcome("abort", z.And(path, bad))
                    path = z.simplify(z.And(path, z.Not(bad)))
                    value = args[0] << args[1] if op == "int.shl.checked" else z.LShR(args[0], args[1])
                elif op.startswith("compare."):
                    a, b = args
                    relation = {
                        "eq": lambda: a == b, "ne": lambda: a != b,
                        "lt": lambda: z.ULT(a, b), "gt": lambda: z.UGT(a, b),
                        "ge": lambda: z.UGE(a, b),
                    }[op.split(".")[1]]()
                    value = z.If(relation, self.bv(1), self.bv(0))
                elif op == "select":
                    value = z.If(args[0] != 0, args[1], args[2])
                else:
                    raise ValueError("unreviewed local Core operation: " + op)
                env[out["name"]] = self.normalized(value, typ)
            term = block["term"]
            if term["op"] == "ret":
                outcome("return", path, env[term["values"][0]])
            else:
                edges = [(term, path)] if term["op"] == "jump" else [
                    (term["then"], z.And(path, env[term["cond"]] != 0)),
                    (term["else"], z.And(path, env[term["cond"]] == 0)),
                ]
                for edge, guard in edges:
                    values = [env[name] for name in edge["args"]]
                    params = blocks[edge["target"]]["params"]
                    require(len(values) == len(params), "local edge arity")
                    incoming = {p["name"]: v for p, v in zip(params, values)}
                    pending.append((edge["target"], incoming, z.simplify(guard)))
        self.core_counts["complete"] = True
        return outcomes
