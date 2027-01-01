"""Closed resource relations for compositional scalar optimization.

The optimizer changes scalar segments only. Resource roots, byte contents,
loan-parent/formal-origin relations, call/CFG edges and barrier order are
coupled between executions. New opcodes cannot inherit qualification. Word
lemmas compare an independent byte model with little-endian LLVM lowering;
they do not prove the compiler or loader correct.
"""
from __future__ import annotations

from types import MappingProxyType

from .hia_opcodes import opcode_spec
from .hia_schema import supports_feature


MODEL_SCHEMA = "hepta.hia.optimization-resource-model.v1"
BARRIER_RULES = MappingProxyType({
    "buffer.new": "zeroed_byte_allocation",
    "buffer.try_new": "zeroed_byte_allocation_or_empty_owner_false",
    "buffer.len": "byte_extent",
    "chain.empty": "empty_chain",
    "chain.try_push": "push_or_return_owned_inputs",
    "chain.pop": "pop_or_empty_payload_false",
    "chain.is_empty": "chain_empty_test",
    "chain.head_read": "shared_head_loan",
    "chain.head_mut": "exclusive_head_loan",
    "borrow.read": "shared_loan",
    "borrow.mut": "exclusive_loan",
    "loan.end": "end_local_childless_loan",
    "owner.move": "move_unborrowed_owner",
    "owner.drop": "release_unborrowed_owner",
    "buffer.load": "checked_byte_load",
    "buffer.store": "checked_byte_store",
    "buffer.fill": "fill_entire_view",
    "buffer.copy": "checked_disjoint_copy",
    "buffer.move_within": "checked_overlap_memmove",
    "buffer.swap": "check_both_indices_before_swap",
    "buffer.copy_range": "checked_disjoint_offset_copy",
    "buffer.fill_range": "check_complete_range_before_fill",
    "call": "checked_callee_and_parameter_loan_contract",
    "buffer.load.u64.le": "checked_unaligned_u64_little_load",
    "buffer.load.u64.be": "checked_unaligned_u64_big_load",
    "buffer.store.u64.le": "check_complete_range_before_u64_little_store",
    "buffer.store.u64.be": "check_complete_range_before_u64_big_store",
})
WORD_OPS = frozenset({"buffer.load.u64.le", "buffer.load.u64.be",
                      "buffer.store.u64.le", "buffer.store.u64.be"})


def resource_model(document, pure):
    """Describe the exact admitted relation; refuse unreviewed barriers."""
    barriers = sorted({op["op"] for fn in document["functions"]
                       for block in fn["blocks"] for op in block["ops"]
                       if op["op"] not in pure})
    for name in barriers:
        if (name not in BARRIER_RULES
                or opcode_spec(name, document["schema"]).semantic_rule != BARRIER_RULES[name]):
            raise ValueError("barrier has no qualified resource relation: " + name)
    loans = supports_feature(document["schema"], "parameter_loan_returns")
    return {
        "schema": MODEL_SCHEMA, "core_schema": document["schema"],
        "barriers": {name: BARRIER_RULES[name] for name in barriers},
        "word_operations": sorted(set(barriers) & WORD_OPS),
        "returned_loan_contracts": [
            {"function": fn["name"], "parameters": fn["params"],
             "returns": fn["returns"],
             "return_loans": fn.get("return_loans", [None] * len(fn["returns"]))}
            for fn in document["functions"]] if loans else [],
        "relation": [
            "equal scalar values at each unchanged barrier and CFG edge",
            "corresponding owner roots, byte contents and allocation outcomes",
            "corresponding ordered chain nodes, payload owners and allocation outcomes",
            "corresponding live loans, permissions, parents and formal origins",
            "identical callee contracts and related call arguments/results",
            "equal first-trap outcomes; abort has no cleanup guarantee"],
        "resource_rewrites_supported": False,
        "implementation_refinement_proved": False,
    }


def word_range(z3, offset, length):
    """Complete unsigned byte range; subtraction is guarded, never truncated."""
    return z3.And(z3.ULE(offset, length), z3.UGE(length - offset, 8))


