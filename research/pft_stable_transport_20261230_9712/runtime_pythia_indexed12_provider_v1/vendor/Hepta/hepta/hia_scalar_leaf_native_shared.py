"""Link actual HIA-owned leaf bytes and prove the complete supplied image.

No hosted emitter or assembler is called. The explicit plan and native capture
remain bound to the operator's exact producer. GNU ld is separately pinned.
Publication requires fresh independent LEAF_LAYOUT validation; a build receipt
never authorizes loading, execution or adoption.
"""
from __future__ import annotations

from hashlib import sha256
import math
from pathlib import Path
import shutil
import tempfile
import time

from .artifact_publication import publish_verified, verify_published, withdraw_own_link
from .hia_compiler_leaf_producer import DELIVERY, SelfhostLeafProducer
from .hia_compiler_producer import selected_compiler_producer
from .hia_program import verify_program
from .hia_program_selfhost import _OutputDirectory, _path, _require_host
from .hia_safe_core import _checker_source_identity, validate_safe_core_artifact
from .hia_safe_core_leaf_elf import LEAF_LAYOUT
from .hia_scalar_leaf import _scope
from .hia_scalar_leaf_native import _frame, _independent_producer_scope
from .hia_scalar_leaf_protocol import TARGET, OUTPUT_BYTES
from .native_tool_identity import digest_executable

PROFILE = "hepta.hia.selfhost-pure-u8-scalar-leaf-shared.x86_64.v1"
MAX_OBJECT_BYTES = OUTPUT_BYTES


