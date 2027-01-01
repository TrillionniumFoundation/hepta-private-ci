"""Explicit M3-produced HIA Core admission with independent build provenance.

The M3 selector remains unchanged. This outer development profile references
the original M3 installation and its unmodified lineage. Retained guarded
buffers describe completed observations; copies never restore original custody.
"""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
import os
from pathlib import Path
import threading
from uuid import uuid4

from . import hia_module_compiler_v9_generation_producer as generation
from . import hia_module_compiler_v9_core_producer as core_policy
from .hia_program_selfhost import SelfhostBuildRejected
from .hia_producer_scope_state import COMPILER_PRODUCER

module, core, helpers = generation.module, core_policy.core, core_policy.helpers
ROOT, LIMIT = module.ROOT, module.LIMIT
SCHEMA = "hepta.audit.current-v9-generation-native-core-installation.v1"
PROFILE = "hia.current-v9-generational-module-native-core-compiler-linux-x86_64.v1"
WORKER_PROFILE = "module-built-classic-v9-generational-native-core-object-development-v1"
SOURCE_SCHEMA = "hepta.audit.current-v9-generation-native-core-source-map.v1"
BUILD_SCHEMA = "hepta.audit.current-v9-generation-native-core-build.v1"
REQUEST_SCHEMA = "hepta.audit.current-v9-generation-native-core-request.v1"
NATIVE_SCHEMA = "hepta.audit.current-v9-generation-native-core-native.v1"
MANIFEST_NAME = "module-generation-core-manifest.json"
BUILDER = "experiments/hia_compiler_modules_v9_generations/build_core_profile.py"
CORE_SOURCE, CORE_SOURCE_SHA = core_policy.CORE_SOURCE, core_policy.CORE_SOURCE_SHA
CALL_NAME = "m3-compile-core-admission"
STORAGE_FILES = tuple("owned-cfg-" + CALL_NAME + "-" + role + ".bin" for role in ("output", "workspace"))
FILES = tuple(sorted(("core-source-map.json", "core-helpers.json", "core-admission.manifest.json",
    "core-admission.image.bin", "core-admission.input.bin", "core-build.json", "core-request.json",
    "core-native.json", "core-owner.json", "core-process-request.json", *STORAGE_FILES)))
MANIFEST_KEYS = frozenset(("schema", "profile", "target", "qualification", "scope", "checkout",
    "source_map_sha256", "module_manifest", "module_manifest_pin", "files"))
OBSERVATION_SCHEMA = core_policy.OBSERVATION_SCHEMA
wire, canonical, decode, digest, same = generation.wire, generation.wire, generation.decode, generation.digest, generation.same
validate_observation, helper_value = core_policy.validate_observation, core_policy.helper_value


def require(value, message):
    if not value:
        raise SelfhostBuildRejected("E_HIA_MODULE_GENERATION_CORE_INSTALLATION", message)


def scope():
    return {"default_selected": False, "release_qualified": False, "execution_authority": False,
        "primitive_schemas": ["hepta.hia.program.v8", "hepta.hia.program.v9"],
        "core_declarations_and_body_policy": "selected M3-produced HIA whole primitive Core owner",
        "native_core_helpers": 1, "baseline_m0_native_build_calls": 38,
        "generation_native_calls": 175, "generation_installation_native_calls": 16,
        "core_native_compile_calls": 1, "core_native_compile_wall_seconds": 20,
        "core_native_compile_cpu_seconds": 10, "core_native_compile_address_bytes": 256 << 20,
        "core_native_compile_stack_bytes": 8 << 20, "cleanup_seconds": 3,
        "output_kinds": ["object"], "codegen_kinds": ["canonical"],
        "hosted_boundaries": ["strict decode", "bounded snapshots", "normalization",
            "VerifiedProgram custody", "scratch allocation", "process ownership", "publication", "worker journal"],
        "original_generation_records_rewritten": False,
        "retained_observation_restores_physical_custody": False,
        "whole_worker_self_hosted": False, "general_refinement_proved": False,
        "full_cold_qualification_inherited": False, "worker_complete_compiler_object_executions": 0}


