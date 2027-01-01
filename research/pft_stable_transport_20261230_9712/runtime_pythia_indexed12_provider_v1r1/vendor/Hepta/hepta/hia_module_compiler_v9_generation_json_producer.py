"""Explicit actual-M3 JSON intake composition over the original M3 Core owner.

The existing M3 Core selector remains unchanged. This outer installation adds
two privately mapped JSON owners and original bounded construction evidence.
It does not expose JSON environment selectors or grant target execution.
"""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
import time

from . import hia_module_compiler_v9_generation_core_producer as core_install
from .hia_module_core_json_intake import PROFILE, private_owner_scope, validate_intake
from .hia_producer_scope_state import COMPILER_PRODUCER
from .hia_program_selfhost import SelfhostBuildRejected

module, generation, helpers = core_install.module, core_install.generation, core_install.helpers
ROOT, LIMIT = module.ROOT, module.LIMIT
SCHEMA = "hepta.audit.current-v9-generation-native-json-core-installation.v1"
WORKER_PROFILE = "module-built-classic-v9-generational-native-json-core-object-development-v1"
SOURCE_SCHEMA = "hepta.audit.current-v9-generation-native-json-core-source-map.v1"
BUILD_SCHEMA = "hepta.audit.current-v9-generation-native-json-core-build.v1"
REQUEST_SCHEMA = "hepta.audit.current-v9-generation-native-json-core-request.v1"
NATIVE_SCHEMA = "hepta.audit.current-v9-generation-native-json-core-native.v1"
DESCRIPTOR_SCHEMA = "hepta.hia.m3-private-json-owners.v1"
MANIFEST_NAME = "module-generation-json-core-manifest.json"
BUILDER = "experiments/hia_compiler_modules_v9_generations/build_json_core_profile.py"
ROLES = {
    "json_decode": ("json-decode", "examples/hia_bootstrap/json_decode.hepta", "hepta.hia.json-decode-native.v1"),
    "json_canonical": ("json-canonical", "examples/hia_bootstrap/json_canonical.hepta", "hepta.hia.json-canonical-native.v1"),
}
CALLS = {role: "m3-compile-" + spec[0] for role, spec in ROLES.items()}
STORAGE_FILES = tuple("owned-cfg-" + call + "-" + role + ".bin"
    for call in CALLS.values() for role in ("output", "workspace"))
FILES = tuple(sorted(("json-source-map.json", "private-json-owners.json", "json-build.json",
    "json-request.json", "json-native.json", "json-owner.json", "json-process-request.json",
    *(prefix + suffix for prefix, _source, _schema in ROLES.values()
      for suffix in (".input.bin", ".image.bin", ".manifest.json")), *STORAGE_FILES)))
MANIFEST_KEYS = frozenset(("schema", "profile", "target", "qualification", "scope", "checkout",
    "source_map_sha256", "core_manifest", "core_manifest_pin", "files"))
wire, digest, decode, same = generation.wire, generation.digest, generation.decode, generation.same
capture_original, original_pin, check_original = (core_install.capture_original,
    core_install.original_pin, core_install.check_original)


def require(value, message):
    if not value:
        raise SelfhostBuildRejected("E_HIA_MODULE_GENERATION_JSON_INSTALLATION", message)


