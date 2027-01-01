"""Register allocation and verified parallel copies for block-local leaf SSA."""
from .hia_leaf_facts import LOANS, MAXIMUM, MEMORY, need, successors
from .hia_program_native import _Function, MAX_FRAME_BYTES


# rdi receives the input pointer. r10 is the return pointer. rax, rcx,
# rdx and r11 remain the canonical lowering's arithmetic scratch set.
PRESERVED = ("rbx", "r12", "r13", "r14", "r15")
REGISTERS = PRESERVED + ("r8", "r9", "rsi")
OPS = set(MEMORY) | {
    "const", "buffer.len", "int.cast", "select",
    "bit.and", "bit.or", "bit.xor", "bit.not", "bool.not", "bool.and", "bool.or",
    "compare.eq", "compare.ne", "compare.lt", "compare.le", "compare.gt", "compare.ge",
    "int.add.wrap", "int.sub.wrap", "int.mul.wrap", "int.add.checked", "int.sub.checked",
    "int.mul.checked", "int.shl.checked", "int.shr.checked",
}


def term_args(term):
    if term["op"] == "ret":
        return term["values"]
    args = [arg for _, edge in successors(term) for arg in edge["args"]]
    return args + ([term["cond"]] if term["op"] == "branch" else [])


def validate(fn):
    need(len(fn["blocks"]) <= 128 and fn["returns"] == ["u32"], "bounded leaf returning u32")
    names = set()
    for block in fn["blocks"]:
        need(len(block["params"]) <= 32 and len(block["ops"]) <= 512, "block budget")
        local = set()
        for p in block["params"]:
            need(p["type"] in LOANS or p["type"] in MAXIMUM, "unsigned scalar or borrowed input")
            local.add(p["name"])
        for op in block["ops"]:
            need(op["op"] in OPS and len(op["out"]) <= 1 and set(op["args"]) <= local,
                 "block-local call-free operation")
            for p in op["out"]:
                need(p["type"] in MAXIMUM and p["name"] not in local, "fresh scalar result")
                local.add(p["name"])
        need(set(term_args(block["term"])) <= local and not local.intersection(names), "block-local SSA")
        names.update(local)


def slot(index, extra=()):
    pool = REGISTERS + extra
    if index < len(pool):
        return pool[index]
    # Saved output pointer and five possible callee saves are reserved.
    return -8*(2 + len(PRESERVED) + index-len(pool))


def allocate(fn, compact=False):
    """Give parameters stable positional homes, reuse slots at the last use."""
    locations = {}
    for block in fn["blocks"]:
        # rdi is live through the parameter loads. r10 is needed by
        # the epilogue. Neither is touched by the accepted leaf operations.
        extra = ("rdi", "r10") if (compact and block["id"] != fn["entry"] and
                                      block["term"]["op"] != "ret") else ()
        last = {a: i for i, op in enumerate(block["ops"]) for a in op["args"]}
        last.update({a: len(block["ops"]) for a in term_args(block["term"])})
        live = {}
        for p in block["params"]:
            for word in range(2 if p["type"] in LOANS else 1):
                place = slot(len(live), extra)
                locations[p["name"], word] = place
                live[place] = last.get(p["name"], -1)
        for i, op in enumerate(block["ops"]):
            if not op["out"]:
                continue
            name = op["out"][0]["name"]
            if op["op"] == "const":
                locations[name, 0] = ("imm", int(op["attrs"]["value"]))
                continue
            # All operands are read to scratch before a scalar result is stored.
            live = {k: v for k, v in live.items() if v > i}
            place = next(slot(j, extra) for j in range(len(live)+1) if slot(j, extra) not in live)
            locations[name, 0] = place
            live[place] = last.get(name, i)
    return locations


