"""Operator-owned use of one issued, complete current compiler object.

This optional local consumer is deliberately absent from the ordinary Agent
tool catalogue. It retains the original scalar object and producer receipt;
it does not add a public borrowed export, change an execution selection, or
adopt a slot. The operator separately authorizes this finite compiler service.
Its private two-pointer entry uses three owner-allocated buffer descriptors.
Every target call runs under the existing disposable process owner.

The trusted producer and its complete source binding remain assumptions. ELF
layout checks and successful observations are not machine refinement proofs or
a sandbox for arbitrary executable bytes.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import struct
import sys
import threading

from .hia_program_selfhost import _OutputDirectory, _read

PROFILE = "hepta.hia.operator.fixed-current-compiler-object-service.v1"
SCHEMA = PROFILE + ".result"
REQUEST_SCHEMA = PROFILE + ".request"
CALL_SCHEMA = PROFILE + ".call"
CAPACITY = 1 << 20
WALL_SECONDS, CLEANUP_SECONDS = 20, 3
EXPORTS = ("f32", "f66", "f67", "f92", "f96", "f97", "f98", "f99")
SOURCE = "examples/hia_bootstrap/selfhost.hepta"
CONSUMER = "examples/hia_bootstrap/bytesum.hepta"
CONSUMER_SHA256 = "74bbcc3a6e0ac0962ec32017f4d8c971c91bca0f53c3de7846d65de6194ce4ae"
CHILD = Path(__file__).resolve().parents[1] / "tools/hia_compiler_object_child.py"
_ACTIVE = ContextVar("hia_operator_fixed_compiler_object_service", default=None)
_CASES = (b"", b"agent compiler service", bytes(range(256)))


class CompilerObjectServiceRejected(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise CompilerObjectServiceRejected("E_HIA_COMPILER_OBJECT_SERVICE: " + message)


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def digest(raw):
    return sha256(raw).hexdigest()


def _reference(data):
    value = 5381
    for byte in data:
        value = ((value * 33) ^ byte) & 0xffffffff
    return value


def _admit_core(program, original_source):
    """Admit the complete fixed compiler, including every internal function."""
    from .hia_agent_assembly import assemble_program
    from .hia_module_compiler_v9_producer import SOURCE_SHA
    from .hia_program import VerifiedProgram
    require(type(original_source) is bytes and digest(original_source) == SOURCE_SHA,
            "complete compiler source differs from the current reviewed source")
    require(type(program) is VerifiedProgram and program.structured_bytes is None,
            "original verified primitive compiler Core required")
    expected = assemble_program(original_source)
    document = program.as_dict()
    counts = (len(document["functions"]), sum(len(fn["blocks"]) for fn in document["functions"]),
              sum(len(block["ops"]) for fn in document["functions"] for block in fn["blocks"]))
    first = document["functions"][0]
    require(program.canonical_bytes == expected.canonical_bytes and "exports" not in document
            and counts == (126, 1520, 8057) and tuple(sorted(program.scalar_entrypoints)) == EXPORTS
            and first["name"] == "f0" and first["returns"] == ["u32"]
            and [p["type"] for p in first["params"]] == ["readbuf", "mutbuf", "mutbuf"],
            "only the unchanged complete compiler and its implicit scalar exports are admitted")
    return {"canonical_core_sha256": program.sha256, "source_sha256": SOURCE_SHA,
            "functions": counts[0], "blocks": counts[1], "operations": counts[2],
            "public_exports": list(EXPORTS), "private_entry": "f0"}


def _bind_object(raw):
    """Retain the exact relocation-free text; do not fabricate a flat wrapper."""
    from .hia_safe_core_elf import _ELF
    require(type(raw) is bytes and 64 <= len(raw) <= CAPACITY,
            "bounded immutable original compiler object required")
    obj = _ELF(raw, 1)
    expected = {"": (0, 0), ".text": (1, 6), ".symtab": (2, 0),
                ".strtab": (3, 0), ".shstrtab": (3, 0),
                ".note.GNU-stack": (1, 0), ".rela.text": (4, 0)}
    require(set(obj.by_name) == set(expected) and all(
        (row["type"], row["flags"], row["addr"]) == (*expected[name], 0)
        for name, row in obj.by_name.items()), "compiler object section authority differs")
    text, sym, rela = (obj.section(name) for name in (".text", ".symtab", ".rela.text"))
    require(text["offset"] == 64 and text["align"] == 16 and 16 <= text["size"] <= CAPACITY - 64
            and text["link"] == text["info"] == text["entsize"] == 0
            and text["data"][:7] == bytes.fromhex("554889e54881ec")
            and obj.section(".note.GNU-stack")["size"] == 0,
            "compiler text does not start at the canonical private first-function entry")
    require(rela["size"] == 0 and rela["entsize"] == 24
            and rela["link"] == sym["index"] and rela["info"] == text["index"]
            and sym["link"] == obj.section(".strtab")["index"] and sym["info"] == 2,
            "compiler object has relocation/import authority or different symbol metadata")
    rows = obj.symbols(".symtab")
    require(rows[:2] == [
        {"name": "", "info": 0, "other": 0, "shndx": 0, "value": 0, "size": 0},
        {"name": "", "info": 3, "other": 0, "shndx": text["index"], "value": 0, "size": 0}],
        "compiler null and section symbols differ")
    require(len(rows) == len(EXPORTS) + 2 and tuple(row["name"] for row in rows[2:]) == EXPORTS,
            "compiler object must retain exactly its original scalar exports")
    spans = []
    for row in rows[2:]:
        require(row["info"] == 18 and row["other"] == 0 and row["shndx"] == text["index"]
                and 0 < row["value"] < text["size"] and 0 < row["size"] <= text["size"] - row["value"],
                "compiler scalar export is imported, hidden or outside its original text")
        spans.append((row["value"], row["value"] + row["size"]))
    spans.sort()
    require(all(left[1] <= right[0] for left, right in zip(spans, spans[1:])),
            "compiler scalar wrapper extents overlap")
    header_end = struct.unpack_from("<Q", raw, 40)[0]
    require(header_end + 64 * len(expected) == len(raw), "compiler section header extent differs")
    occupied = [(0, 64), (header_end, len(raw))]
    occupied.extend((row["offset"], row["offset"] + row["size"])
                    for row in obj.sections if row["size"])
    occupied.sort()
    require(all(left[1] <= right[0] for left, right in zip(occupied, occupied[1:])),
            "compiler object sections overlap headers or one another")
    return {"object_sha256": digest(raw), "object_bytes": len(raw),
            "text_offset": 64, "text_bytes": text["size"], "text_sha256": digest(text["data"]),
            "private_entry_text_offset": 0, "public_exports": list(EXPORTS),
            "object_bytes_rewritten": False, "legacy_wrapper_present": False,
            "relocations": 0, "imports": []}


def _write(path, raw):
    from tools.hia_selfhost_process_owner import create
    create(path, raw)


def _json(path, value):
    _write(path, wire(value) + b"\n")


def _completed_owner(owner):
    require(type(owner) is dict and owner.get("status") == "OWNED_PROCESS_COMPLETED"
            and type(owner.get("returncode")) is int and owner["returncode"] == 0
            and owner.get("exit_observed_before_deadline") is True and owner.get("timed_out") is False
            and type(owner.get("qualification_seconds")) is int and owner["qualification_seconds"] == WALL_SECONDS
            and type(owner.get("cleanup_seconds")) is int and owner["cleanup_seconds"] == CLEANUP_SECONDS
            and owner.get("cleanup", {}).get("complete") is True,
            "original compiler-service owner did not complete within its limits and cleanup")


def _check_call(result, request, request_raw, image, source, output, workspace):
    require(type(result) is dict and result.get("schema") == CALL_SCHEMA
            and result.get("status") == "RETURNED" and result.get("request_sha256") == digest(request_raw)
            and result.get("challenge") == request["challenge"]
            and result.get("mode") == request["mode"] and result.get("role") == request["role"]
            and result.get("image_sha256") == digest(image) and result.get("source_sha256") == digest(source)
            and wire(result.get("object_binding")) == wire(request["object_binding"])
            and result.get("source_unchanged") is True and result.get("input_slots_unchanged") is True
            and result.get("guards_unchanged") is True and result.get("mapped_text_unchanged") is True
            and result.get("physical_inputs_unchanged") is True
            and result.get("forbidden_compiler_modules_loaded") == []
            and wire(result.get("limits")) == wire(request["limits"])
            and type(result.get("result_u32")) is int and 0 <= result["result_u32"] <= 0xffffffff
            and type(output) is bytes and len(output) == request["output_capacity"]
            and type(workspace) is bytes and len(workspace) == request["workspace_bytes"]
            and result.get("output_sha256") == digest(output)
            and result.get("workspace_sha256") == digest(workspace),
            "native compiler-service result differs from its original request or observed buffers")
    require(result.get("native_entry_completed") is True
            and type(result.get("native_elapsed_ns")) is int and result["native_elapsed_ns"] >= 0,
            "native compiler-service entry completion was not observed")
    return result["result_u32"]


class _CompilerService:
    def __init__(self, service, references):
        from .hia_agent_contract import ROOT
        from .hia_agent_service import HIAAgentService
        from .hia_compiler_producer import selected_compiler_producer
        from .hia_module_compiler_v9_producer import ModuleV9Producer, COLD_IMAGE_SHA
        from .hia_module_compiler_v9_core_producer import ModuleV9CoreProducer
        from .hia_module_compiler_v9_generation_producer import ModuleV9GenerationProducer
        from .hia_module_compiler_v9_generation_core_producer import ModuleV9GenerationCoreProducer
        from .hia_module_compiler_v9_generation_json_producer import ModuleV9GenerationJsonProducer
        require(type(service) is HIAAgentService and type(service.producer) in (
            ModuleV9Producer, ModuleV9CoreProducer, ModuleV9GenerationProducer,
            ModuleV9GenerationCoreProducer, ModuleV9GenerationJsonProducer)
            and selected_compiler_producer() is service.producer,
            "the original explicitly selected current module producer is required")
        require(service.complete_pipeline_source is None and service.typed_workspace is None
                and service.hosted_scalar is None and not service._checked_execution(),
                "compiler service cannot mix target execution, Typed or complete-pipeline profiles")
        self.service, self.producer = service, service.producer
        self.original_service, self.original_producer = service, service.producer
        self.owner = (os.getpid(), threading.get_ident())
        self.references = deepcopy(references)
        self.reference_wire = wire(references)
        self.installation = wire(service.identities)
        self.snapshots = tuple((_read(path, limit), limit) for path, limit in (
            (ROOT / SOURCE, CAPACITY), (ROOT / CONSUMER, CAPACITY),
            (Path(__file__).resolve(), 1 << 20), (CHILD, 1 << 20)))
        self.source, self.consumer_source = (item[0].raw for item in self.snapshots[:2])
        require(digest(self.consumer_source) == CONSUMER_SHA256,
                "the complete fixed consumer source differs from its mathematical oracle")
        record, data, object_bytes, program = self._issued()
        require(data == object_bytes and record.get("candidate") == references["candidate"]
                and record.get("output_kind") == "object" and record.get("machine_plan") is None
                and record.get("codegen", {}).get("kind") == "canonical"
                and record.get("foreign_buffer_exports") == [],
                "compiler service requires the original issued canonical object subject")
        self.core = _admit_core(program, self.source)
        self.object_binding = _bind_object(data)
        self.object_bytes, self.record = data, wire(record)
        self.cold_image_sha256 = COLD_IMAGE_SHA
        self.core_bytes = program.canonical_bytes
        self.metadata_preimage = self._metadata()
        self.live, self.used = True, False
        self._running, self._next_step, self._generated_consumer = False, 0, None
        self._check(active=False)

    def _issued(self):
        refs = self.references
        return self.service._build_inputs(refs["build_receipt"], refs["context"], refs["native_artifact"])

    def _metadata(self):
        return wire({"core": self.core, "object_binding": self.object_binding,
            "cold_image_sha256": self.cold_image_sha256,
            "snapshots": [{"path": str(item.path), "sha256": digest(item.raw),
                "identity": item.identity, "limit": limit} for item, limit in self.snapshots]})

    def _check(self, *, active=True):
        from .hia_compiler_producer import selected_compiler_producer
        require(self.live and self.owner == (os.getpid(), threading.get_ident())
                and (not active or _ACTIVE.get() is self)
                and self.service is self.original_service and self.producer is self.original_producer
                and self.service.producer is self.producer and selected_compiler_producer() is self.producer
                and self.service.complete_pipeline_source is None and self.service.typed_workspace is None
                and self.service.hosted_scalar is None and not self.service._checked_execution()
                and wire(self.references) == self.reference_wire
                and wire(self.service.identities) == self.installation,
                "compiler-service authority, owner, lifetime or original references changed")
        require(self.source == self.snapshots[0][0].raw
                and self.consumer_source == self.snapshots[1][0].raw
                and CHILD == self.snapshots[3][0].path
                and self._metadata() == self.metadata_preimage,
                "compiler-service captured bytes or sealed binding fields changed")
        for original, limit in self.snapshots:
            require(_read(original.path, limit) == original, "compiler-service source or loader custody changed")
        record, data, object_bytes, program = self._issued()
        require(wire(record) == self.record and data == object_bytes == self.object_bytes
                and program.canonical_bytes == self.core_bytes,
                "original compiler Core, object or producer receipt changed")

    def _admit_call(self, label, image, source, *, mode, role):
        labels = ("G1", "G2", "consumer-build", "consumer-0", "consumer-1", "consumer-2")
        require(self._running is True and self.used is True and type(self._next_step) is int
                and 0 <= self._next_step < len(labels) and label == labels[self._next_step]
                and type(image) is bytes and type(source) is bytes,
                "only the next fixed compiler-service call is authorized")
        step = self._next_step
        if step == 0:
            require(mode == "compiler-object-slots" and role == "compiler"
                    and image == self.object_bytes and source == self.source,
                    "the first entry must use the original complete compiler object and source")
        elif step < 3:
            require(mode == "flat-three-buffer" and role == "compiler"
                    and digest(image) == self.cold_image_sha256
                    and source == (self.source if step == 1 else self.consumer_source),
                    "descendant compilation must retain the fixed source and complete compiler identity")
        else:
            require(mode == "flat-three-buffer" and role == "consumer"
                    and type(self._generated_consumer) is bytes and image == self._generated_consumer
                    and source == _CASES[step - 3],
                    "only the actual generated consumer and its fixed original input are authorized")
        # Consume before effects; failed/unknown calls cannot be retried in this
        # selection or used to advance a second run.
        self._next_step += 1

    def _call(self, output, label, image, source, *, mode, role):
        from tools.hia_selfhost_process_owner import run_owned
        self._check()
        self._admit_call(label, image, source, mode=mode, role=role)
        folder = output / label
        folder.mkdir(mode=0o700)
        _write(folder / "image.bin", image)
        source_frame = struct.pack("<Q", len(source)) + source
        _write(folder / "source.frame", source_frame)
        capacity = CAPACITY if role == "compiler" else 1
        captures = {name: _read(folder / name, CAPACITY + 8)
                    for name in ("image.bin", "source.frame")}
        # A length prefix lets the unchanged physical reader retain even the
        # empty consumer input. The prefix is not passed to native code.
        request = {"schema": REQUEST_SCHEMA, "profile": PROFILE, "challenge": secrets.token_hex(16),
            "mode": mode, "role": role, "image_sha256": digest(image), "source_sha256": digest(source),
            "image_bytes": len(image), "source_bytes": len(source),
            "image_identity": list(captures["image.bin"].identity),
            "source_identity": list(captures["source.frame"].identity),
            "source_frame_sha256": digest(source_frame),
            "child_sha256": digest(self.snapshots[3][0].raw),
            "output_capacity": capacity, "workspace_bytes": capacity,
            "object_binding": self.object_binding if mode == "compiler-object-slots" else None,
            "limits": {"wall_seconds": WALL_SECONDS, "cleanup_seconds": CLEANUP_SECONDS,
                "cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
                "file_bytes": 16 << 20, "file_descriptors": 32}}
        request_raw = wire(request) + b"\n"
        _write(folder / "request.json", request_raw)
        request_snapshot = _read(folder / "request.json", 65536)
        command = [sys.executable, "-I", "-S", "-B", str(CHILD),
                   str(folder / "request.json"), digest(request_raw)]
        owner = run_owned(command, cwd=folder,
            env={"PATH": os.defpath, "HOME": str(folder), "TMPDIR": str(folder), "LANG": "C.UTF-8"},
            stdout_path=folder / "stdout.log", stderr_path=folder / "stderr.log",
            receipt_path=folder / "owner.json", qualification_seconds=WALL_SECONDS,
            cleanup_seconds=CLEANUP_SECONDS)
        _completed_owner(owner)
        require((folder / "stderr.log").read_bytes() == b"", "compiler-service child reported an error")
        self._check()
        require(_read(request_snapshot.path, 65536) == request_snapshot
                and all(_read(item.path, CAPACITY + 8) == item for item in captures.values()),
                "compiler-service request or input custody changed")
        raw_result = _read(folder / "result.json", 65536).raw
        result = json.loads(raw_result)
        output_bytes = _read(folder / "output.bin", CAPACITY).raw
        workspace = _read(folder / "workspace.bin", CAPACITY).raw
        returned = _check_call(result, request, request_raw, image, source, output_bytes, workspace)
        row = {"label": label, "mode": mode, "role": role, "result_u32": returned,
            "request_sha256": digest(request_raw), "result_sha256": digest(raw_result),
            "owner_sha256": digest((folder / "owner.json").read_bytes()),
            "image_sha256": digest(image), "source_sha256": digest(source),
            "output_sha256": digest(output_bytes), "workspace_sha256": digest(workspace),
            "native_entry_completed": True, "original_owner_completed": True,
            "native_elapsed_ns": result["native_elapsed_ns"],
            "wall_limit_seconds": WALL_SECONDS, "cleanup_limit_seconds": CLEANUP_SECONDS}
        _json(folder / "accepted-call.json", row)
        return returned, output_bytes, workspace, row

    def run_fixed_chain(self, output_directory):
        """One original-object entry, two descendants, then three real inputs."""
        self._check()
        require(not self.used, "this original operator selection has already been consumed")
        self.used = True
        path = Path(output_directory)
        from .hia_agent_contract import ROOT
        require(path.is_absolute() and ".." not in path.parts and path.parent.resolve() == path.parent
                and not path.exists() and not path.is_symlink() and not path.is_relative_to(ROOT.resolve()),
                "a fresh absolute private output directory is required")
        path.mkdir(mode=0o700)
        directory = _OutputDirectory(path)
        report = {"schema": SCHEMA, "status": "STARTED", "profile": PROFILE,
            "original_subject": deepcopy(self.references), "installation": json.loads(self.installation),
            "original_build_sha256": digest(self.record), "compiler_core": deepcopy(self.core),
            "object_binding": deepcopy(self.object_binding), "calls": [], "attempted_calls": [],
            "compiler_object_entry_executed": False, "descendant_compiler_executed": False,
            "fixed_consumer_output_observed": False, "public_borrowed_export_added": False,
            "ordinary_execute_or_adopt_enabled": False, "machine_refinement_proved": False,
            "production_deployed": False, "scope": "finite operator-owned development compiler service"}
        # The complete finite oracle is committed before any target entry.
        # This is source-level preparation, not evidence that an entry ran.
        oracle = [{"input_sha256": digest(data), "input_bytes": len(data),
                   "expected_u32": _reference(data),
                   "expected_output_hex": bytes([_reference(data) & 255]).hex(),
                   "expected_workspace_hex": bytes([_reference(data) & 255]).hex()} for data in _CASES]
        oracle_raw = wire({"consumer_source_sha256": CONSUMER_SHA256, "cases": oracle}) + b"\n"
        _write(path / "oracle.json", oracle_raw)
        report["fixed_oracle_sha256"] = digest(oracle_raw)
        _json(path / "started.json", report)
        self._running = True
        try:
            images = []
            image, mode = self.object_bytes, "compiler-object-slots"
            for label in ("G1", "G2"):
                directory.check()
                report["attempted_calls"].append(label)
                report["compiler_object_entry_executed" if label == "G1" else
                       "descendant_compiler_executed"] = None
                count, raw, _workspace, row = self._call(path, label, image, self.source, mode=mode, role="compiler")
                report["calls"].append(row)
                report["compiler_object_entry_executed" if label == "G1" else
                       "descendant_compiler_executed"] = True
                require(0 < count <= CAPACITY and raw[count:] == b"\xa5" * (CAPACITY - count),
                        "native compiler did not produce one bounded complete image")
                image = raw[:count]
                require(digest(image) == self.cold_image_sha256,
                        "actual successor differs from the source-bound complete cold compiler")
                _write(path / (label + ".image.bin"), image)
                images.append(image)
                mode = "flat-three-buffer"
            require(images[0] == images[1], "complete successor fixed point differs")
            report["attempted_calls"].append("consumer-build")
            count, raw, _workspace, row = self._call(path, "consumer-build", image,
                self.consumer_source, mode="flat-three-buffer", role="compiler")
            report["calls"].append(row)
            require(0 < count <= CAPACITY and raw[count:] == b"\xa5" * (CAPACITY - count),
                    "descendant compiler did not produce the complete fixed consumer")
            consumer_image = raw[:count]
            self._generated_consumer = consumer_image
            _write(path / "consumer.image.bin", consumer_image)
            observations = []
            report["consumer_observations"] = observations
            for index, data in enumerate(_CASES):
                report["attempted_calls"].append("consumer-" + str(index))
                report["fixed_consumer_output_observed"] = None
                result, out, workspace, row = self._call(path, "consumer-" + str(index),
                    consumer_image, data, mode="flat-three-buffer", role="consumer")
                report["calls"].append(row)
                expected = oracle[index]["expected_u32"]
                observations.append({"input_sha256": digest(data), "input_bytes": len(data),
                    "expected_u32": expected, "actual_u32": result,
                    "output_hex": out.hex(), "workspace_hex": workspace.hex()})
                report["fixed_consumer_output_observed"] = True
                require(result == expected and out == workspace == bytes([expected & 255]),
                        "actual fixed consumer differs from the independent mathematical oracle")
            self._check()
            directory.check()
            require(self._next_step == 6 and len(report["calls"]) == 6 and len(observations) == 3,
                    "original finite compiler-service observation denominator differs")
            report.update(status="PASS", fixed_consumer_output_observed=True,
                all_fixed_consumer_outputs_match=True,
                generation_sha256=[digest(value) for value in images],
                consumer_image_sha256=digest(consumer_image), consumer_observations=observations,
                target_call_count=6, compiler_target_calls=3, consumer_target_calls=3,
                source_and_original_receipt_rechecked=True)
            return deepcopy(report)
        except BaseException as error:
            report.update(status="HOLD", error={"type": type(error).__name__, "message": str(error)})
            raise
        finally:
            self._running = False
            self._generated_consumer = None
            try:
                directory.check()
                _json(directory.anchor / "result.json", report)
            finally:
                directory.close()


@contextmanager
def compiler_object_service_scope(service, *, operator_profile, context, candidate,
                                  native_artifact, build_receipt):
    """An embedding-operator selection; no environment or tool-argument route."""
    require(operator_profile == PROFILE and type(operator_profile) is str and _ACTIVE.get() is None,
            "one explicit operator compiler-service profile is required")
    selected = _CompilerService(service, {"context": context, "candidate": candidate,
        "native_artifact": native_artifact, "build_receipt": build_receipt})
    token = _ACTIVE.set(selected)
    try:
        selected._check()
        yield selected
    finally:
        try:
            selected._check()
        finally:
            selected.live = False
            _ACTIVE.reset(token)
