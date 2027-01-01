"""Explicit hosted x86-64 lowering for unsigned borrowed-buffer leaf functions.

The ordinary backend must first admit the exact same Core and ABI. No
existing dispatch, native owner or machine plan implicitly enters this pass.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import tempfile

from . import hia_program_native as base
from .hia_leaf_facts import analyze, need
from .hia_leaf_registers import Compact, Leaf, validate
from .hia_program import VerifiedProgram, verify_program

PROFILE = "hepta.hia.program.direct-x86_64-register-leaf.v1"
FLAGS = ("-shared", "-Wl,-z,defs", "-Wl,-z,noexecstack", "-Wl,-z,relro", "-Wl,-z,now",
         "-Wl,--build-id=none", "-Wl,--hash-style=both")


def _digest(data):
    return sha256(data).hexdigest()


def _identity():
    from .hia_core_lowering_selection import active_core_lowering
    from .hia_core_emitter_selection import active_core_emitter
    from .hia_byte_wrapper_selection import active_byte_wrapper
    from .hia_machine_x64 import native_implementation_identity
    need(not any(k.startswith("HEPTA_HIA_") and v for k, v in os.environ.items()) and
         active_core_lowering() is None and active_core_emitter() is None and
         active_byte_wrapper() is None and not native_implementation_identity(), "hosted leaf owner required")
    h = sha256(base._implementation_hash().encode())
    for name in ("hia_leaf_native.py", "hia_leaf_registers.py", "hia_leaf_facts.py"):
        h.update(b"\0" + name.encode() + b"\0" + Path(__file__).with_name(name).read_bytes())
    return h.hexdigest()


@dataclass(frozen=True)
class LeafImage:
    object_bytes: bytes
    manifest: bytes


def emit_leaf(program, *, foreign_buffer_exports, mode):
    """Reverify the reference profile and produce a bounded alternative ET_REL."""
    need(type(mode) is str and mode in ("registers", "ranges", "compact"), "explicit leaf mode")
    identity = _identity()
    need(type(program) is VerifiedProgram and program.structured_bytes is None, "standalone verified Core")
    checked = verify_program(program)
    need(checked.canonical_bytes == program.canonical_bytes and checked.input_sha256 == program.input_sha256,
         "Core identity changed")
    ordinary = base.emit_program_machine(checked, foreign_buffer_exports=foreign_buffer_exports)
    document = checked.as_dict()
    exports = ordinary.foreign_buffer_exports
    functions = document["functions"]
    need(1 <= len(functions) == len(exports) <= 32 and
         set(dict(exports)) == {fn["name"] for fn in functions}, "one explicit borrowed export per function")
    emitter = base._Emitter(document, checked.scalar_entrypoints, foreign_buffer_exports=exports)
    need(type(emitter) is base._Emitter and type(emitter.c) is base.Code, "unselected emitter")
    emitter.c = base.Code(move_immediate="mov32_if_exact", alu_immediate="imm8_if_exact")
    reports = {}
    for index, fn in enumerate(functions):
        validate(fn)
        leaf = (Compact if mode == "compact" else Leaf)(emitter, fn, index)
        entry, actions = analyze(fn)
        if mode != "registers":
            leaf.omit = {id(b["ops"][i]): reason for b in fn["blocks"]
                         for i, reason in actions[b["id"]].items()}
        leaf.render()
        reports[fn["name"]] = dict(
            frame=leaf.frame, edge_moves=leaf.edge_moves, function_bytes=emitter.symbols[-1]["size"],
            spill_words=len({x for x in leaf.locations.values() if type(x) is int}),
            entry={k: sorted(v) for k, v in entry.items()},
            elided=[] if mode == "registers" else [
                [b["id"], i, b["ops"][i]["op"], reason] for b in fn["blocks"]
                for i, reason in actions[b["id"]].items()])
    for fn in functions:
        emitter.wrapper(fn)
    text, relocations = emitter.c.finalize()
    need(tuple(sorted(emitter.exports)) == ordinary.exports and len(text) <= base.MAX_TEXT_BYTES,
         "ordinary export surface and text budget")
    obj = base.write_elf_object(text, emitter.symbols, relocations, text_alignment=16)
    need(len(obj) <= base.MAX_ARTIFACT_BYTES and
         base._inspect_object(obj, ordinary.exports)["undefined"] == ["abort"], "closed object ABI")
    need(identity == _identity(), "changed leaf implementation")
    record = dict(profile=PROFILE, mode=mode, core_sha256=checked.sha256, input_sha256=checked.input_sha256,
                  implementation_sha256=identity, ordinary_object_sha256=ordinary.sha256,
                  object_sha256=_digest(obj), machine_text_sha256=_digest(text), machine_text_bytes=len(text),
                  target=ordinary.target, exports=ordinary.exports, foreign_buffer_exports=exports,
                  functions=reports, backend_refinement_proved=False, native_execution_qualified=False)
    return LeafImage(obj, json.dumps(record, sort_keys=True, separators=(",", ":")).encode())


def build_leaf(program, output, *, foreign_buffer_exports, mode):
    """Link verified object bytes with the ordinary system C driver and publish once."""
    host = base._host()
    need(host["system"] == "Linux" and host["machine"] == "x86_64" and host["byteorder"] == "little"
         and all(host[k] == 64 for k in ("pointer_bits", "long_bits", "size_t_bits")), "Linux x86-64 LP64")
    opts = dict(foreign_buffer_exports=foreign_buffer_exports, mode=mode)
    image = emit_leaf(program, **opts)
    receipt = json.loads(image.manifest)
    target = Path(output).absolute()
    need(target.parent.is_dir() and target.parent.resolve() == target.parent and
         not target.exists() and not target.is_symlink(), "ordinary new output")
    found = shutil.which("cc")
    need(found is not None, "native C linker driver")
    driver = Path(found).resolve()
    link_hash = base.digest_executable(driver)

    def run(*args):
        result = base.run_bounded([str(driver), *args], timeout=60, stdout_limit=65536, stderr_limit=1048576)
        need(result.returncode == 0, "native linkage failure")
        return result.stdout.strip()

    def recheck():
        need(_identity() == receipt["implementation_sha256"] and base.digest_executable(driver) == link_hash,
             "source or driver changed")

    need(run("-dumpmachine") in ("x86_64-linux-gnu", "x86_64-pc-linux-gnu", "x86_64-unknown-linux-gnu"),
         "native linker target")
    with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
        obj = Path(temporary) / "leaf.o"
        stage = Path(temporary) / "leaf.so"
        obj.write_bytes(image.object_bytes)
        run(*FLAGS, str(obj), "-o", str(stage))
        data = base._read_artifact(stage)
        base.inspect_owned_shared_elf(data, tuple(receipt["exports"]))
        need(base._read_artifact(obj) == image.object_bytes and emit_leaf(program, **opts) == image,
             "independent checked emission")
        recheck()
        base.publish_verified(stage, target, data)
        try:
            recheck()
            base.verify_published(stage, target, data)
        except BaseException:
            base.withdraw_own_link(stage, target)
            raise
    return dict(receipt, linker_sha256=link_hash, flags=list(FLAGS), artifact_sha256=_digest(data))