def verify_allocation(fn, locations):
    """Replay SSA accesses symbolically. Dead writes must preserve live data."""
    for block in fn["blocks"]:
        pool = REGISTERS
        if block["id"] != fn["entry"] and block["term"]["op"] != "ret":
            pool += ("rdi", "r10")
        contents, widths = {}, {}

        def read(args):
            for name in args:
                for word in range(widths[name]):
                    atom = (name, word)
                    need(contents.get(locations[atom]) == atom, "live range collision")

        def assign(p, immediate=None):
            name = p["name"]
            widths[name] = 2 if p["type"] in LOANS else 1
            for word in range(widths[name]):
                atom = (name, word)
                place = locations[atom]
                if immediate is not None:
                    need(place == ("imm", immediate), "literal rematerialization")
                    # Distinct SSA constants with the same value may share it.
                    continue
                need(place in pool or (type(place) is int and place % 8 == 0 and
                     -MAX_FRAME_BYTES <= place <= slot(len(REGISTERS))), "reserved register or spill")
                contents[place] = atom

        for p in block["params"]:
            assign(p)
        read(p["name"] for p in block["params"])
        literals = set()
        for op in block["ops"]:
            read(a for a in op["args"] if a not in literals)
            if op["op"] == "const":
                literals.add(op["out"][0]["name"])
                assign(op["out"][0], int(op["attrs"]["value"]))
            elif op["out"]:
                assign(op["out"][0])
        read(a for a in term_args(block["term"]) if a not in literals)


def parallel_moves(pairs):
    """Sequentialize simultaneous copies, breaking cycles in reserved r11."""
    pending = {dst: src for dst, src in pairs if src != dst}
    result = []
    while pending:
        sources = set(pending.values())
        free = next((dst for dst in pending if dst not in sources), None)
        if free is None:
            victim = next(iter(pending))
            result.append(("r11", victim))
            pending = {d: "r11" if s == victim else s for d, s in pending.items()}
        else:
            result.append((free, pending.pop(free)))
    state = {}
    for dst, src in result:
        state[dst] = state.get(src, src)
    need(all(state.get(dst, dst) == src for dst, src in pairs), "edge copy schedule")
    return result


class Leaf(_Function):
    compact = False

    def __init__(self, parent, fn, index):
        super().__init__(parent, fn, index)
        self.locations = allocate(fn, self.compact)
        verify_allocation(fn, self.locations)
        used = set(self.locations.values())
        self.saved_registers = {r: -8*(i+2) for i, r in enumerate(PRESERVED) if r in used}
        self.frame = (max([8, *(-n for n in used if type(n) is int),
                           *(-n for n in self.saved_registers.values())]) + 15) & -16
        need(self.frame <= MAX_FRAME_BYTES, "bounded leaf frame")
        self.scalar_select = "cmov_scalar"
        self.omit = {}
        self.edge_moves = 0

    def move(self, dst, src):
        if dst == src:
            return
        if type(dst) is int:
            if type(src) is not str:
                self.move("rax", src)
                src = "rax"
            self.c.store("rbp", dst, src)
        elif type(src) is int:
            self.c.load(dst, "rbp", src)
        elif type(src) is tuple:
            self.c.mov_imm(dst, src[1])
        else:
            self.c.mov_rr(dst, src)

    def load(self, name, reg="rax", word=0):
        self.move(reg, self.locations[name, word])

    def store(self, name, reg="rax", word=0):
        self.move(self.locations[name, word], reg)

    def edge(self, target, arguments):
        pairs = []
        for p, arg in zip(self.blocks[target]["params"], arguments, strict=True):
            for i in range(2 if p["type"] in LOANS else 1):
                pairs.append((self.locations[p["name"], i], self.locations[arg, i]))
        for dst, src in parallel_moves(pairs):
            self.move(dst, src)
            self.edge_moves += 1
        self.c.jmp(self.block_label(target))

    def operation(self, ins):
        op, args = ins["op"], ins["args"]
        if op == "const":
            return  # Immediate at each use. No frame slot or register is modified.
        reason = self.omit.get(id(ins))
        if reason is None:
            return super().operation(ins)
        self.load(args[0])
        self.load(args[1], "rcx")
        self.c.add("rax", "rcx")
        if op == "int.add.checked":
            need(reason == "no-carry" and self.types[args[0]] == "usize", "proved increment")
            self.store(ins["out"][0]["name"])
            return
        need(op in MEMORY and reason in ("known-length", "prior-range"), "proved access")
        if ins["out"]:
            access = self.c.load if MEMORY[op] == 8 else self.c.load_u8
            access("rax", "rax")
            self.store(ins["out"][0]["name"])
        else:
            self.load(args[2], "rcx")
            access = self.c.store if MEMORY[op] == 8 else self.c.store_u8
            access("rax", 0, "rcx")