def scope():
    return {"default_selected": False, "release_qualified": False, "execution_authority": False,
        "primitive_schemas": ["hepta.hia.program.v8", "hepta.hia.program.v9"],
        "raw_artifact_callers": ["agent_program", "agent_candidate_import"],
        "raw_bytes_limit": 8 << 20, "raw_nodes_limit": 262144, "edit_depth_limit": 128,
        "core_depth_limit": 64, "native_json_owners": 2, "native_core_owners": 1,
        "json_environment_selectors": False,
        "successful_raw_intake_completed_calls": {"json_decode": 3, "json_canonical": 1, "core_admission": 1},
        "baseline_m0_native_build_calls": 38, "generation_native_calls": 175,
        "generation_installation_native_calls": 16, "core_native_compile_calls": 1,
        "json_native_compile_calls": 2, "json_native_compile_wall_seconds": 20,
        "json_native_compile_cpu_seconds": 10, "json_native_compile_address_bytes": 256 << 20,
        "json_native_compile_stack_bytes": 8 << 20, "cleanup_seconds": 3,
        "output_kinds": ["object"], "codegen_kinds": ["canonical"],
        "hosted_boundaries": ["RPC and metadata JSON", "public dict bounded snapshots",
            "UTF-8 API conversion", "foreign object and integer materialization", "structure limits",
            "composite expansion", "VerifiedProgram custody", "scratch allocation", "process ownership",
            "publication", "worker journal"],
        "original_generation_records_rewritten": False, "retained_observation_restores_physical_custody": False,
        "whole_worker_self_hosted": False, "general_refinement_proved": False,
        "full_cold_qualification_inherited": False, "worker_complete_compiler_object_executions": 0}


def capture_sources():
    raw, captures = generation.capture_sources()
    files = decode(raw)["files"]
    required = {BUILDER, "hepta/hia_module_compiler_v9_generation_json_producer.py",
        "hepta/hia_module_core_json_intake.py", "tests/test_hia_module_compiler_v9_generation_json.py",
        "experiments/hia_compiler_modules_v9_generations/run_json_core_controls.py",
        "experiments/hia_compiler_modules_v9_generations/run_json_core_worker_qualification.py",
        "docs/HIA_M3_NATIVE_JSON_CORE_COMPOSITION.md", *(spec[1] for spec in ROLES.values())}
    require(required <= set(files), "complete private JSON selector/builder/control/source closure required")
    result = wire({"schema": SOURCE_SCHEMA, "files": files})
    require(len(result) <= LIMIT, "private JSON source map exceeds the original bound")
    return result, captures


def descriptor(core_selection, manifests):
    return {"schema": DESCRIPTOR_SCHEMA, "target": module.TARGET,
        "json_environment_selectors": False,
        "core_manifest": str(core_selection.core_manifest_path),
        "core_manifest_sha256": core_selection.value["files"]["core-admission.manifest.json"]["sha256"],
        "private_json_owners": {role: {"manifest_path": spec[0] + ".manifest.json",
            "manifest_sha256": digest(manifests[role])} for role, spec in ROLES.items()},
        "compiler_sha256": core_selection.core_manifest["compiler_sha256"]}


def request_value(selected, core_path, core_pin, source_raw, source_pins, *, interrupted):
    require(type(interrupted) is bool, "explicit JSON construction interruption boolean required")
    _products, pins, _originals = core_install.selected_m3_products(selected.module_selection)
    return {"schema": REQUEST_SCHEMA, "root": str(ROOT),
        "checkout": deepcopy(selected.module_selection.checkout), "source_map_sha256": digest(source_raw),
        "core_manifest": str(core_path), "core_manifest_pin": deepcopy(core_pin),
        "generation": deepcopy(selected.module_selection.generation), "m3_candidate_pins": pins,
        "json_source_pins": deepcopy(source_pins), "controlled_interrupt": interrupted}