class NativeLeafSharedRejected(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise NativeLeafSharedRejected("E_HIA_NATIVE_LEAF_SHARED: " + message)


def _admit(document, machine_plan):
    checked = verify_program(document)
    require(checked.structured_bytes is None and
            checked.as_dict()["schema"] == "hepta.hia.program.v8",
            "the shared leaf delivery requires explicit primitive Core v8")
    function, _block = _scope(checked)
    _frame(checked, machine_plan)
    return checked, function


def _explicit_selection(expected=None):
    _independent_producer_scope()
    active = selected_compiler_producer()
    if expected is None:
        require(active is None, "standalone leaf build needs its own explicit selection")
    else:
        require(type(expected) is SelfhostLeafProducer and active is expected
                and expected.delivery_profile == DELIVERY,
                "leaf delivery must use the exact active operator-selected producer")
        expected.description()


def _source_identity():
    result = _checker_source_identity()
    for name in (
        "hia_scalar_leaf_native_shared.py", "hia_compiler_leaf_producer.py",
        "hia_compiler_producer.py", "hia_scalar_leaf_native.py",
        "hia_scalar_leaf_protocol.py", "hia_scalar_leaf.py", "hia_program.py",
        "hia_program_selfhost.py", "hia_program_native.py",
        "artifact_publication.py", "native_tool_identity.py", "clang_capture.py",
    ):
        result[name] = sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    return result


def build_verified_native_scalar_leaf(document, output, *, machine_plan,
        manifest, manifest_sha256, target=TARGET, linker="ld",
        timeout_seconds=60, timeout_ms=15000, query_directory=None,
        command_log=None, selected_producer=None):
    require(type(timeout_seconds) in (int, float) and math.isfinite(timeout_seconds)
            and 0 < timeout_seconds <= 60, "total budget must be finite and in (0,60] seconds")
    deadline = time.monotonic() + timeout_seconds
    require(type(timeout_ms) is int and 100 <= timeout_ms <= 60000,
            "proof timeout must be 100..60000 milliseconds")
    require(type(target) is str and target == TARGET, "only Linux x86-64 shared leaf output is admitted")
    require(command_log is None or type(command_log) is list, "command log must be a plain list")
    commands = [] if command_log is None else command_log

    def remaining(maximum, *, capture=False):
        value = min(maximum, deadline - time.monotonic() - (3 if capture else 0))
        require(value > 0, "original native leaf shared build deadline exhausted")
        return value

    _require_host()
    _explicit_selection(selected_producer)
    checked, function = _admit(document, machine_plan)
    remaining(60)
    before = _source_identity()
    producer = (SelfhostLeafProducer(manifest, manifest_sha256, delivery_profile=DELIVERY)
                if selected_producer is None else selected_producer)
    require(producer.manifest == Path(manifest).absolute()
            and producer.selection.sha256 == manifest_sha256,
            "active native leaf manifest path or byte pin differs")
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
        parent_death_guard=True, timeout=remaining(10, capture=True),
        stdout_limit=65536, stderr_limit=65536)
    require(version.returncode == 0 and version.stdout.startswith("GNU ld "), "only GNU ld is admitted")
    flags = ["-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
             "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both"]
    directory = _OutputDirectory(destination.parent)
    try:
        directory.check()
        with tempfile.TemporaryDirectory(prefix=".hia-native-leaf-", dir=directory.anchor) as temporary:
            working = Path(temporary).resolve(strict=True)
            obj, candidate = working / "program.o", working / "program.so"
            image = producer.emit(checked, machine_plan=machine_plan,
                                  timeout_seconds=remaining(30, capture=True))
            object_bytes = image.object_bytes
            require(0 < len(object_bytes) <= MAX_OBJECT_BYTES, "native leaf object exceeds its bound")
            with obj.open("xb") as stream:
                stream.write(object_bytes)
            producer.check_receipt(image.producer_receipt, checked, object_bytes, machine_plan=machine_plan)
            directory.check()
            linked = _run_logged([str(tool), *flags, str(obj), "-o", str(candidate)],
                command_log=commands, parent_death_guard=True,
                timeout=remaining(30, capture=True), stdout_limit=65536, stderr_limit=1048576)
            require(linked.returncode == 0, "GNU ld rejected the native leaf: " + linked.stderr[:3000])
            final_bytes = _read_artifact(candidate)
            proof_ms = min(timeout_ms, int(remaining(60) * 1000))
            require(proof_ms >= 100, "insufficient original budget for independent leaf proof")
            validation = validate_safe_core_artifact(checked, object_bytes, final_bytes,
                artifact_layout=LEAF_LAYOUT, timeout_ms=proof_ms, query_directory=query_directory)

            def recheck():
                _explicit_selection(selected_producer)
                require(before == _source_identity(), "native leaf builder or checker source changed")
                require(producer.description() == producer_identity, "native leaf producer selection changed")
                producer.check_receipt(image.producer_receipt, checked, object_bytes, machine_plan=machine_plan)
                require(digest_executable(tool) == tool_sha, "linker executable changed")
                require(_read_artifact(obj) == object_bytes and _read_artifact(candidate) == final_bytes,
                        "actual native leaf object or linked image changed")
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
    return {
        "schema": "hepta.hia.native-scalar-leaf-shared-build.v1", "ok": True,
        "profile": PROFILE, "target": TARGET, "kind": "shared", "output": str(destination),
        "status": "independently_smt_validated_not_executed", "artifact_layout": LEAF_LAYOUT,
        "core_sha256": checked.sha256, "input_sha256": checked.input_sha256,
        "machine_plan_sha256": sha256(image.plan_bytes).hexdigest(),
        "object_sha256": sha256(object_bytes).hexdigest(), "object_bytes": len(object_bytes),
        "object_bytes_hex": object_bytes.hex(),
        "machine_text_sha256": sha256(image.text_bytes).hexdigest(),
        "machine_text_bytes": len(image.text_bytes),
        "artifact_sha256": publication["sha256"], "artifact_bytes": publication["bytes"],
        "exports": [function["name"]], "producer": producer_identity,
        "producer_receipt": image.producer_receipt, "source_identity": before,
        "validation": validation, "flags": flags, "commands": commands,
        "toolchain": {"path": str(tool), "sha256": tool_sha, "version": version.stdout.splitlines()[0],
                      "role": "link_actual_HIA_owned_zero_import_leaf_object_only"},
        "claims": {"native_compiler_executed": True, "python_emitter_used": False,
            "fallback_used": False, "external_assembler_used": False, "external_linker_used": True,
            "explicit_complete_register_plan": True, "implicit_profitability_optimizer_used": False,
            "fresh_independent_actual_byte_validation": True, "generated_program_executed": False,
            "actual_loaded_bytes_observed": False, "serialized_receipt_authorizes_execution": False,
            "whole_worker_self_hosted": False, "whole_language_soundness_proved": False,
            "loaded_python_correspondence_proved": False,
            "mcp_profile_enabled": selected_producer is not None, "production_activated": False},
    }
