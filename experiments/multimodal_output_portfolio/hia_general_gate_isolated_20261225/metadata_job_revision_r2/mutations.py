"""Mutate retained object AND linked bytes; never call these mutant images."""
from hashlib import sha256
from hepta.hia_safe_core_elf import _ELF, bind_final_artifact
from hepta.hia_safe_core_x64 import decode

def mutate(kind, obj, final, symbol):
    binding = bind_final_artifact(obj, final, symbol)
    text = binding["text"]
    instructions = decode(text, constant_shr32_forms=True)
    if kind == "mul_to_add":
        matches = [(pc, ins) for pc, ins in instructions.items()
                   if ins.op == "imul" and ins.args == (0, 1)]
        if len(matches) != 1:
            raise ValueError("expected exactly one multiplication instruction")
        pc, ins = matches[0]
        old, new = bytes.fromhex("480fafc1"), bytes.fromhex("4801c890")
    elif kind == "literal9_to10":
        matches = [(pc, ins) for pc, ins in instructions.items()
                   if ins.op == "imm" and ins.args == (0, 9)]
        if len(matches) != 1:
            raise ValueError("expected exactly one count-nine immediate")
        pc, ins = matches[0]
        old = text[pc:pc + ins.size]
        if ins.size != 10 or old[:2] != bytes.fromhex("48b8"):
            raise ValueError("unexpected literal encoding")
        new = old[:2] + (10).to_bytes(8, "little")
    elif kind == "le_to_lt":
        matches = [(pc, ins) for pc, ins in instructions.items()
                   if ins.op == "setcc" and ins.args == (6, 0)]
        if len(matches) != 4:
            raise ValueError("expected four ordered unsigned <= predicates")
        pc, ins = matches[-1]
        old, new = bytes.fromhex("400f96c0"), bytes.fromhex("400f92c0")
    else:
        raise ValueError("unfrozen mutation")
    if len(old) != ins.size or text[pc:pc + ins.size] != old or len(new) != len(old):
        raise ValueError("exact mutation bytes differ from the fixed producer form")
    object_section = _ELF(obj, 1).section(".text")
    obj_at = object_section["offset"] + pc
    final_at = binding["binding"]["linked_text_file_offset"] + pc
    if obj[obj_at:obj_at + len(old)] != old or final[final_at:final_at + len(old)] != old:
        raise ValueError("object/final original slice identity differs")
    changed_obj = obj[:obj_at] + new + obj[obj_at + len(old):]
    changed_final = final[:final_at] + new + final[final_at + len(old):]
    # This must remain a valid supplied-artifact pair, independent of semantic failure.
    rebound = bind_final_artifact(changed_obj, changed_final, symbol)
    return changed_obj, changed_final, {
        "kind": kind, "text_offset": pc, "object_offset": obj_at, "final_offset": final_at,
        "old_hex": old.hex(), "new_hex": new.hex(),
        "object_sha256": sha256(changed_obj).hexdigest(),
        "final_sha256": sha256(changed_final).hexdigest(),
        "binding": rebound["binding"], "native_calls": 0}