def check_native(native, request, request_raw, process_request, files, source_map):
    keys = {"schema", "stage", "request_sha256", "core_manifest_pin", "generation", "m3_candidate_pins",
        "json_source_pins", "entry", "compiler_image_sha256", "compiler_payload_sha256", "observations",
        "completed_native_calls", "source_unchanged"}
    require(type(native) is dict and set(native) == keys and native["schema"] == NATIVE_SCHEMA
        and native["stage"] == "m3-json-owners-compile" and native["request_sha256"] == digest(request_raw)
        and native["source_unchanged"] is True and type(native["completed_native_calls"]) is int
        and native["completed_native_calls"] == 2 and type(native["observations"]) is list
        and len(native["observations"]) == 2 and all(same(native[k], request[k]) for k in
            ("core_manifest_pin", "generation", "m3_candidate_pins", "json_source_pins")),
        "two complete actual M3 JSON owner compiler calls required")
    module.check_entry(native["entry"])
    require(native["compiler_image_sha256"] == module.IMAGE_SHA
        and native["compiler_payload_sha256"] == module.PAYLOAD_SHA,
        "JSON owners must be compiled by the actual admitted M3 linked image")
    row_fields = {"name", "core_u32", "C_status", "ABI", "source_sha256", "output_sha256",
        "workspace_sha256", "output_storage", "workspace_storage", "output_identity", "workspace_identity",
        "source_unchanged", "slots_unchanged", "guards_unchanged", "actual_backings_disjoint",
        "Core_result_zero_extended_u32", "image_sha256", "native_started_ns", "native_finished_ns"}
    previous_finish = None
    for (role, (prefix, source_path, _schema)), row in zip(ROLES.items(), native["observations"], strict=True):
        source, image = files[prefix + ".input.bin"], files[prefix + ".image.bin"]
        source_sha = source_map[source_path]["sha256"]
        require(0 < len(image) <= LIMIT and digest(source) == source_sha,
                "complete declared JSON source and bounded actual output required")
        generation.pin_matches(request["json_source_pins"][role], source)
        require(type(row) is dict and set(row) == row_fields, "closed original JSON compiler observation required")
        module.check_classic_call(row, CALLS[role], module.IMAGE_SHA, source_sha, slot=True, product=image)
        generation.check_storage_sizes(row, LIMIT, LIMIT)
        generation.call_interval(row, process_request)
        require(previous_finish is None or previous_finish <= row["native_started_ns"],
                "JSON compiler calls must retain their original sequential time windows")
        previous_finish = row["native_finished_ns"]
        for buffer_role in ("output", "workspace"):
            name = "owned-cfg-" + CALLS[role] + "-" + buffer_role + ".bin"
            raw = files[name]
            require(len(raw) == LIMIT + 32 and raw[:16] == b"\xa7" * 16 and raw[-16:] == b"\x7a" * 16
                and digest(raw[16:-16]) == row[buffer_role + "_sha256"],
                "complete original JSON guarded storage differs")
            if buffer_role == "output":
                require(raw[16:-16] == image + b"\xa5" * (LIMIT - len(image)),
                        "JSON image is not the original M3 output prefix and untouched tail")


