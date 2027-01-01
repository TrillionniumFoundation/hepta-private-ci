"""Explicit direct x86-64 address folding, fused branches and optional tables."""
from collections import Counter
from hashlib import sha256

from .hia_program_native import _prologue, MAX_TEXT_BYTES
from .hia_leaf_facts import LOANS, MEMORY, need
from .hia_leaf_registers import Compact, parallel_moves, term_args
from .hia_leaf_indexed import indexed, address_table
from .hia_leaf_table import transition


COND = {"lt": ("b", "ae"), "le": ("be", "a"), "eq": ("e", "ne"),
        "ne": ("ne", "e"), "gt": ("a", "be"), "ge": ("ae", "b")}


def uses(block):
    items = Counter(x for op in block["ops"] for x in op["args"])
    items.update(term_args(block["term"]))
    return items


def scale_folds(leaf, block, counts):
    # Use an unscaled register only if every single use is as the index
    # of a proved memory operation. x86 effective addresses wrap at 64 bits.
    sites = Counter()
    for op in block["ops"]:
        if op["op"] in MEMORY and id(op) in leaf.omit:
            base, index = op["args"][:2]
            if all(type(leaf.locations[x, 0]) is str for x in (base, index)):
                sites[index] += 1
    result = {}
    for op in block["ops"]:
        if op["op"] != "int.mul.wrap" or op["out"][0]["type"] != "usize":
            continue
        dst = op["out"][0]["name"]
        rhs = leaf.locations[op["args"][1], 0]
        if sites[dst] and counts[dst] == sites[dst] and type(rhs) is tuple and rhs[1] in (2, 4, 8):
            result[dst] = rhs[1]
    return result


def increments(leaf, ops, counts):
    # Require strict adjacency modulo immutable scalar constants. Both
    # bounds are already proved, so no intervening observable trap exists.
    work = [op for op in ops if op["op"] != "const"]
    replace, remove = {}, set()
    for load, add, store in zip(work, work[1:], work[2:]):
        if [x["op"] for x in (load, add, store)] != [
                "buffer.load.u64.le", "int.add.wrap", "buffer.store.u64.le"]:
            continue
        previous, total = (x["out"][0]["name"] for x in (load, add))
        value = leaf.locations[add["args"][1], 0]
        if (counts[previous] != 1 or counts[total] != 1 or add["args"][0] != previous or
                store["args"] != [*load["args"], total] or type(value) is not tuple or
                not 1 <= value[1] <= 127 or not all(id(x) in leaf.omit for x in (load, store)) or
                not all(type(leaf.locations[x, 0]) is str for x in load["args"])):
            continue
        replace[id(load)] = value[1]
        remove.update((id(add), id(store)))
    return replace, remove


