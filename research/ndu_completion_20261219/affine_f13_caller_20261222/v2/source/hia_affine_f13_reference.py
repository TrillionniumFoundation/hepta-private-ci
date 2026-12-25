"""Original complete f13 Core, conditional on pure word callee/frame contracts."""
from .hia_safe_core import _Theory,require
from .hia_affine_f13_binding import CALLEES,LIMITS


class CallerTheory(_Theory):
    def __init__(self,z,timeout_ms):
        super().__init__(z,timeout_ms)
        self.summary_applications = 0
        self.summary_functions = {}
        for name,info in CALLEES.items():
            domain = [z.BitVecSort(64,self.ctx)]*info["arity"]
            self.summary_functions[name] = (
                z.Function(name+"_conditional_abort",*domain,z.BoolSort(self.ctx)),
                z.Function(name+"_conditional_return",*domain,z.BitVecSort(64,self.ctx)))

    def summarize(self,name,args):
        self.check_time()
        require(name in CALLEES and len(args) == CALLEES[name]["arity"],"f13 summary arity")
        self.summary_applications += 1
        require(self.summary_applications <= LIMITS["summary_applications"],"f13 summary work cap")
        abort,value = self.summary_functions[name]
        return abort(*args),value(*args)

    def reference(self,fn,blocks):
        z,outcomes = self.z,[]
        pending = [(fn["entry"],dict(self.inputs),z.BoolVal(True,ctx=self.ctx))]
        self.core_counts = {"started":True,"complete":False,"processed_blocks":0,
                            "processed_operations":0,"summary_calls":0,"terminal_outcomes":0,
                            "pruned_false_paths":0}
        def outcome(kind,path,value=None):
            path = z.simplify(path)
            if z.is_false(path):
                self.core_counts["pruned_false_paths"] += 1
                return
            memory = self.memory
            if kind == "return":
                for i in range(8):
                    memory = z.Store(memory,self.bv(i),z.Extract(8*i+7,8*i,value))
            outcomes.append(dict(kind=kind,path=path,memory=memory,
                                 value=self.bv(0) if value is None else value))
            self.core_counts["terminal_outcomes"] += 1
        while pending:
            ident,env,path = pending.pop()
            self.check_time()
            path = z.simplify(path)
            if z.is_false(path):
                self.core_counts["pruned_false_paths"] += 1
                continue
            self.core_counts["processed_blocks"] += 1
            require(self.core_counts["processed_blocks"] <= LIMITS["core_processed_blocks"],
                    "f13 Core path cap")
            block = blocks[ident]
            for ins in block["ops"]:
                self.check_time()
                self.core_counts["processed_operations"] += 1
                require(self.core_counts["processed_operations"] <= LIMITS["core_processed_operations"],
                        "f13 Core operation cap")
                op,args,out = ins["op"],[env[n] for n in ins["args"]],ins["out"][0]
                if op == "const":
                    value = self.bv(int(ins["attrs"]["value"]))
                elif op == "call":
                    self.core_counts["summary_calls"] += 1
                    abort,value = self.summarize(ins["attrs"]["function"],args)
                    outcome("abort",z.And(path,abort))
                    path = z.simplify(z.And(path,z.Not(abort)))
                elif op in ("int.add.wrap","int.sub.wrap"):
                    value = args[0]+args[1] if op == "int.add.wrap" else args[0]-args[1]
                elif op == "int.mul.wrap":
                    value = args[0]*args[1]
                elif op in ("bit.and","bit.or","bit.xor"):
                    value = (args[0]&args[1] if op == "bit.and" else args[0]|args[1]
                             if op == "bit.or" else args[0]^args[1])
                elif op in ("int.shl.checked","int.shr.checked"):
                    bad = z.UGE(args[1],self.bv(64))
                    outcome("abort",z.And(path,bad))
                    path = z.simplify(z.And(path,z.Not(bad)))
                    value = args[0]<<args[1] if op == "int.shl.checked" else z.LShR(args[0],args[1])
                elif op.startswith("compare."):
                    a,b = args
                    relation = {"eq":lambda:a==b,"ne":lambda:a!=b,"lt":lambda:z.ULT(a,b),
                                "gt":lambda:z.UGT(a,b),"ge":lambda:z.UGE(a,b)}[op[8:]]()
                    value = z.If(relation,self.bv(1),self.bv(0))
                else:
                    raise ValueError("unreviewed f13 Core operation:"+op)
                env[out["name"]] = self.normalized(value,out["type"])
            term = block["term"]
            if term["op"] == "ret":
                outcome("return",path,env[term["values"][0]])
                continue
            edges = [(term,path)] if term["op"] == "jump" else [
                (term["then"],z.And(path,env[term["cond"]] != 0)),
                (term["else"],z.And(path,env[term["cond"]] == 0))]
            for edge,guard in edges:
                params = blocks[edge["target"]]["params"]
                values = [env[n] for n in edge["args"]]
                require(len(values) == len(params),"f13 Core edge arity")
                pending.append((edge["target"],{p["name"]:v for p,v in zip(params,values)},guard))
        self.check_time()
        self.core_counts["complete"] = True
        return outcomes
