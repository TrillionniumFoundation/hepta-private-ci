"""Pinned native selfhost object, independent finite proof, then shared output.

This explicit API is separate from the default object-only CLI/Agent producer.
An Agent may use it only through its same active explicitly selected shared
delivery producer; no selection is cleared or silently replaced.
It never invokes the hosted machine emitter. GNU ld links the actual compiler
stdout without libc/CRT, and the independent supplied-byte checker must pass
before publication. No image is loaded or called here; serialized results do
not grant execution or adoption authority.
"""
from __future__ import annotations

from hashlib import sha256
import math
from pathlib import Path
import shutil
import tempfile
import time

from .artifact_publication import publish_verified, verify_published, withdraw_own_link
from .hia_compiler_producer import (SELFHOST_SCALAR_SHARED_DELIVERY, SelfhostProducer,
                                    selected_compiler_producer)
from .hia_program import verify_program
from .hia_program_selfhost import TARGET, _OutputDirectory, _path, _require_host
from .hia_safe_core import _checker_source_identity, _leaf_core_profile, _profile, validate_safe_core_artifact
from .hia_safe_core_selfhost_elf import SELFHOST_SCALAR_LAYOUT
from .native_tool_identity import digest_executable

PROFILE = "hepta.hia.selfhost-pure-u8-scalar-shared.x86_64.v1"
MAX_OBJECT_BYTES = 131072