def capture_sources():
    raw, captures = generation.capture_sources()
    files = decode(raw)["files"]
    required = {CORE_SOURCE, BUILDER, "hepta/hia_module_compiler_v9_generation_core_producer.py",
        "experiments/hia_compiler_modules_v9_generations/run_core_controls.py",
        "experiments/hia_compiler_modules_v9_generations/run_core_worker_qualification.py",
        "tests/test_hia_module_compiler_v9_generation_core.py", "docs/HIA_M3_NATIVE_CORE_COMPOSITION.md"}
    require(required <= set(files) and files[CORE_SOURCE]["sha256"] == CORE_SOURCE_SHA,
            "complete M3 Core selector/builder/control/source closure required")
    result = wire({"schema": SOURCE_SCHEMA, "files": files})
    require(len(result) <= LIMIT, "M3 Core source map exceeds its original bound")
    return result, captures


def read_artifact(path):
    return module._read(path, LIMIT + 32 if Path(path).name in STORAGE_FILES else LIMIT)


def capture_original(path, maximum=LIMIT):
    from experiments.hia_compiler_modules_v5_workspace.owner_selection import capture_file
    return capture_file(path, maximum)


def original_pin(item):
    return {"bytes": len(item.raw), "sha256": digest(item.raw), "identity": list(item.identity)}


def check_original(path, pin, maximum=LIMIT):
    item = capture_original(path, maximum)
    generation.pin_matches(pin, item.raw)
    require(same(pin, original_pin(item)), "original nine-field Core input or M3 custody changed")
    item.recheck()
    return item


def check_header(value):
    require(type(value) is dict and set(value) == MANIFEST_KEYS and value["schema"] == SCHEMA and
            value["profile"] == PROFILE and value["target"] == module.TARGET and
            value["qualification"] == "development" and same(value["scope"], scope()) and
            module._digest(value["source_map_sha256"]) and
            type(value["module_manifest"]) is str and type(value["module_manifest_pin"]) is dict and
            type(value["files"]) is dict and set(value["files"]) == set(FILES),
            "closed explicit M3 native Core development composition required")


def selected_m3_products(selected, *, physical=False):
    """Name the admitted M3 stage, even when M2 and M3 have equal machine bytes."""
    folder = selected.base_path.parent
    admission_raw = module._read(folder / "generation.m3-modules.admission.json", LIMIT).raw
    admission = decode(admission_raw)
    require(admission["stage"] == "m3-modules" and admission["status"] == "ADMITTED" and
            digest(admission_raw) == selected.generation["m3_admission_sha256"],
            "exact admitted M3 module predecessor required")
    names = generation.stage_products("modules")
    require(set(admission["artifacts"]) == set(names), "closed M3 candidate product inventory required")
    products, originals = {}, []
    actual = generation.canonical_external_directory(selected.value["generation_root"]) / "m3-modules"
    for name in names:
        raw = module._read(folder / ("generation.m3-modules." + name), LIMIT).raw
        pin = admission["artifacts"][name]
        generation.pin_matches(pin, raw)
        products[name] = raw
        if physical:
            item = check_original(actual / name, pin)
            require(item.raw == raw, "actual M3 candidate differs from its admitted retained bytes")
            originals.append(item)
    require(products["compiled.linked"] == products["compiled.elf"] + products["compiled.abi"] and
            digest(products["compiled.elf"]) == module.IMAGE_SHA and
            digest(products["compiled.linked"]) == module.PAYLOAD_SHA,
            "actual M3 linked image and descriptor differ")
    return products, deepcopy(admission["artifacts"]), tuple(originals)


def request_value(selected, module_path, module_pin, source_raw, source_pin, *, interrupted):
    require(type(interrupted) is bool, "explicit controlled interruption boolean required")
    _products, pins, _originals = selected_m3_products(selected)
    return {"schema": REQUEST_SCHEMA, "root": str(ROOT), "checkout": deepcopy(selected.checkout),
        "source_map_sha256": digest(source_raw), "module_manifest": str(module_path),
        "module_manifest_pin": deepcopy(module_pin), "generation": deepcopy(selected.generation),
        "m3_candidate_pins": pins, "core_source_pin": deepcopy(source_pin),
        "controlled_interrupt": interrupted}