def check_build(files, selected, core_path, core_pin, source_raw, *, interrupted=False, original_captures=None):
    source_map = decode(source_raw)["files"]
    proof, request, native = (decode(files[name]) for name in ("json-build.json", "json-request.json", "json-native.json"))
    keys = {"schema", "status", "checkout", "scope", "source_map_sha256", "builder_sha256",
        "core_manifest_pin", "generation", "request_sha256", "native_sha256", "owner", "native_artifact_pins",
        "original_generation_native_calls_reconciled", "original_installation_native_calls_reconciled",
        "original_core_native_calls_reconciled", "json_native_calls_reconciled",
        "original_guarded_storage_reconciled_after_ECHILD", "source_unchanged", "physical_custody_restored_by_publication"}
    require(type(proof) is dict and set(proof) == keys and proof["schema"] == BUILD_SCHEMA
        and proof["status"] == ("CONTROLLED_INTERRUPTION_OBSERVED_NOT_ADMITTED" if interrupted else "CURRENT_M3_NATIVE_JSON_BUILD_PASS")
        and same(proof["checkout"], selected.module_selection.checkout) and same(proof["scope"], scope())
        and proof["source_map_sha256"] == digest(source_raw) and proof["builder_sha256"] == source_map[BUILDER]["sha256"]
        and same(proof["core_manifest_pin"], core_pin) and same(proof["generation"], selected.module_selection.generation)
        and proof["request_sha256"] == digest(files["json-request.json"])
        and proof["native_sha256"] == digest(files["json-native.json"])
        and all(type(proof[k]) is int and proof[k] == n for k, n in (
            ("original_generation_native_calls_reconciled", 175), ("original_installation_native_calls_reconciled", 16),
            ("original_core_native_calls_reconciled", 1), ("json_native_calls_reconciled", 2)))
        and proof["original_guarded_storage_reconciled_after_ECHILD"] is True and proof["source_unchanged"] is True
        and proof["physical_custody_restored_by_publication"] is False,
        "private JSON build requires its original M3/Core lineage and completed bounded owner")
    require(type(request) is dict and "json_source_pins" in request
        and type(request["json_source_pins"]) is dict and set(request["json_source_pins"]) == set(ROLES)
        and same(request, request_value(selected, core_path, core_pin, source_raw,
            request["json_source_pins"], interrupted=interrupted)), "original private JSON construction request differs")
    for role, (prefix, source_path, _schema) in ROLES.items():
        original = check_original(ROOT / source_path, request["json_source_pins"][role], module.SOURCE_FILE_LIMIT)
        require(original.raw == files[prefix + ".input.bin"], "JSON source differs from original source custody")
        if original_captures is not None:
            original_captures.append(original)
    process = generation.validate_native_owner(proof["owner"], files["json-owner.json"],
        files["json-process-request.json"], interrupted=interrupted)
    folder = generation.canonical_external_directory(process["cwd"])
    require(folder.name == "native", "original private JSON construction working directory required")
    generation.expect_process(process, ["-I", "-S", "-B", str(ROOT / BUILDER), "--output", str(folder),
        "--child", "--request-sha256", digest(files["json-request.json"])], folder)
    aliases = {"json-request.json": "request.json", "json-native.json": "interrupted-json.json" if interrupted else "native-result.json",
        "json-owner.json": "owner.json", "json-process-request.json": "owner.json.request.json",
        **{prefix + suffix: prefix + suffix for prefix, _source, _schema in ROLES.values() for suffix in (".input.bin", ".image.bin")},
        **{name: name for name in STORAGE_FILES}}
    require(type(proof["native_artifact_pins"]) is dict and set(proof["native_artifact_pins"]) == set(aliases),
            "closed original nine-field private JSON artifact pins required")
    for name, original_name in aliases.items():
        original = check_original(folder / original_name, proof["native_artifact_pins"][name],
                                  LIMIT + 32 if name in STORAGE_FILES else LIMIT)
        require(original.raw == files[name], "retained JSON artifact differs from original physical file")
        if original_captures is not None:
            original_captures.append(original)
    check_native(native, request, files["json-request.json"], process, files, source_map)
    manifests = {}
    for role, (prefix, source_path, schema) in ROLES.items():
        manifests[role] = files[prefix + ".manifest.json"]
        require(same(decode(manifests[role]), {"schema": schema, "source_sha256": source_map[source_path]["sha256"],
            "image_path": prefix + ".image.bin", "image_sha256": digest(files[prefix + ".image.bin"]),
            "compiler_sha256": native["compiler_image_sha256"]}), "JSON manifest must bind this actual M3 compilation")
    require(files["private-json-owners.json"] == wire(descriptor(selected, manifests)),
            "private JSON owner descriptor differs from its exact three owners")
    return {role: decode(raw) for role, raw in manifests.items()}


