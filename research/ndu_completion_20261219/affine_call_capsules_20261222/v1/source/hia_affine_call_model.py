"""Byte-precise caller wiring, conditional on the named callee summary contract."""
from .hia_safe_core import require
from .hia_affine_call_binding import LIMITS, LEAVES, validate_layout


class CallCapsule:
    def __init__(self, theory, item):
        self.t, self.z, self.ctx, self.item = theory, theory.z, theory.ctx, item
        z, ctx = self.z, self.ctx
        validate_layout(item)
        self.base = z.BitVec("caller_rbp", 64, ctx=ctx)
        self.code_base = z.BitVec("immutable_image_base", 64, ctx=ctx)
        self.observe = z.BitVec("arbitrary_observed_address", 64, ctx=ctx)
        self.memory0 = z.Array("caller_initial_bytes", z.BitVecSort(64,ctx), z.BitVecSort(8,ctx))
        self.child_byte = z.BitVec("arbitrary_child_private_byte", 8, ctx=ctx)
        self.initial = {r: z.BitVec("caller_register_"+str(r),64,ctx=ctx) for r in range(16)}
        self.initial[5] = self.base
        self.initial[4] = self.base-self.bv(item["frame"])
        self.registers = dict(self.initial)
        self.flags = {k: z.Bool("caller_"+k,ctx=ctx) for k in ("cf","zf")}
        self.bytes, self.observed = {}, z.Select(self.memory0,self.observe)
        self.faults, self.abi_faults = [], []
        self.abort = None
        self.call_arguments, self.summary_result = None, None
        self.counts = {"instructions": 0, "summary_calls": 0, "word_reads": 0,
                       "word_writes": 0, "returned_byte_reads": 0,
                       "processed_byte_stores": 0, "private_havocs": 0}
        self.words = [self.initial_word(k) for k in item["argument_offsets"]]
        domain = [z.BitVecSort(64,ctx)]*len(self.words)
        result_sort = z.BoolSort(ctx) if item["type"] == "bool" else z.BitVecSort(64,ctx)
        self.return_function = z.Function(item["callee"]+"_summary_return", *domain,result_sort)
        self.abort_function = z.Function(item["callee"]+"_summary_abort", *domain,z.BoolSort(ctx))
        self.source_abort = self.abort_function(*self.words)
        self.source_value = self.return_value(self.words)

    def bv(self, value):
        return self.z.BitVecVal(value % (1<<64),64,ctx=self.ctx)

    def offset(self, address):
        delta = self.z.simplify(address-self.base)
        return delta.as_signed_long() if self.z.is_bv_value(delta) else None

    def initial_byte(self, offset):
        return self.z.Select(self.memory0,self.base+self.bv(offset))

    def initial_word(self, offset):
        return self.z.Concat(*reversed([self.initial_byte(offset+i) for i in range(8)]))

    def allowed(self, offset):
        return offset is not None and -self.item["frame"]-8 <= offset and offset+8 <= 0

    def read8(self, address):
        self.t.check_time()
        self.counts["word_reads"] += 1
        require(self.counts["word_reads"] <= LIMITS["word_reads_per_capsule"], "call capsule word-read cap")
        offset = self.offset(address)
        if not self.allowed(offset):
            self.faults.append(self.z.BoolVal(True,ctx=self.ctx))
            return self.bv(0)
        values = [self.bytes.get(offset+i,self.initial_byte(offset+i)) for i in range(8)]
        self.counts["returned_byte_reads"] += 8
        return self.z.Concat(*reversed(values))

    def write8(self, address, word, guard=None):
        self.t.check_time()
        self.counts["word_writes"] += 1
        require(self.counts["word_writes"] <= LIMITS["word_writes_per_capsule"], "call capsule word-write cap")
        offset = self.offset(address)
        if not self.allowed(offset):
            self.faults.append(self.z.BoolVal(True,ctx=self.ctx))
            return
        z = self.z
        guard = z.BoolVal(True,ctx=self.ctx) if guard is None else guard
        for i in range(8):
            value = z.Extract(i*8+7,i*8,word)
            old = self.bytes.get(offset+i,self.initial_byte(offset+i))
            self.bytes[offset+i] = z.If(guard,value,old)
            self.observed = z.If(z.And(guard,self.observe == address+self.bv(i)),
                                 value,self.observed)
            self.counts["processed_byte_stores"] += 1

    def return_value(self, words):
        result = self.return_function(*words)
        return (self.z.If(result,self.bv(1),self.bv(0))
                if self.item["type"] == "bool" else result)

    def child_private(self):
        sp = self.initial[4]-self.bv(8)
        return self.z.And(self.z.UGE(self.observe,sp-self.bv(4096)),
                         self.z.ULT(self.observe,sp))

    def summary(self, pc, target):
        """This transformer is an explicit premise, not a proof of a callee body."""
        z, item, regs = self.z,self.item,self.registers
        require(self.counts["summary_calls"] == 0
                and target == LEAVES[item["callee"]][0], "exact one summary target")
        before_sp = regs[4]
        before_saved = {r: regs[r] for r in (3,5,12,13,14,15)}
        self.abi_faults.append(before_sp & self.bv(15) != self.bv(0))
        return_pc = self.code_base+self.bv(pc+5)
        regs[4] = before_sp-self.bv(8)
        self.write8(regs[4],return_pc)
        a,r = self.offset(regs[7]),self.offset(regs[6])
        n = len(self.words)
        require(a is not None and r is not None
                and -item["frame"] <= a and a+16*n <= 0
                and -item["frame"] <= r and r+8 <= 0
                and (a+16*n <= r or r+8 <= a), "summary call footprint invalid")
        self.call_arguments = [self.read8(regs[7]+self.bv(16*i)) for i in range(n)]
        self.abort = self.abort_function(*self.call_arguments)
        self.summary_result = self.return_value(self.call_arguments)
        # Child-private bytes are deliberately arbitrary, in either outcome.
        self.observed = z.If(self.child_private(),self.child_byte,self.observed)
        self.counts["private_havocs"] += 1
        self.write8(regs[6],self.summary_result,z.Not(self.abort))
        actual_return = self.read8(regs[4])
        self.abi_faults.append(actual_return != return_pc)
        self.abi_faults.append(regs[4] & self.bv(15) != self.bv(8))
        # A returning callee may destroy every SysV volatile register and flags.
        for register in (0,1,2,6,7,8,9,10,11):
            regs[register] = z.BitVec("summary_clobber_"+str(register),64,ctx=self.ctx)
        self.flags = {k:z.Bool("summary_clobber_"+k,ctx=self.ctx) for k in ("cf","zf")}
        regs[4] = before_sp
        self.abi_faults += [regs[k] != v for k,v in before_saved.items()]
        self.counts["summary_calls"] += 1

    def reference_byte(self):
        """Source-call relation with permitted private ABI effects made explicit."""
        z, item = self.z,self.item
        byte = z.Select(self.memory0,self.observe)

        def store(offset, word, guard):
            nonlocal byte
            for i in range(8):
                byte = z.If(z.And(guard,self.observe == self.base+self.bv(offset+i)),
                            z.Extract(8*i+7,8*i,word),byte)

        true = z.BoolVal(True,ctx=self.ctx)
        for i,word in enumerate(self.words):
            store(item["argument_table_offset"]+16*i,word,true)
        store(-item["frame"]-8,self.code_base+self.bv(item["call"]+5),true)
        byte = z.If(self.child_private(),self.child_byte,byte)
        store(item["result_table_offset"],self.source_value,z.Not(self.source_abort))
        store(item["destination_offset"],self.source_value,z.Not(self.source_abort))
        return byte

    def assumptions(self):
        z,bv,B,C,F = self.z,self.bv,self.base,self.code_base,self.item["frame"]
        return [
            z.UGE(B,bv(8192)), z.ULE(B,bv((1<<64)-33)), B & bv(15) == bv(0),
            C != 0, z.ULE(C,bv((1<<64)-1-35798)),
            z.Or(z.ULE(C+bv(35798),B-bv(F+4104)), z.ULE(B+bv(16),C)),
        ]

    def run(self):
        z, item, regs = self.z,self.item,self.registers
        pc = item["range"][0]
        for at,ins in item["decoded"].items():
            self.t.check_time()
            require(at == pc and self.counts["instructions"] < LIMITS["machine_steps_per_capsule"], "call capsule step/order cap")
            self.counts["instructions"] += 1
            op,args = ins.op,ins.args
            if op in ("load","lea"):
                dst,base,disp = args
                address = z.simplify(regs[base]+self.bv(disp))
                regs[dst] = address if op == "lea" else self.read8(address)
            elif op == "store":
                base,disp,src = args
                guard = None if self.abort is None else z.Not(self.abort)
                self.write8(z.simplify(regs[base]+self.bv(disp)),regs[src],guard)
            elif op == "call":
                require(at == item["call"] and ins.size == 5, "fixed CALL position")
                self.summary(at,args[0])
            else:
                raise ValueError("unreviewed call capsule operation")
            pc += ins.size
        require(pc == item["range"][1] and self.counts["summary_calls"] == 1,
                "call capsule complete prefix")
        destination = self.read8(self.base+self.bv(item["destination_offset"]))
        false = z.BoolVal(False,ctx=self.ctx)
        self.abi_faults += [regs[4] != self.initial[4],
                           *[regs[k] != self.initial[k] for k in (3,5,12,13,14,15)]]
        self.t.check_time()
        return {
            "coverage": z.Or(self.abort,z.Not(self.abort)),
            "memory_fault": z.Or(*self.faults,false),
            "abi_fault": z.Or(*self.abi_faults,false),
            "mismatch": z.Or(
                self.abort != self.source_abort,
                z.And(z.Not(self.abort),destination != self.source_value),
                z.And(self.abort,destination != self.initial_word(item["destination_offset"])),
                self.observed != self.reference_byte()),
            "return_continuation": self.code_base+self.bv(pc),
            "abort_continuation_reached": False,
            "symbolic_processed_instructions": self.counts["instructions"],
            "execution_prefix_on_abort": 2*len(self.words)+3,
            "execution_prefix_on_return": 2*len(self.words)+5,
        }
