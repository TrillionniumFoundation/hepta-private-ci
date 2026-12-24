"""Full original f7 Core with counted high/low backedges and visible cutoffs."""
from .hia_safe_core import _Theory,require
from .hia_affine_f7_binding import LIMITS


def jam_word(t,word,count):
    """Independent total word specification, including counts at and beyond 64."""
    z,bv = t.z,t.bv
    low = word & ((bv(1)<<count)-bv(1))
    sticky = z.If(low != 0,bv(1),bv(0))
    return z.If(count == 0,word,z.If(z.UGE(count,bv(64)),
                z.If(word != 0,bv(1),bv(0)),z.LShR(word,count)|sticky))


class LoopCallerTheory(_Theory):
    def __init__(self,z,timeout_ms):
        super().__init__(z,timeout_ms)
        self.summary_applications = 0

    def summarize(self,name,args):
        self.check_time()
        require(name == "f6" and len(args) == 2,"f7 f6 summary arity")
        self.summary_applications += 1
        require(self.summary_applications <= LIMITS["summary_applications"],"f7 total summary work cap")
        return self.z.BoolVal(False,ctx=self.ctx),jam_word(self,*args)

    def header_fault(self,kind,values,h,l):
        z,bv = self.z,self.bv
        sign,exponent,x = values
        initial = jam_word(self,self.words[2],bv(h))
        common = [sign == self.words[0],exponent == self.words[1]+bv(h)-bv(l),
                  x == initial<<bv(l),x != 0]
        if kind == "high":
            common += [l == 0]
            if h:
                common += [z.UGE(x,bv(1<<55))]
        else:
            common += [z.ULT(x,bv(1<<56))]
            if h:
                common += [l == 0,z.UGE(x,bv(1<<55))]
        return z.Not(z.And(*common))

    def reference(self,fn,blocks):
        z,outcomes = self.z,[]
        pending = [(fn["entry"],dict(self.inputs),z.BoolVal(True,ctx=self.ctx),0,0)]
        self.cutoff_paths,self.invariant_faults = [],[]
        self.core_counts = {"started":True,"complete":False,"popped_states":0,
            "processed_blocks":0,"processed_operations":0,"summary_calls":0,
            "terminal_outcomes":0,"pruned_false_paths":0,"cutoff_paths":0,
            "high_cutoffs":0,"low_cutoffs":0,"low_after_high_cutoffs":0,
            "maximum_high_backedges":0,"maximum_low_backedges":0,"header_observations":0}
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
            ident,env,path,h,l = pending.pop()
            self.check_time()
            self.core_counts["popped_states"] += 1
            path = z.simplify(path)
            if z.is_false(path):
                self.core_counts["pruned_false_paths"] += 1
                continue
            self.core_counts["processed_blocks"] += 1
            self.core_counts["maximum_high_backedges"] = max(h,self.core_counts["maximum_high_backedges"])
            self.core_counts["maximum_low_backedges"] = max(l,self.core_counts["maximum_low_backedges"])
            require(self.core_counts["processed_blocks"] <= LIMITS["core_processed_blocks"]
                    and 0 <= h <= LIMITS["high_backedges"]
                    and 0 <= l <= LIMITS["low_backedges"],"f7 Core loop/path cap")
            if ident in ("b3","b6"):
                names,kind = ((("v11","v12","v13"),"high") if ident == "b3"
                              else (("v25","v26","v27"),"low"))
                self.invariant_faults.append(z.And(path,self.header_fault(
                    kind,[env[n] for n in names],h,l)))
                self.core_counts["header_observations"] += 1
            for ins in blocks[ident]["ops"]:
                self.check_time()
                self.core_counts["processed_operations"] += 1
                require(self.core_counts["processed_operations"] <= LIMITS["core_processed_operations"],
                        "f7 Core operation cap")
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
                elif op in ("bit.and","bool.and","bit.or","bool.or"):
                    value = args[0]&args[1] if op.endswith("and") else args[0]|args[1]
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
                elif op == "select":
                    value = z.If(args[0] != 0,args[1],args[2])
                else:
                    raise ValueError("unreviewed f7 Core operation:"+op)
                env[out["name"]] = self.normalized(value,out["type"])
            term = blocks[ident]["term"]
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
                nh = h+int(ident == "b4" and edge["target"] == "b3")
                nl = l+int(ident == "b7" and edge["target"] == "b6")
                reason = ("high_cutoffs" if nh > LIMITS["high_backedges"] else
                          "low_cutoffs" if nl > LIMITS["low_backedges"] else
                          "low_after_high_cutoffs" if nh and nl > LIMITS["low_backedges_after_high"] else None)
                if reason is not None:
                    self.cutoff_paths.append(guard)
                    self.core_counts["cutoff_paths"] += 1
                    self.core_counts[reason] += 1
                    continue
                values = [env[n] for n in edge["args"]]
                params = blocks[edge["target"]]["params"]
                require(len(values) == len(params),"f7 Core edge arity")
                pending.append((edge["target"],{p["name"]:v for p,v in zip(params,values)},guard,nh,nl))
        self.check_time()
        self.core_counts["complete"] = True
        return outcomes