class ModuleV9GenerationJsonSelection:
    def __init__(self, path, expected_sha256):
        path = Path(path)
        require(path.is_absolute() and path.resolve(strict=True) == path and path.name == MANIFEST_NAME
            and path.parent.name == "installation-files" and ROOT not in path.parents,
            "only a completed external atomic private JSON installation is selectable")
        require(module._digest(expected_sha256), "exact private JSON outer manifest pin required")
        manifest = module._read(path, module.MANIFEST_LIMIT)
        require(digest(manifest.raw) == expected_sha256, "private JSON outer manifest differs from operator pin")
        value = decode(manifest.raw)
        require(type(value) is dict and set(value) == MANIFEST_KEYS and value["schema"] == SCHEMA
            and value["profile"] == PROFILE and value["target"] == module.TARGET
            and value["qualification"] == "development" and same(value["scope"], scope())
            and module._digest(value["source_map_sha256"]) and type(value["core_manifest"]) is str
            and type(value["core_manifest_pin"]) is dict and type(value["files"]) is dict
            and set(value["files"]) == set(FILES), "closed explicit private JSON development installation required")
        self.root, self.value, self.sha256 = path.parent, value, expected_sha256
        self.core_path = Path(value["core_manifest"])
        require(self.core_path.is_absolute() and self.core_path.resolve(strict=True) == self.core_path,
                "original canonical M3 Core installation required")
        original = check_original(self.core_path, value["core_manifest_pin"], module.MANIFEST_LIMIT)
        self.originals = [original]
        self.core_selection = core_install.ModuleV9GenerationCoreSelection(self.core_path, value["core_manifest_pin"]["sha256"])
        self.module_selection = self.core_selection.module_selection
        require(same(value["checkout"], self.module_selection.checkout), "private JSON/Core/M3 source HEAD and root differ")
        self.compiler_sha256 = self.core_selection.core_manifest["compiler_sha256"]
        self.helper_sha256 = self.core_selection.helper_sha256
        self.snapshots = [(manifest, module.MANIFEST_LIMIT)]
        files = {}
        for name in FILES:
            maximum = LIMIT + 32 if name in STORAGE_FILES else LIMIT
            item = module._read(path.parent / name, maximum)
            require(same(value["files"][name], {"bytes": len(item.raw), "sha256": digest(item.raw)}),
                    "private JSON installed artifact differs: " + name)
            files[name] = item.raw
            self.snapshots.append((item, maximum))
        require(sum(map(len, files.values())) <= 8 << 20, "private JSON package exceeds its fixed bound")
        source_raw, _captures = capture_sources()
        require(files["json-source-map.json"] == source_raw and value["source_map_sha256"] == digest(source_raw),
                "private JSON source closure differs")
        # The original Core selector already captures and rechecks this identical
        # complete file roster. Only the outer source-map schema is different.
        core_source = module._read(self.core_selection.root / "core-source-map.json", LIMIT).raw
        require(same(decode(core_source)["files"], decode(source_raw)["files"]),
                "private JSON and original M3 Core source rosters differ")
        self.json_manifests = check_build(files, self.core_selection, self.core_path, value["core_manifest_pin"],
            source_raw, original_captures=self.originals)
        self._preimage = wire({"manifest": value, "json": self.json_manifests, "compiler_sha256": self.compiler_sha256})
        self.check()

    def check_json_files(self):
        require(wire({"manifest": self.value, "json": self.json_manifests, "compiler_sha256": self.compiler_sha256}) == self._preimage,
                "private JSON selection metadata changed")
        generation.check_snapshots(self.snapshots)
        for original in self.originals:
            original.recheck()

    def check(self):
        self.core_selection.check()
        self.check_json_files()

    def owner_identities(self):
        result = {"compiler_sha256": self.compiler_sha256}
        core = self.core_selection
        result["core_admission_identity"] = {"schema": core_install.core.SCHEMA, "host": "linux-x86_64-lp64",
            "manifest_path": str(core.core_manifest_path),
            "manifest_sha256": core.value["files"]["core-admission.manifest.json"]["sha256"],
            "source_sha256": core.core_manifest["source_sha256"],
            "image_path": str(core.root / core.core_manifest["image_path"]),
            "image_sha256": core.core_manifest["image_sha256"], "compiler_sha256": self.compiler_sha256}
        for role, (prefix, _source, _schema) in ROLES.items():
            manifest = self.json_manifests[role]
            result[role + "_identity"] = {"schema": manifest["schema"], "host": "linux-x86_64-lp64",
                "manifest_path": str(self.root / (prefix + ".manifest.json")),
                "manifest_sha256": self.value["files"][prefix + ".manifest.json"]["sha256"],
                "source_sha256": manifest["source_sha256"], "image_path": str(self.root / manifest["image_path"]),
                "image_sha256": manifest["image_sha256"], "compiler_sha256": manifest["compiler_sha256"]}
        return deepcopy(result)

    def _identity_fields(self, core_identity):
        return deepcopy({"schema": SCHEMA, "profile": PROFILE, "manifest_sha256": self.sha256,
            "source_map_sha256": self.value["source_map_sha256"], "qualification": "development", "scope": scope(),
            "native_core_installation": core_identity,
            "private_json_owner_descriptor_sha256": self.value["files"]["private-json-owners.json"]["sha256"],
            "owner_binding": self.owner_identities()})

    def identity(self):
        self.check()
        return self._identity_fields(self.core_selection.identity())


