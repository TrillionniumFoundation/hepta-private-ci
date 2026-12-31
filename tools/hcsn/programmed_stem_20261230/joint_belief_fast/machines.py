"""Instruction and lifetime choices for HIA's stock x86-64 machine-plan.v5."""
from pathlib import Path
from contextlib import contextmanager
import sys
import ctypes as ct
import json
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fastreader import Host, Model
from fastkernel import workspace, ROOT, ref, check, emit, expand, sha, Kernel

REGISTERS = ("rbx", "r12", "r13", "r14", "r15")


def allocate(block, registers=REGISTERS):
    # One weighted interval schedule per register. Intervals are inclusive.
    start = {p["name"]: 0 for p in block["params"] if p["type"] in ("u64", "usize", "bool")}
    for i, op in enumerate(block["ops"], 1):
        start.update({p["name"]: i for p in op["out"] if p["type"] in ("u64", "usize", "bool")})
    end = start.copy()
    uses = {name: 0 for name in start}
    term = block["term"]
    last = term.get("values", [])+term.get("args", [])+term.get("then", {}).get("args", [])
    last += term.get("else", {}).get("args", [])+[term.get("cond")]
    for i, op in enumerate(block["ops"]+[dict(args=last)], 1):
        for name in op["args"]:
            if name in end:
                end[name] = i
                uses[name] += 1
    count = len(block["ops"])+2
    assigned = {}
    for reg in registers:
        ends = [[] for _ in range(count)]
        for x, pos in end.items():
            if x not in assigned and uses[x]:
                ends[pos].append(x)
        best = [(0, ())]
        for pos in range(count):
            alternatives = [best[-1]]
            for x in ends[pos]:
                value, names = best[start[x]]
                alternatives.append((value+1+uses[x], names+(x,)))
            best.append(max(alternatives))
        for x in best[-1][1]:
            assigned[x] = reg
    return assigned


def plan(ir, mapped, cmov):
    order = []
    values = {}
    for f in ir.as_dict()["functions"]:
        name = f["name"]
        order.append(name)
        if mapped and name in ("still", "moving"):
            assignment = {}
            for b in f["blocks"]:
                assignment.update(allocate(b))
            values[name] = assignment
    return dict(schema="hepta.hia.agent.machine-plan.v5", core_sha256=ir.sha256, block_order={},
                function_order=order, scratch_registers=dict(r10="r10", r11="r11"),
                instruction_selection=dict(move_immediate="mov32_if_exact", alu_immediate="imm8_if_exact",
                                           scalar_select="cmov_scalar" if cmov else "branch"),
                value_registers=values, function_alignment=32)


def profile(unroll, bounded):
    source = emit(unroll)
    if not bounded:
        return source
    # Only still and moving have a proven u64 recurrence bound on this packet.
    i, j = source.index("fn still("), source.index("fn bank(")
    body = source[i:j].replace("int.mul.checked", "int.mul.wrap").replace("int.add.checked", "int.add.wrap")
    return source[:i]+body+source[j:]


class Planned(Kernel):
    def __init__(self, context, packet, mapped=True, cmov=True, bounded=False, unroll=8):
        path, asm, machine = context
        self.data = expand(packet)
        source = profile(unroll, bounded)
        ir = asm.assemble_program(source)
        t = time.perf_counter_ns()
        chosen = plan(ir, mapped, cmov)
        obj = machine.emit_program_machine(ir, machine_plan=chosen, foreign_buffer_exports=(("bank", 4096),))
        dst = path / f"planned{mapped}{cmov}{bounded}{unroll}.so"
        machine.compile_program_machine(obj, program=ir, output=dst, linker="ld", machine_plan=chosen)
        self.lib = ct.CDLL(str(dst))
        self.entry = self.lib.bank
        self.entry.argtypes = [ct.c_void_p, ct.c_size_t]*3
        self.entry.restype = ct.c_uint64
        self.setup_ns = time.perf_counter_ns()-t
        self.receipt = dict(source=sha(source.encode()), ir=ir.sha256, obj=sha(obj.object_bytes),
                            object_bytes=len(obj.object_bytes), elf=sha(dst.read_bytes()),
                            plan=sha(json.dumps(chosen, sort_keys=True, separators=(",", ":")).encode()),
                            assigned={k:len(v) for k,v in chosen["value_registers"].items()},
                            frames=dict(obj.function_frames))


class NumpyHost:
    """No C host build. Legacy projection, same ABI and HIA object."""
    def __init__(self, cells):
        self.cells = cells

    def features(self, x):
        return ref.features(self.cells, x)

    def pack(self, x, h):
        return ref.package(x, h)

    def dispatch(self, unit, p):
        return unit.run(p)


@contextmanager
def reader(packet, *, projection="fast", bounded=False):
    """Default to a fully checked HIA machine-plan.v5 and a shared CPU projection."""
    check(projection in ("fast", "numpy") and type(bounded) is bool)
    expand(packet)
    with workspace() as context:
        cells = ref.load()
        backend = Planned(context, packet, bounded=bounded)
        host = Host(context, cells) if projection == "fast" else NumpyHost(cells)
        model = Model(host, backend, packet)
        valid = True

        def run(symbols):
            check(valid, "closed")
            return model(symbols)
        try:
            yield run
        finally:
            valid = False