def check_native(native, request, request_raw, process_request, files):
    require(type(native) is dict and set(native) == {"schema", "stage", "request_sha256",
            "module_manifest_pin", "generation", "m3_candidate_pins", "core_source_pin", "entry",
            "compiler_image_sha256", "compiler_payload_sha256", "observations", "completed_native_calls",
            "source_unchanged"} and native["schema"] == NATIVE_SCHEMA and
            native["stage"] == "m3-core-admission-compile" and native["request_sha256"] == digest(request_raw) and
            native["source_unchanged"] is True and type(native["completed_native_calls"]) is int and
            native["completed_native_calls"] == 1 and type(native["observations"]) is list and
            len(native["observations"]) == 1 and all(same(native[k], request[k]) for k in
                ("module_manifest_pin", "generation", "m3_candidate_pins", "core_source_pin")),
            "one complete actual M3 Core compiler invocation required")
    module.check_entry(native["entry"])
    require(native["compiler_image_sha256"] == module.IMAGE_SHA and
            native["compiler_payload_sha256"] == module.PAYLOAD_SHA,
            "Core compiler must be the actual selected M3 linked image")
    image, source = files["core-admission.image.bin"], files["core-admission.input.bin"]
    require(0 < len(image) <= LIMIT and digest(source) == CORE_SOURCE_SHA,
            "complete original Core owner source and bounded actual output required")
    generation.pin_matches(request["core_source_pin"], source)
    row = native["observations"][0]
    expected_row = {"name", "core_u32", "C_status", "ABI", "source_sha256", "output_sha256",
        "workspace_sha256", "output_storage", "workspace_storage", "output_identity", "workspace_identity",
        "source_unchanged", "slots_unchanged", "guards_unchanged", "actual_backings_disjoint",
        "Core_result_zero_extended_u32", "image_sha256", "native_started_ns", "native_finished_ns"}
    require(type(row) is dict and set(row) == expected_row, "closed original compiler observation required")
    module.check_classic_call(row, CALL_NAME, module.IMAGE_SHA, CORE_SOURCE_SHA, slot=True, product=image)
    generation.check_storage_sizes(row, LIMIT, LIMIT)
    generation.call_interval(row, process_request)
    for name, role in zip(STORAGE_FILES, ("output", "workspace"), strict=True):
        raw = files[name]
        require(len(raw) == LIMIT + 32 and raw[:16] == b"\xa7" * 16 and raw[-16:] == b"\x7a" * 16 and
                digest(raw[16:-16]) == row[role + "_sha256"],
                "complete original Core compiler guarded output or workspace differs")
    output = files[STORAGE_FILES[0]][16:-16]
    require(output[:len(image)] == image and output[len(image):] == b"\xa5" * (LIMIT - len(image)),
            "Core image must be the actual M3 output prefix with its untouched complete tail")
    return row