class ModuleV9GenerationJsonProducer(core_install.ModuleV9GenerationCoreProducer):
    native_core_json_intake = True

    def __init__(self, manifest, manifest_sha256):
        self.json_composition = ModuleV9GenerationJsonSelection(manifest, manifest_sha256)
        self.json_owner = None
        # Reuse the exact original Core selection object, including its custody.
        self.composition = self.json_composition.core_selection
        self.module_selection = self.composition.module_selection
        module.SelfhostProducer.__init__(self, self.module_selection.base_path,
                                        self.module_selection.value["compiler_manifest_sha256"])
        import os, threading
        from uuid import uuid4
        self.binding, self.core_image = None, None
        self.owner = (os.getpid(), threading.get_ident())
        self.observation_scope, self.sequence = uuid4().hex, 0

    def check_selection(self):
        require(self.composition is self.json_composition.core_selection
            and self.module_selection is self.json_composition.module_selection,
            "private JSON composition child selection changed")
        super().check_selection()
        self.json_composition.check_json_files()
        if self.json_owner is not None:
            self.json_owner.check_state()

    def description(self):
        # Keep every original source/package/custody and mapped-owner check at
        # both boundaries. Assemble detached nested fields inside that scope;
        # each identity copy need not re-admit the same complete child closure.
        self.check_selection()
        value = module.SelfhostProducer.description(self)
        module_identity = self.module_selection._identity_fields()
        core_identity = self.composition._identity_fields(module_identity)
        value.update(module_installation=module_identity, native_core_installation=core_identity,
            native_json_installation=self.json_composition._identity_fields(core_identity))
        self.check_selection()
        return value

    def check_raw_core_intake(self, observation, raw, program, artifact_ref):
        from .hia_agent_store import reject
        self.check_selection()
        try:
            self.require_core(program)
            validate_intake(observation, raw, program.canonical_bytes, artifact_ref,
                            self.json_composition.owner_identities())
        except (ValueError, SelfhostBuildRejected) as exc:
            reject("E_HIA_RECEIPT_BINDING", str(exc), "verification")

    def build(self, program, output, **kwargs):
        deadline = time.monotonic() + kwargs["timeout_seconds"]
        result = super().build(program, output, **kwargs)
        result["native_json_installation"] = self.json_composition.identity()
        require(time.monotonic() < deadline, "private JSON composition exhausted the original compiler deadline")
        return result

    def check_receipt(self, receipt, program, data):
        super().check_receipt(receipt, program, data)
        require(same(receipt.get("native_json_installation"), self.json_composition.identity()),
                "compiler receipt belongs to another private JSON composition")


@contextmanager
def module_compiler_v9_generation_json_scope(manifest, manifest_sha256):
    require(COMPILER_PRODUCER.get() is None, "another compiler producer is selected")
    producer = ModuleV9GenerationJsonProducer(manifest, manifest_sha256)
    # The original single-Core bundle is unchanged. The two JSON owners are
    # private mappings and never enter NativeHelpersBinding.selections.
    with helpers.native_helpers_scope(str(producer.composition.helper_path), producer.composition.helper_sha256) as binding:
        producer.bind(binding)
        token = COMPILER_PRODUCER.set(producer)
        try:
            with private_owner_scope(producer):
                yield producer
                producer.check_selection()
        finally:
            COMPILER_PRODUCER.reset(token)