class Flow(Compact):
    def __init__(self, parent, fn, index):
        super().__init__(parent, fn, index)
        self.use_tables = False
        self.tables = []
        self.stubs = []
        self.stats = Counter()

    def moves(self, edge):
        pairs = []
        for p, arg in zip(self.blocks[edge["target"]]["params"], edge["args"], strict=True):
            for word in range(2 if p["type"] in LOANS else 1):
                pairs.append((self.locations[p["name"], word], self.locations[arg, word]))
        return parallel_moves(pairs)

    def copy_arguments(self, moves):
        for dst, src in moves:
            self.move(dst, src)
            self.edge_moves += 1

    def transfer(self, moves, target, following):
        self.copy_arguments(moves)
        if target != following:
            self.c.jmp(self.block_label(target))
        else:
            self.stats["fallthrough"] += 1

    def branch(self, term, conditions, following):
        yes, no = term["then"], term["else"]
        first, second = self.moves(yes), self.moves(no)
        # Make at most one out-of-line edge stub. The condition is
        # inverted precisely when branching to the original false path.
        if no["target"] == following or (yes["target"] != following and second and not first):
            yes, no, first, second = no, yes, second, first
            conditions = conditions[::-1]
        target = self.block_label(no["target"])
        if second:
            target = self.label("copy")
            self.stubs.append((target, second, no["target"]))
        self.c.jcc(conditions[1], target)
        self.transfer(first, yes["target"], following)

    def fast_diamond(self, block):
        if not self.use_tables or len(self.tables) >= 4:
            return
        item = transition(self, block)
        if item is None:
            return
        slow, table = self.label("slow"), self.label("table")
        self.c.alu_imm("cmp", item.state, 4)
        self.c.jcc("ae", slow)
        src, index = [self.locations[x, 0] for x in block["ops"][0]["args"]]
        indexed(self.c, "read8", "rax", src, index)
        # Form the byte row address independently of the previous carry.
        # Only the final load needs the incoming state.
        address_table(self.c, table)
        indexed(self.c, "address", "rcx", "r11", "rax", 8)
        indexed(self.c, "read16", "rdx", "rcx", item.state, 2)
        self.c.mov_rr(item.low, "rdx")
        self.c.alu_imm("and", item.low, 255)
        self.c.shift_imm("shr", "rdx", 8)
        self.c.mov_rr(item.high, "rdx")
        self.c.jmp(self.block_label(item.join))
        self.c.label(slow)
        self.tables.append((table, item.raw))
        self.stats["table_rows"] += len(item.raw)//2

    def unroll(self, header):
        """Batch eight ordered iterations of an identity-carried byte loop."""
        test, ops = header["term"], header["ops"]
        if (test["op"] != "branch" or "r10" in self.locations.values() or
                [op["op"] for op in ops] != ["buffer.len", "compare.lt"]):
            return
        length, cond = (op["out"][0]["name"] for op in ops)
        source = ops[0]["args"][0]
        index, end = ops[1]["args"]
        params = [p["name"] for p in header["params"]]
        if (end != length or test["cond"] != cond or index not in params or
                test["then"]["args"] != params or self.moves(test["then"])):
            return
        loop = self.blocks[test["then"]["target"]]
        tail, work = loop["term"], loop["ops"]
        if (tail["op"] != "jump" or tail["target"] != header["id"] or self.moves(tail)
                or not 2 <= len(work) <= 24):
            return
        back = [p["name"] for p in loop["params"]]
        at = back[params.index(index)]
        step = work[-1]
        if (step["op"] != "int.add.checked" or step["args"][0] != at or
                self.locations[step["args"][1], 0] != ("imm", 1) or
                self.omit.get(id(step)) != "no-carry"):
            return
        back[params.index(index)] = step["out"][0]["name"]
        if tail["args"] != back:
            return
        idx, limit = self.locations[index, 0], self.locations[source, 1]
        if not all(type(x) is str for x in (idx, limit)):
            return
        # Every use of the induction variable except the final increment
        # must be a proved, directly indexed byte access. All other effects
        # and any checks still run in program order on every iteration.
        found = False
        for op in work[:-1]:
            if at not in op["args"]:
                continue
            if (MEMORY.get(op["op"]) != 1 or op["args"][1] != at or id(op) not in self.omit
                    or type(self.locations[op["args"][0], 0]) is not str):
                return
            found = True
        if not found:
            return
        c = self.c
        slow, bulk = self.label("scalar"), self.label("bulk")
        c.mov_rr("r10", limit)
        c.alu_imm("cmp", "r10", 8)
        c.jcc("b", slow)
        c.alu_imm("sub", "r10", 7)
        c.cmp(idx, "r10")
        c.jcc("ae", slow)
        c.label(bulk)
        for lane in range(8):
            self.body(loop, at, lane)
        c.alu_imm("add", idx, 8)
        c.cmp(idx, "r10")
        c.jcc("b", bulk)
        c.label(slow)
        self.stats["unrolled_loops"] += 1

    def body(self, block, induction=None, lane=0):
        self.fast_diamond(block)
        ops, term, counts = block["ops"], block["term"], uses(block)
        scales = scale_folds(self, block, counts)
        updates, removed = increments(self, ops, counts)
        if induction is not None:
            removed.add(id(ops[-1]))
        compare, length = None, None
        if term["op"] == "branch" and ops and ops[-1]["op"].startswith("compare."):
            cond = term["cond"]
            if counts[cond] == 1 and ops[-1]["out"][0]["name"] == cond:
                compare = ops[-1]
                removed.add(id(compare))
                if len(ops) >= 2 and ops[-2]["op"] == "buffer.len":
                    name = ops[-2]["out"][0]["name"]
                    if counts[name] == 1 and name in compare["args"]:
                        length = name
                        removed.add(id(ops[-2]))
        for op in ops:
            if id(op) in removed:
                continue
            kind, args = op["op"], op["args"]
            if kind == "int.mul.wrap" and op["out"][0]["name"] in scales:
                self.move(self.locations[op["out"][0]["name"], 0], self.locations[args[0], 0])
                self.stats["scaled_offsets"] += 1
                continue
            if kind in MEMORY and id(op) in self.omit:
                base, index = [self.locations[x, 0] for x in args[:2]]
                if type(base) is str and type(index) is str:
                    width = "8" if MEMORY[kind] == 1 else "64"
                    scale = scales.get(args[1], 1)
                    displacement = lane if args[1] == induction else 0
                    if id(op) in updates:
                        indexed(self.c, "add64", updates[id(op)], base, index, scale)
                        self.stats["memory_adds"] += 1
                    elif op["out"]:
                        dst = self.locations[op["out"][0]["name"], 0]
                        reg = dst if type(dst) is str else "rax"
                        indexed(self.c, "read"+width, reg, base, index, scale, displacement)
                        self.move(dst, reg)
                    else:
                        src = self.operand(self.locations[args[2], 0], "rax")
                        indexed(self.c, "write"+width, src, base, index, scale, displacement)
                    self.stats["indexed"] += 1
                    continue
            self.operation(op)
        if compare:
            values = [self.locations[ops[-2]["args"][0], 1] if x == length else self.locations[x, 0]
                      for x in compare["args"]]
            left = self.operand(values[0], "rax")
            right = values[1]
            if type(right) is tuple and 0 <= right[1] < 1 << 31:
                self.c.alu_imm("cmp", left, right[1])
            else:
                self.c.cmp(left, self.operand(right, "rcx"))
            self.stats["fused_comparisons"] += 1
            return COND[compare["op"].split(".")[1]]
        if term["op"] == "branch":
            value = self.operand(self.locations[term["cond"], 0], "rax")
            self.c.test(value, value)
            return ("ne", "e")
        return None

    def jump(self, term, following, seen):
        # Duplicate a small already emitted header at a backedge. Replay
        # both the incoming parallel copy and the branch's outgoing copies.
        # The original header remains in place for all other predecessors.
        header = self.blocks[term["target"]]
        ops = header["ops"]
        if (header["id"] in seen and header["term"]["op"] == "branch" and
                1 <= len(ops) <= 2 and ops[-1]["op"].startswith("compare.") and
                (len(ops) == 1 or ops[0]["op"] == "buffer.len")):
            self.copy_arguments(self.moves(term))
            self.stats["repeated_headers"] += 1
            self.branch(header["term"], self.body(header), following)
        else:
            self.transfer(self.moves(term), term["target"], following)

    def render(self):
        c, begin = self.c, self.c.offset
        _prologue(c, self.frame)
        for reg, slot in self.saved_registers.items():
            c.store("rbp", slot, reg)
        c.store("rbp", -8, "rsi")
        n = 0
        for p in self.fn["params"]:
            for word in range(2 if p["type"] in LOANS else 1):
                c.load("rax", "rdi", n*8)
                self.store(p["name"], word=word)
                n += 1
        blocks = self.fn["blocks"]
        self.transfer([], self.fn["entry"], blocks[0]["id"])
        seen = set()
        for i, b in enumerate(blocks):
            following = blocks[i+1]["id"] if i+1 < len(blocks) else None
            c.label(self.block_label(b["id"]))
            term = b["term"]
            self.unroll(b)
            conditions = self.body(b)
            if term["op"] == "jump":
                self.jump(term, following, seen)
            elif term["op"] == "branch":
                self.branch(term, conditions, following)
            elif term["op"] == "ret":
                c.load("r10", "rbp", -8)
                self.load(term["values"][0])
                c.store("r10", 0, "rax")
                for reg, slot in self.saved_registers.items():
                    c.load(reg, "rbp", slot)
                c.leave()
                c.ret()
            else:
                need(term["op"] == "trap", "leaf terminator")
                c.jmp(self.trap)
            need(c.offset <= MAX_TEXT_BYTES, "flow text budget")
            seen.add(b["id"])
        for label, moves, target in self.stubs:
            c.label(label)
            self.transfer(moves, target, None)
        c.label(self.trap)
        c.call("abort")
        c.ud2()
        self.parent.symbols.append({"name": self.parent.function_symbol(self.fn["name"]),
                                    "offset": begin, "size": c.offset-begin, "global": False})
        self.parent.frames.append((self.fn["name"], self.frame))

    def emit_tables(self):
        rows = []
        for label, raw in self.tables:
            self.c.align(64)
            self.c.label(label)
            need(len(raw) == 2048, "bounded table")
            rows.append(dict(offset=self.c.offset, bytes=len(raw), sha256=sha256(raw).hexdigest()))
            self.c.emit(raw)
        return rows