def check_core_build(files, selected, module_path, module_pin, source_raw, *, interrupted=False, original_captures=None):
    source_map = decode(source_raw)["files"]
    proof, request, native = (decode(files[name]) for name in ("core-build.json", "core-request.json", "core-native.json"))
    require(type(proof) is dict and set(proof) == {"schema", "status", "checkout", "scope",
            "source_map_sha256", "builder_sha256", "module_manifest_pin", "generation", "request_sha256",
            "native_sha256", "owner", "native_artifact_pins", "original_generation_native_calls_reconciled",
            "original_installation_native_calls_reconciled", "core_native_calls_reconciled",
            "original_guarded_storage_reconciled_after_ECHILD", "source_unchanged",
            "physical_custody_restored_by_publication"} and proof["schema"] == BUILD_SCHEMA and
            proof["status"] == ("CONTROLLED_INTERRUPTION_OBSERVED_NOT_ADMITTED" if interrupted
                                else "CURRENT_M3_NATIVE_CORE_BUILD_PASS") and
            same(proof["checkout"], selected.checkout) and same(proof["scope"], scope()) and
            proof["source_map_sha256"] == digest(source_raw) and
            proof["builder_sha256"] == source_map[BUILDER]["sha256"] and
            same(proof["module_manifest_pin"], module_pin) and same(proof["generation"], selected.generation) and
            proof["request_sha256"] == digest(files["core-request.json"]) and
            proof["native_sha256"] == digest(files["core-native.json"]) and
            all(type(proof[k]) is int and proof[k] == n for k, n in (
                ("original_generation_native_calls_reconciled", 175),
                ("original_installation_native_calls_reconciled", 16), ("core_native_calls_reconciled", 1))) and
            proof["original_guarded_storage_reconciled_after_ECHILD"] is True and proof["source_unchanged"] is True and
            proof["physical_custody_restored_by_publication"] is False,
            "M3 Core build provenance must retain its independent completed owner and original M3 lineage")
    require(type(request) is dict and "core_source_pin" in request and
            same(request, request_value(selected, module_path, module_pin, source_raw,
                                        request["core_source_pin"], interrupted=interrupted)),
            "original M3 Core request differs")
    source = check_original(ROOT / CORE_SOURCE, request["core_source_pin"], module.SOURCE_FILE_LIMIT)
    require(source.raw == files["core-admission.input.bin"], "Core input differs from its original source custody")
    process_request = generation.validate_native_owner(proof["owner"], files["core-owner.json"],
        files["core-process-request.json"], interrupted=interrupted)
    folder = generation.canonical_external_directory(process_request["cwd"])
    require(folder.name == "native", "original bounded M3 Core working directory required")
    generation.expect_process(process_request, ["-I", "-S", "-B", str(ROOT / BUILDER),
        "--output", str(folder), "--child", "--request-sha256", digest(files["core-request.json"])], folder)
    aliases = {"core-request.json": "request.json", "core-native.json":
        "interrupted-core.json" if interrupted else "native-result.json", "core-owner.json": "owner.json",
        "core-process-request.json": "owner.json.request.json", "core-admission.input.bin": "core-admission.input.bin",
        "core-admission.image.bin": "core-admission.image.bin", **{name: name for name in STORAGE_FILES}}
    require(type(proof["native_artifact_pins"]) is dict and set(proof["native_artifact_pins"]) == set(aliases),
            "closed original nine-field Core native artifact pins required")
    for name, actual_name in aliases.items():
        item = check_original(folder / actual_name, proof["native_artifact_pins"][name],
                              LIMIT + 32 if name in STORAGE_FILES else LIMIT)
        require(item.raw == files[name], "retained Core native artifact differs from its original physical file")
        if original_captures is not None:
            original_captures.append(item)
    check_native(native, request, files["core-request.json"], process_request, files)
    manifest = decode(files["core-admission.manifest.json"])
    require(same(manifest, {"schema": core.SCHEMA, "source_sha256": CORE_SOURCE_SHA,
            "image_path": "core-admission.image.bin", "image_sha256": digest(files["core-admission.image.bin"]),
            "compiler_sha256": native["compiler_image_sha256"]}),
            "Core manifest must name this actual M3 compilation, without cold-origin substitution")
    require(files["core-helpers.json"] == wire(helper_value(digest(files["core-admission.manifest.json"]))),
            "M3 composition must select exactly its single actual HIA Core helper")
    return manifest


