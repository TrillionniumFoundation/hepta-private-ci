"""Independent closed ELF binding for a finite selfhost scalar body/wrapper.

The one public symbol covers the wrapper suffix; its one direct call targets
the unsymbolized body at text offset zero. All bytes are decoded independently,
both regions end in RET, and no other branches/calls or imports are admitted.
Producer metadata and previous receipts are not inputs to this binding.
"""
from __future__ import annotations

from .hia_safe_core_elf import require
from .hia_safe_core_leaf_elf import _bind_zero_import_scalar_artifact
from .hia_safe_core_x64 import decode

SELFHOST_SCALAR_LAYOUT = "hia.safe-core.pure-u8-selfhost-scalar.elf.x86_64.v1"


def bind_selfhost_scalar_artifact(object_bytes, final_bytes, export):
    """Bind one whole zero-import image and its exact internal call boundary."""
    bound = _bind_zero_import_scalar_artifact(object_bytes, final_bytes, export,
        layout=SELFHOST_SCALAR_LAYOUT, internal_prefix=True)
    code = decode(bound["text"], selfhost_scalar_forms=True)
    entry = bound["entry"]
    require(0 in code and entry in code, "body and wrapper must begin at exact instructions")
    body = [(pc, op) for pc, op in code.items() if pc < entry]
    wrapper = [(pc, op) for pc, op in code.items() if pc >= entry]
    require(body and wrapper and body[-1][0] + body[-1][1].size == entry and
            body[-1][1].op == wrapper[-1][1].op == "ret",
            "body/wrapper must exactly partition text and each end in RET")
    require(sum(op.op == "ret" for op in code.values()) == 2 and
            not any(op.op in {"jmp", "jcc", "ud2"} for op in code.values()),
            "selfhost scalar layout has unreviewed exits or branches")
    calls = {pc: op.args[0] for pc, op in code.items() if op.op == "call"}
    require(len(calls) == 1 and all(pc >= entry and target == 0 for pc, target in calls.items()),
            "wrapper must make exactly one direct call to the text-prefix body")
    bound["calls"] = calls
    bound["binding"].update(internal_body_range=[0, entry],
        public_wrapper_range=[entry, len(bound["text"])],
        internal_calls=[{"offset": pc, "target": target} for pc, target in calls.items()],
        instruction_profile="selfhost-scalar-exact-stack-probe-and-rax-mask.v1")
    return bound
