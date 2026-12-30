"""Prepare exact positive and adversarial ELF subjects; execute none of them."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys


ORIGINAL_BUNDLES = {
    "mul": "eab24a63862d24f0744008af7cca7d1f66a88d88edec35c164239ac01661619f",
    "boundary": "25bcf597e42bd43b86093bf101e214f79891d946000a34f61e046867acc32a0c",
}
ORIGINAL_CORES = {
    "mul": "50ab338fb091eb263d9c6dc5c2a080590aa340c553ab32b8b1929555f72b5115",
    "boundary": "9688a06782b24ec36383b10c91e9514825acffe5026c59f721ab50e984a7f9c0",
}


def instruction(op, args, name, typ="u64", **attrs):
    return {"op": op, "args": args, "out": [{"name": name, "type": typ}], "attrs": attrs}


def document(ops, result, *, params=("x", "count"), typ="u64", returned="u64", effects=("trap",)):
    parameters = [{"name": name, "type": typ} for name in params]
    return {"schema": "hepta.hia.program.v8", "module": "shr_research_fixture",
            "functions": [{"name": "calculate", "params": parameters, "returns": [returned],
                           "effects": list(effects), "entry": "entry",
                           "blocks": [{"id": "entry", "params": parameters, "ops": ops,
                                       "term": {"op": "ret", "values": [result]}}]}]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.checkout.resolve()))
    from hepta.hia_machine_x64 import Code
    from hepta.hia_machine_elf import write_elf_object
    from hepta.hia_program import verify_program
    from hepta.hia_program_native import emit_program_machine, compile_program_machine
    from hepta.hia_safe_core_elf import _ELF
    from hepta.hia_safe_core_x64 import decode

    args.output.mkdir(parents=True, exist_ok=False)
    cases = []

    def retain(name, core, obj, final, expected, *, profile=4, timeout=15000):
        target = args.output / name
        target.mkdir()
        raw = json.dumps(core, sort_keys=True, separators=(",", ":")).encode()
        for filename, data in (("core.json", raw), ("native.o", obj), ("native.so", final)):
            (target / filename).write_bytes(data)
        cases.append({"name": name, "expected": expected, "profile_version": profile,
                      "timeout_ms": timeout, "core_input_sha256": sha256(raw).hexdigest(),
                      "canonical_core_sha256": verify_program(core).sha256,
                      "object_sha256": sha256(obj).hexdigest(), "final_sha256": sha256(final).hexdigest()})

    def mutate_pair(obj, final, offset, replacement):
        result = []
        for data, kind in ((obj, 1), (final, 3)):
            at = _ELF(data, kind).section(".text")["offset"] + offset
            changed = bytearray(data)
            changed[at:at + len(replacement)] = replacement
            result.append(bytes(changed))
        return result

    def custom(code, name):
        code.ret()
        code.call("abort")
        code.emit(b"\x0f\x0b")
        wrapper = code.offset
        code.push("rbp")
        code.mov_rr("rbp", "rsp")
        code.call("__hia_native_fn_0")
        code.leave()
        code.ret()
        text, relocations = code.finalize()
        symbols = [{"name": "__hia_native_fn_0", "offset": 0, "size": wrapper, "global": False},
                   {"name": "calculate", "offset": wrapper, "size": len(text) - wrapper, "global": True}]
        obj = write_elf_object(text, symbols, relocations)
        directory = args.output / ("build_" + name)
        directory.mkdir()
        object_path, final_path = directory / "native.o", directory / "native.so"
        object_path.write_bytes(obj)
        result = subprocess.run(["ld", "-m", "elf_x86_64", "-shared", "-z", "defs",
            "-z", "noexecstack", "-z", "relro", "-z", "now", "--hash-style=both",
            "--build-id=none", str(object_path), "-lc", "-o", str(final_path)],
            capture_output=True, text=True, timeout=30)
        (directory / "link.stdout.txt").write_text(result.stdout)
        (directory / "link.stderr.txt").write_text(result.stderr)
        if result.returncode:
            raise RuntimeError(result.stderr)
        return obj, final_path.read_bytes()

    shift = document([instruction("int.shr.checked", ["x", "count"], "answer")], "answer")
    checked = verify_program(shift)
    image = emit_program_machine(checked)
    path = args.output / "dynamic-shr.so"
    compile_program_machine(image, program=checked, output=path, linker="ld")
    final = path.read_bytes()
    retain("dynamic_shr", shift, image.object_bytes, final, "proved")
    retain("legacy_v1_rejects_shr", shift, image.object_bytes, final, "unsupported", profile=1)
    retain("legacy_v2_rejects_shr", shift, image.object_bytes, final, "unsupported", profile=2)
    narrow = document([instruction("int.shr.checked", ["x", "count"], "answer", "u32")],
                      "answer", typ="u32", returned="u32")
    retain("research_rejects_u32_shr", narrow, image.object_bytes, final, "unsupported")
    division = document([instruction("int.div.checked", ["x", "count"], "answer")], "answer")
    retain("research_rejects_div", division, image.object_bytes, final, "unsupported")
    decoded = decode(image.text_bytes, u64_checked_shr_forms=True)
    shifts = [at for at, op in decoded.items() if op.op == "shr_cl"]
    if len(shifts) != 1 or image.text_bytes[shifts[0]:shifts[0] + 3] != bytes.fromhex("48 d3 e8"):
        raise ValueError("dynamic-shift fixture instruction identity changed")
    guards = [at for at, op in decoded.items() if at < shifts[0] and op.op == "jcc" and op.args[0] == 3]
    if len(guards) != 1 or decoded[guards[0]].size != 6:
        raise ValueError("dynamic-shift guard identity changed")
    obj, bad = mutate_pair(image.object_bytes, final, guards[0], b"\x90" * 6)
    retain("deleted_count_guard", shift, obj, bad, "refuted")
    obj, bad = mutate_pair(image.object_bytes, final, shifts[0], bytes.fromhex("48 d3 f8"))
    retain("arithmetic_shift_opcode", shift, obj, bad, "unsupported")

    for flag, comparison, bound, condition in (("zf", "ne", 0, "ne"), ("cf", "lt", 1, "b")):
        core = document([instruction("const", [], "bound", value=bound),
                         instruction("compare." + comparison, ["x", "bound"], "answer", "bool")],
                        "answer", params=("x",), returned="bool", effects=())
        for clobber in (False, True):
            code = Code()
            code.mov_imm("rax", 0)
            code.mov_imm("rcx", 0)
            code.mov_imm("rdx", bound)
            code.cmp("rdi", "rdx")
            code.shift_cl("shr", "rax")
            if clobber:
                code.test("rax", "rax")
            code.setcc(condition, "rax")
            name = "zero_count_" + flag + ("_clobbered" if clobber else "_preserved")
            obj, final = custom(code, name)
            retain(name, core, obj, final, "refuted" if clobber else "proved")

    for count, extra in ((1, False), (63, False), (1, True)):
        carry = document([instruction("const", [], "shift", value=count - 1),
                          instruction("int.shr.checked", ["x", "shift"], "shifted"),
                          instruction("const", [], "one", value=1),
                          instruction("bit.and", ["shifted", "one"], "answer")],
                         "answer", params=("x",))
        code = Code()
        code.mov_rr("rax", "rdi")
        code.mov_imm("rcx", count)
        code.shift_cl("shr", "rax")
        if extra:
            code.shift_imm("shr", "rax", 1)
        code.setcc("b", "rax")
        name = "carry_wrong_last_bit" if extra else "carry_count_" + str(count)
        obj, final = custom(code, name)
        retain(name, carry, obj, final, "refuted" if extra else "proved")

    alias = document([instruction("const", [], "mask", value=63),
                      instruction("bit.and", ["x", "mask"], "count"),
                      instruction("int.shr.checked", ["x", "count"], "answer")],
                     "answer", params=("x",))
    for late in (False, True):
        code = Code()
        code.mov_rr("rcx", "rdi")
        if late:
            code.mov_rr("rax", "rcx")
        code.shift_cl("shr", "rcx")
        if late:
            code.shift_cl("shr", "rax")
        else:
            code.mov_rr("rax", "rcx")
        name = "rcx_alias_late_count" if late else "rcx_alias_old_count"
        obj, final = custom(code, name)
        retain(name, alias, obj, final, "refuted" if late else "proved")

    for module in ("mul", "boundary"):
        origin = args.inputs / module
        raw_bundle = (origin / "BUNDLE.json").read_bytes()
        if sha256(raw_bundle).hexdigest() != ORIGINAL_BUNDLES[module]:
            raise ValueError("original bundle identity mismatch: " + module)
        bundle = json.loads(raw_bundle)
        for filename, expected in bundle["files"].items():
            if sha256((origin / filename).read_bytes()).hexdigest() != expected:
                raise ValueError("frozen original bundle mismatch: " + module + "/" + filename)
        core = json.loads((origin / "canonical.core.json").read_text())
        if verify_program(core).sha256 != ORIGINAL_CORES[module]:
            raise ValueError("original canonical Core identity mismatch: " + module)
        retain("frozen_" + module, core, (origin / "native.o").read_bytes(),
               (origin / "native.so").read_bytes(), "proved", timeout=60000)
    (args.output / "CASES.json").write_text(json.dumps(cases, indent=2) + "\n")
    print(json.dumps({"prepared_cases": len(cases), "native_candidate_calls": 0}))


if __name__ == "__main__":
    main()