class SelfhostScalarSharedRejected(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise SelfhostScalarSharedRejected("E_HIA_SELFHOST_SCALAR_SHARED: " + message)


def _admit(document):
    checked = verify_program(document)
    require(checked.structured_bytes is None and checked.as_dict()["schema"] == "hepta.hia.program.v8",
            "explicit primitive Core v8 is required")
    function, blocks = _profile(checked)
    _leaf_core_profile(function, blocks)
    return checked, function


def _explicit_selection(expected_producer=None):
    # The shared native-helper selector checks do not emit machine code. Avoid
    # silently overriding an already selected worker producer/controller.
    from .hia_scalar_leaf import _hosted_producer
    _hosted_producer()
    active = selected_compiler_producer()
    if expected_producer is None:
        require(active is None,
                "this standalone API needs its own explicit pinned compiler selection")
    else:
        require(type(expected_producer) is SelfhostProducer and active is expected_producer
                and expected_producer.delivery_profile == SELFHOST_SCALAR_SHARED_DELIVERY,
                "shared delivery must use the exact active operator-selected producer")
        expected_producer.description()


def _source_identity():
    result = _checker_source_identity()
    for name in ("hia_selfhost_scalar_shared.py", "hia_program_selfhost.py",
                 "hia_compiler_producer.py", "hia_scalar_leaf.py", "hia_program_native.py",
                 "artifact_publication.py", "native_tool_identity.py", "clang_capture.py"):
        result[name] = sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    return result


def build_verified_selfhost_scalar_shared(document, output, *, manifest, manifest_sha256,
        target=TARGET, linker="ld", timeout_seconds=60, timeout_ms=15000,
        query_directory=None, command_log=None, selected_producer=None):
    """Publish a new shared image only after fresh independent all-input proof.

    The one original total deadline covers admission, compiler execution,
    linking, proof and publication. The compiler keeps its original at-most
    30-second per-operation cap. The result retains the exact object in bounded
    hex form for a subsequent sealed-file/whole-live-text binding; it does not
    load, evaluate, adopt or activate the generated image.
    """
    require(type(timeout_seconds) in (int, float) and math.isfinite(timeout_seconds)
            and 0 < timeout_seconds <= 60, "total budget must be finite and in (0,60] seconds")
    deadline = time.monotonic() + timeout_seconds
    require(type(timeout_ms) is int and 100 <= timeout_ms <= 60000,
            "proof timeout must be 100..60000 milliseconds")
    require(type(target) is str and target == TARGET, "only Linux x86-64 scalar shared output is admitted")
    require(command_log is None or type(command_log) is list, "command log must be a plain list")
    commands = [] if command_log is None else command_log

    def remaining(maximum, *, capture=False):
        # The existing bounded capture has a three-second cleanup allowance.
        # Reserve it inside this operation's unchanged absolute deadline.
        value = min(maximum, deadline - time.monotonic() - (3 if capture else 0))
        require(value > 0, "original selfhost shared build deadline exhausted")
        return value

    _require_host()
    _explicit_selection(selected_producer)
    checked, function = _admit(document)
    remaining(60)
    before = _source_identity()
    producer = (SelfhostProducer(manifest, manifest_sha256) if selected_producer is None
                else selected_producer)
    require(producer.manifest == Path(manifest).absolute()
            and producer.selection.sha256 == manifest_sha256,
            "active compiler manifest path or original byte pin differs")
    producer_identity = producer.description()
    destination = _path(output)
    require(not destination.exists() and not destination.is_symlink()
            and destination.parent.is_dir() and destination.parent.resolve() == destination.parent,
            "output must be a new path under an existing nonsymlink directory")
    require(type(linker) is str and linker, "explicit GNU ld selection is required")
    found = shutil.which(linker)
    require(found is not None, "GNU ld is unavailable")
    tool = Path(found).resolve(strict=True)
    tool_sha = digest_executable(tool)
    from .hia_program_native import _read_artifact, _run_logged
    version = _run_logged([str(tool), "--version"], command_log=commands,
        parent_death_guard=True, timeout=remaining(10, capture=True), stdout_limit=65536, stderr_limit=65536)
    require(version.returncode == 0 and version.stdout.startswith("GNU ld "), "only GNU ld is admitted")
    flags = ["-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack", "-z", "relro",
             "-z", "now", "--build-id=none", "--hash-style=both"]
    directory = _OutputDirectory(destination.parent)
    try:
        directory.check()
        with tempfile.TemporaryDirectory(prefix=".hia-selfhost-scalar-", dir=directory.anchor) as temporary:
            # The inner object API requires an ordinary resolved parent. The
            # outer descriptor retains and rechecks final publication custody.
            working = Path(temporary).resolve(strict=True)
            obj, candidate = working / "program.o", working / "program.so"
            raw = producer.build(checked, obj, kind="object", machine_plan=None,
                timeout_seconds=remaining(30, capture=True), foreign_buffer_exports=())
            object_bytes = _read_artifact(obj)
            require(0 < len(object_bytes) <= MAX_OBJECT_BYTES, "selfhost scalar object exceeds the retained-byte limit")
            producer.check_receipt(raw, checked, object_bytes)
            directory.check()
            linked = _run_logged([str(tool), *flags, str(obj), "-o", str(candidate)],
                command_log=commands, parent_death_guard=True, timeout=remaining(30, capture=True),
                stdout_limit=65536, stderr_limit=1048576)
            require(linked.returncode == 0, "GNU ld rejected the selfhost object: " + linked.stderr[:3000])
            final_bytes = _read_artifact(candidate)
            proof_ms = min(timeout_ms, int(remaining(60) * 1000))
            require(proof_ms >= 100, "insufficient original budget for independent proof")
            validation = validate_safe_core_artifact(checked, object_bytes, final_bytes,
                artifact_layout=SELFHOST_SCALAR_LAYOUT, timeout_ms=proof_ms, query_directory=query_directory)

            def recheck():
                _explicit_selection(selected_producer)
                require(before == _source_identity(), "builder or checker source changed")
                require(producer.description() == producer_identity, "compiler selection changed")
                producer.check_receipt(raw, checked, object_bytes)
                require(digest_executable(tool) == tool_sha, "linker executable changed")
                require(_read_artifact(obj) == object_bytes and _read_artifact(candidate) == final_bytes,
                        "actual object or linked image changed")
                directory.check()
                remaining(60)

            recheck()
            captured = directory.anchor / destination.name
            publication = publish_verified(candidate, captured, final_bytes)
            try:
                recheck()
                verify_published(candidate, destination, final_bytes)
                directory.check()
                remaining(60)
            except BaseException:
                withdraw_own_link(candidate, captured)
                raise
    finally:
        directory.close()
    raw.pop("output", None)
    return {"schema": "hepta.hia.selfhost-scalar-shared-build.v1", "ok": True,
        "profile": PROFILE, "target": TARGET, "kind": "shared", "output": str(destination),
        "status": "independently_smt_validated_not_executed", "artifact_layout": SELFHOST_SCALAR_LAYOUT,
        "core_sha256": checked.sha256, "input_sha256": checked.input_sha256,
        "object_sha256": sha256(object_bytes).hexdigest(), "object_bytes": len(object_bytes),
        "object_bytes_hex": object_bytes.hex(),
        "artifact_sha256": publication["sha256"], "artifact_bytes": publication["bytes"],
        "exports": [function["name"]], "producer": producer_identity, "producer_receipt": raw,
        "source_identity": before, "validation": validation,
        "toolchain": {"path": str(tool), "sha256": tool_sha, "version": version.stdout.splitlines()[0],
                      "role": "link_actual_selfhost_zero_import_object_only"},
        "flags": flags, "commands": commands,
        "claims": {"native_compiler_executed": True, "python_emitter_used": False,
                   "fallback_used": False, "external_assembler_used": False, "external_linker_used": True,
                   "fresh_independent_actual_byte_validation": True,
                   "generated_program_executed": False, "actual_loaded_bytes_observed": False,
                   "serialized_receipt_authorizes_execution": False,
                   "whole_worker_self_hosted": False, "whole_language_soundness_proved": False,
                   "loaded_python_correspondence_proved": False,
                   "mcp_profile_enabled": selected_producer is not None,
                   "production_activated": False}}