class Compact(Leaf):
    """Use register operands directly, with immediates only when exact."""
    compact = True

    def operand(self, place, scratch):
        if type(place) is str:
            return place
        self.move(scratch, place)
        return scratch

    def binary(self, action, dst, left, right):
        # Writing dst is legal only after preserving a distinct right input.
        reg = dst if type(dst) is str and dst != right else "rax"
        self.move(reg, left)
        if type(right) is tuple and action != "imul" and 0 <= right[1] < 1 << 31:
            self.c.alu_imm(action, reg, right[1])
        elif type(right) is tuple and action == "imul" and right[1] and right[1].bit_count() == 1:
            self.c.shift_imm("shl", reg, right[1].bit_length()-1)
        else:
            op = {"and": "and_", "or": "or_"}.get(action, action)
            getattr(self.c, op)(reg, self.operand(right, "rcx"))
        self.move(dst, reg)

    def operation(self, ins):
        kind = ins["op"]
        args = ins["args"]
        out = ins["out"]
        dst = self.locations[out[0]["name"], 0] if out else None
        reg = dst if type(dst) is str else "rax"
        src = [self.locations[a, 0] for a in args]
        reason = self.omit.get(id(ins))
        if kind == "buffer.len":
            self.move(dst, self.locations[args[0], 1])
        elif kind == "int.cast" and MAXIMUM[self.types[args[0]]] <= MAXIMUM[out[0]["type"]]:
            self.move(dst, src[0])  # unsigned widening or identity
        elif kind.startswith("compare."):
            a = self.operand(src[0], "rax")
            b = src[1]
            if type(b) is tuple and 0 <= b[1] < 1 << 31:
                self.c.alu_imm("cmp", a, b[1])
            else:
                self.c.cmp(a, self.operand(b, "rcx"))
            cond = {"lt": "b", "le": "be", "eq": "e", "ne": "ne", "gt": "a", "ge": "ae"}
            self.c.setcc(cond[kind.split(".")[1]], reg)
            self.move(dst, reg)
        elif kind == "select":
            cond, yes, no = src
            test = self.operand(cond, "rax")
            self.c.test(test, test)
            # MOV and the register-only CMOV preserve the original flags.
            if yes == reg:
                self.c.cmov("e", reg, self.operand(no, "rcx"))
            else:
                self.move(reg, no)
                self.c.cmov("ne", reg, self.operand(yes, "rcx"))
            self.move(dst, reg)
        elif kind in ("bool.or", "bool.and", "bit.or", "bit.and", "bit.xor"):
            # Operations on zero-extended operands retain the same bit width.
            self.binary(kind.split(".")[1], dst, *src)
        elif ((kind in ("int.add.wrap", "int.sub.wrap", "int.mul.wrap")
               and self.types[args[0]] in ("u64", "usize")) or
              (kind == "int.add.checked" and self.types[args[0]] == "usize" and reason == "no-carry")):
            self.binary("imul" if kind == "int.mul.wrap" else kind.split(".")[1], dst, *src)
        elif kind in MEMORY and reason in ("known-length", "prior-range"):
            self.move("rax", src[0])
            self.c.add("rax", self.operand(src[1], "rcx"))
            if out:
                load = self.c.load if MEMORY[kind] == 8 else self.c.load_u8
                load(reg, "rax")
                self.move(dst, reg)
            else:
                store = self.c.store if MEMORY[kind] == 8 else self.c.store_u8
                store("rax", 0, self.operand(src[2], "rcx"))
        else:
            super().operation(ins)
