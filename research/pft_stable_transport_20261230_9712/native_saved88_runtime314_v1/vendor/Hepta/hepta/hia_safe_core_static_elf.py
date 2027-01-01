"""Independent binding for the HIA linker's finite zero-import static image.

This accepts the original ET_EXEC bytes, never an emitted replacement image.
The checked text is entered through the linker's fixed zero-argument SysV
startup. Its Linux process exit status is eight bits; it is not the shared
object/dlsym/full-RAX execution contract. Kernel loading, the initial stack,
and SYS_exit semantics remain explicit environment assumptions.
"""
from __future__ import annotations

from hashlib import sha256
import struct

from .hia_safe_core_elf import require


HIA_SOURCE_STATIC_CALL_LAYOUT = "hia.safe-core.pure-u8-hia-source-calls.static-elf.x86_64.v1"
BASE = 0x400000
TEXT_OFFSET = 256
STARTUP_OFFSET = 232
PAGE_BYTES = 4096
MAX_TEXT_BYTES = 65536


def bind_hia_source_static_calls_artifact(object_bytes, final_bytes, export, function_count):
    """Bind the complete original object, static load image and startup target.

    The caller must independently admit a zero-argument Core export with one
    u8 result before using this layout for semantic validation. Neither this
    parser nor the function count supplies a source or machine proof.
    """
    from .hia_safe_core_source_calls_elf import bind_hia_source_scalar_call_object
    bound = bind_hia_source_scalar_call_object(object_bytes, export, function_count)
    binding = dict(bound["binding"])
    binding["object_layout"] = binding["layout"]
    binding.update(_bind_closed_static_load_image(final_bytes, bound["text"], bound["entry"]))
    return {**bound, "text_vaddr": BASE + TEXT_OFFSET, "binding": binding}


def _bind_closed_static_load_image(final_bytes, text, entry):
    """Check the load container; object and Core admission remain the caller's job."""
    require(type(final_bytes) is bytes and type(text) is bytes and 0 < len(text) <= MAX_TEXT_BYTES,
            "static image requires bounded immutable bytes and complete text")
    require(type(entry) is int and 0 <= entry < len(text),
            "static entry must be the exact admitted object wrapper")
    text_end = TEXT_OFFSET + len(text)
    file_end = (text_end + PAGE_BYTES - 1) // PAGE_BYTES * PAGE_BYTES
    require(len(final_bytes) == file_end,
            "static image extent differs from its complete original text")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", final_bytes)
    require(header == (b"\x7fELF\x02\x01\x01" + bytes(9), 2, 62, 1,
                       BASE + STARTUP_OFFSET, 64, 0, 0, 64, 56, 3, 0, 0, 0),
            "static ELF header, entry or section authority differs")
    segments = tuple(struct.unpack_from("<IIQQQQQQ", final_bytes, 64 + 56 * index)
                     for index in range(3))
    expected_segments = (
        (1, 5, 0, BASE, BASE, text_end, text_end, PAGE_BYTES),
        (1, 6, file_end, BASE + file_end, BASE + file_end, 0, 0, PAGE_BYTES),
        (0x6474E551, 6, 0, 0, 0, 0, 0, 16),
    )
    require(segments == expected_segments,
            "static load segments, permissions, zero-data extent or stack policy differ")
    require(final_bytes[232:239] == bytes.fromhex("31ed4883e4f0e8") and
            final_bytes[243:255] == bytes.fromhex("4889c7b83c0000000f050f0b"),
            "static zero-argument call or Linux exit startup differs")
    displacement = struct.unpack_from("<i", final_bytes, 239)[0]
    require(243 + displacement == TEXT_OFFSET + entry,
            "static startup does not call the exact public wrapper")
    require(final_bytes[255] == 0 and final_bytes[TEXT_OFFSET:text_end] == text and
            final_bytes[text_end:] == bytes(file_end - text_end),
            "static original text, reserved byte or complete file padding differs")
    return dict(
        layout=HIA_SOURCE_STATIC_CALL_LAYOUT,
        final_image_sha256=sha256(final_bytes).hexdigest(),
        final_image_bytes=len(final_bytes),
        linked_text_sha256=sha256(text).hexdigest(),
        linked_text_file_offset=TEXT_OFFSET,
        linked_text_vaddr=BASE + TEXT_OFFSET,
        kernel_entry_vaddr=BASE + STARTUP_OFFSET,
        startup_call_return_vaddr=BASE + 243,
        startup_call_target_vaddr=BASE + TEXT_OFFSET + entry,
        whole_final_file_checked=True,
        exact_original_text_bound=True,
        startup_instructions_checked=True,
        dynamic_loader=False,
        runtime_imports=[],
        writable_data_bytes=0,
        executable_segment_permissions="r-x",
        stack_segment_permissions="rw-",
        process_result_bits=8,
        shared_object_callable=False,
        live_mapping_observed=False,
        kernel_loader_or_syscall_proved=False,
        startup_model="zero-argument-sysv-to-linux-exit8.v1",
        startup_assumptions=[
            "The conforming Linux ELF loader maps the exact inspected static image and permissions.",
            "The initial RSP is live, initialized as required, at least 16416, and at most 2**64-16, with the checked call stack writable below it.",
            "The zero-argument callee satisfies its independent Core/machine proof, returns normally, and preserves its caller stack.",
            "Linux x86-64 SYS_exit(60) ends the sole thread of this fresh process and exposes the low eight bits of RDI as its exit status.",
            "Signals, concurrency, hardware faults and other kernel observations are outside this sequential model.",
        ],
    )


def static_startup_obligations(theory):
    """Return independent bit-vector obligations for the exact bound startup.

    Use these only after the final-image binding succeeds. They compose a
    proved zero-argument u8 callee with the fixed startup under the recorded
    loader/stack/kernel assumptions; they do not replace the five body proofs.
    The returned formulas share the existing validator's context and deadline.
    """
    z = theory.z
    initial_rsp = z.BitVec("static_initial_rsp", 64, ctx=theory.ctx)
    result_rax = z.BitVec("static_callee_result_rax", 64, ctx=theory.ctx)
    domain = z.And(z.UGE(initial_rsp, theory.bv(16416)),
                   z.ULE(initial_rsp, theory.bv((1 << 64) - 16)),
                   z.ULE(result_rax, theory.bv(255)))
    # AND RSP,-16, then CALL pushes the continuation.  On normal RET the
    # original aligned stack is restored; MOV RAX,RDI precedes MOV EAX,60.
    entry_rsp = (initial_rsp & theory.bv((1 << 64) - 16)) - theory.bv(8)
    entry_contract = z.And(z.UGE(entry_rsp, theory.bv(16384)),
                          z.ULE(entry_rsp, theory.bv((1 << 64) - 16)),
                          entry_rsp & theory.bv(15) == theory.bv(8))
    returned_rsp = entry_rsp + theory.bv(8)
    exit_status = result_rax & theory.bv(255)
    return domain, (
        ("static_startup_contract_nonvacuous", z.BoolVal(True, ctx=theory.ctx), "sat"),
        ("static_startup_establishes_sysv_stack_contract", z.Not(entry_contract), "unsat"),
        ("static_return_restores_aligned_startup_stack",
         returned_rsp != (initial_rsp & theory.bv((1 << 64) - 16)), "unsat"),
        ("static_exit_status_preserves_normalized_u8_result", exit_status != result_rax, "unsat"),
    )