class ModuleV9GenerationCoreSelection:
    def __init__(self, path, expected_sha256):
        path = Path(path)
        require(path.is_absolute() and path.resolve(strict=True) == path and path.name == MANIFEST_NAME and
                path.parent.name == "installation-files" and ROOT not in path.parents,
                "only a completed external atomic M3 Core installation is selectable")
        require(module._digest(expected_sha256), "exact M3 Core composition pin required")
        manifest = module._read(path, module.MANIFEST_LIMIT)
        require(digest(manifest.raw) == expected_sha256, "M3 Core composition differs from operator pin")
        value = decode(manifest.raw)
        check_header(value)
        self.root, self.value, self.sha256 = path.parent, value, expected_sha256
        self.module_path = Path(value["module_manifest"])
        require(self.module_path.is_absolute() and self.module_path.resolve(strict=True) == self.module_path,
                "original canonical M3 manifest required")
        original = check_original(self.module_path, value["module_manifest_pin"], module.MANIFEST_LIMIT)
        self.originals = [original]
        self.module_selection = generation.ModuleV9GenerationSelection(
            self.module_path, value["module_manifest_pin"]["sha256"])
        require(same(value["checkout"], self.module_selection.checkout), "M3 Core and original M3 source HEAD/root differ")
        self.snapshots = [(manifest, module.MANIFEST_LIMIT)]
        files = {}
        for name in FILES:
            item = read_artifact(path.parent / name)
            require(same(value["files"][name], {"bytes": len(item.raw), "sha256": digest(item.raw)}),
                    "M3 Core artifact differs: " + name)
            files[name] = item.raw
            self.snapshots.append((item, LIMIT + 32 if name in STORAGE_FILES else LIMIT))
        require(sum(len(raw) for raw in files.values()) <= 8 << 20, "closed M3 Core package exceeds its bound")
        source_raw, captures = capture_sources()
        require(files["core-source-map.json"] == source_raw and value["source_map_sha256"] == digest(source_raw),
                "complete current M3 Core source closure differs")
        self.snapshots.extend((item, module.SOURCE_FILE_LIMIT) for item in captures)
        self.core_manifest = check_core_build(files, self.module_selection, self.module_path,
                                              value["module_manifest_pin"], source_raw, original_captures=self.originals)
        _products, _pins, candidate_captures = selected_m3_products(self.module_selection, physical=True)
        self.originals.extend(candidate_captures)
        source_pin = decode(files["core-request.json"])["core_source_pin"]
        self.originals.append(check_original(ROOT / CORE_SOURCE, source_pin, module.SOURCE_FILE_LIMIT))
        self.core_manifest_path, self.helper_path = path.parent / "core-admission.manifest.json", path.parent / "core-helpers.json"
        self.helper_sha256 = digest(files["core-helpers.json"])
        self._preimage = wire({"manifest": value, "core": self.core_manifest})
        self.check()

    def check(self):
        self.module_selection.check()
        require(wire({"manifest": self.value, "core": self.core_manifest}) == self._preimage,
                "M3 Core composition metadata changed")
        generation.check_snapshots(self.snapshots)
        for item in self.originals:
            item.recheck()

    def _identity_fields(self, module_identity):
        return deepcopy({"schema": SCHEMA, "profile": PROFILE, "manifest_sha256": self.sha256,
            "source_map_sha256": self.value["source_map_sha256"],
            "module_installation": module_identity, "native_helpers_sha256": self.helper_sha256,
            "core_admission": {"schema": core.SCHEMA,
                "manifest_sha256": self.value["files"]["core-admission.manifest.json"]["sha256"],
                "source_sha256": CORE_SOURCE_SHA, "image_sha256": self.core_manifest["image_sha256"],
                "compiler_sha256": self.core_manifest["compiler_sha256"]},
            "qualification": "development", "scope": scope()})

    def identity(self):
        self.check()
        return self._identity_fields(self.module_selection.identity())


class ModuleV9GenerationCoreProducer(core_policy.ModuleV9CoreProducer):
    """Reuse only per-admission observation/ownership, with a new outer selector."""
    def __init__(self, manifest, manifest_sha256):
        self.composition = ModuleV9GenerationCoreSelection(manifest, manifest_sha256)
        self.module_selection = self.composition.module_selection
        module.SelfhostProducer.__init__(self, self.module_selection.base_path,
                                        self.module_selection.value["compiler_manifest_sha256"])
        self.binding, self.core_image = None, None
        self.owner = (os.getpid(), threading.get_ident())
        self.observation_scope, self.sequence = uuid4().hex, 0


@contextmanager
def module_compiler_v9_generation_core_scope(manifest, manifest_sha256):
    require(COMPILER_PRODUCER.get() is None, "another compiler producer is already selected")
    producer = ModuleV9GenerationCoreProducer(manifest, manifest_sha256)
    with helpers.native_helpers_scope(str(producer.composition.helper_path),
                                      producer.composition.helper_sha256) as binding:
        producer.bind(binding)
        token = COMPILER_PRODUCER.set(producer)
        try:
            yield producer
            producer.check_selection()
        finally:
            COMPILER_PRODUCER.reset(token)