def word_model(z3, heap, offset, length, value, operation):
    """Total array model; failed stores retain the entire heap.

    Addresses and length are unsigned 64-bit values; bytes are 8-bit. The
    scalar result is observed only on a successful load. Ownership and loan
    permissions are checked separately by canonical Core admission.
    """
    if operation not in WORD_OPS:
        raise ValueError("unsupported word-memory model operation")
    valid = word_range(z3, offset, length)
    little = operation.endswith(".le")
    if ".load." in operation:
        result = z3.BitVecVal(0, 64, ctx=offset.ctx)
        for index in range(8):
            byte = z3.ZeroExt(56, z3.Select(heap, offset + index))
            result = result | (byte << (8 * (index if little else 7 - index)))
        return z3.Not(valid), result, heap
    updated = heap
    for index in range(8):
        shift = 8 * (index if little else 7 - index)
        byte = z3.Extract(7, 0, z3.LShR(value, shift))
        updated = z3.Store(updated, offset + index, byte)
    return z3.Not(valid), z3.BitVecVal(0, 64, ctx=offset.ctx), z3.If(valid, updated, heap)


def word_model_obligations(z3, context, operations):
    """Universal counterexample queries; no caller assumptions are admitted."""
    if not operations:
        return
    word = z3.BitVecSort(64, ctx=context)
    byte = z3.BitVecSort(8, ctx=context)
    offset, length, value = [z3.BitVec("word-model:" + name, 64, ctx=context)
                             for name in ("offset", "length", "value")]
    heap = z3.Array("word-model:heap", word, byte)
    valid = word_range(z3, offset, length)
    # Widening makes mathematical offset+8 nonwrapping for every u64 offset.
    mathematical = z3.ULE(z3.ZeroExt(1, offset) + 8, z3.ZeroExt(1, length))
    yield "word-range-full-u64", valid != mathematical
    cells = [z3.Select(heap, offset + index) for index in range(8)]
    native_load = z3.Concat(*reversed(cells))
    swap = lambda v: z3.Concat(*[z3.Extract(8 * index + 7, 8 * index, v)
                                 for index in range(8)])
    for operation in sorted(operations):
        trapped, result, updated = word_model(z3, heap, offset, length, value, operation)
        if ".load." in operation:
            lowered = native_load if operation.endswith(".le") else swap(native_load)
            yield operation + ":byte-to-word", z3.And(valid, result != lowered)
        else:
            lowered = value if operation.endswith(".le") else swap(value)
            native_heap = heap
            for index in range(8):
                native_heap = z3.Store(native_heap, offset + index,
                                      z3.Extract(8 * index + 7, 8 * index, lowered))
            yield operation + ":word-to-byte", z3.And(valid, updated != native_heap)
            yield operation + ":trap-keeps-heap", z3.And(trapped, updated != heap)


def word_model_obligation_names(operations):
    """Exact obligation inventory used when consuming a retained report."""
    if not operations:
        return []
    names = ["word-range-full-u64"]
    for operation in sorted(operations):
        if operation not in WORD_OPS:
            raise ValueError("unsupported word-memory obligation")
        names += ([operation + ":byte-to-word"] if ".load." in operation else
                  [operation + ":word-to-byte", operation + ":trap-keeps-heap"])
    return names


def expected_new_native_profile(schema, target):
    """Exact reviewed v8/v9 LLVM relation, separate from source admission."""
    versions = {"hepta.hia.program.v8": 8, "hepta.hia.program.v9": 9}
    version = versions.get(schema)
    if version is None:
        return None
    suffix = "parameter-loan-returns" if version == 8 else "word-memory"
    if target == "x86_64-unknown-linux-gnu":
        return f"hepta.hia.program.llvm-linux-x86_64-{suffix}.v{version}"
    if target == "aarch64-unknown-linux-gnu":
        return f"hepta.hia.program.llvm-linux-aarch64-{suffix}-object.v{version}"
    if target == "riscv64-unknown-linux-gnu":
        return f"hepta.hia.program.llvm-linux-riscv64-lp64d-object.v{version}"
    raise ValueError("no qualified word/returned-loan native target")
