"""Explicit current-source M3 compiler installation; the original selector is unchanged.

This development profile binds unmodified generation observations to a separate
actual installation stage. Published copies do not restore original inode
custody; publication reconciles the original guarded files after ECHILD.
The installed producer remains object-only.
"""
from __future__ import annotations
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import stat
import struct
import subprocess
from . import hia_module_compiler_v9_producer as module
from .hia_producer_scope_state import COMPILER_PRODUCER
from .hia_program_selfhost import SelfhostBuildRejected, _Selection, manifest_value

ROOT = module.ROOT
SCHEMA = "hepta.audit.current-v9-generation-worker-installation.v1"
PROFILE = "hia.current-v9-generational-module-compiler-linux-x86_64.v1"
WORKER_PROFILE = "module-built-classic-v9-generational-object-development-v1"
SOURCE_SCHEMA = "hepta.audit.current-v9-generation-installation-source-map.v1"
BUILD_SCHEMA = "hepta.audit.current-v9-generation-installation-build.v1"
REQUEST_SCHEMA = "hepta.audit.current-v9-generation-installation-request.v1"
NATIVE_SCHEMA = "hepta.audit.current-v9-generation-installation-native.v1"
GEN_SCHEMA = "hepta.audit.installed-v9-generations.v2"
GEN_PROFILE = "hia.experimental-installed-v9-generations.v2"
MANIFEST_NAME = "module-generation-manifest.json"
SOURCE_EXTRA = (
    "experiments/hia_compiler_modules_v9_generations/run.py",
    "experiments/hia_compiler_modules_v9_generations/build_installation.py",
    "experiments/hia_compiler_modules_v9_generations/README.md",
    "tests/test_hia_module_compiler_v9_generations.py",
    "tests/test_hia_module_compiler_v9_generation_installation.py",
    "experiments/hia_compiler_modules_v9_generations/run_worker_qualification.py",
)
IMPLEMENTATION_FILES = (SOURCE_EXTRA[0], SOURCE_EXTRA[2], SOURCE_EXTRA[3])
INSTALL_IMAGES = ("bridge-packer.image.bin", "frontend.image.bin", "cli-packer.image.bin",
                  "adapted-compiler.image.bin", "hia-core-json")
INSTALL_RECORDS = ("source-map.json", "installation-build.json", "installation-request.json",
                   "installation-native.json", "installation-owner.json", "installation-process-request.json")
LIMIT = module.LIMIT

def require(value, message):
    if not value:
        raise SelfhostBuildRejected("E_HIA_MODULE_GENERATION_INSTALLATION", message)

def digest(raw):
    return sha256(raw).hexdigest()

wire, decode, same = module.canonical, module._decode, module.same_json

def fixed_plan():
    rows = []
    for generation in range(4):
        kinds = ("interruption", "slot", "flat-1", "flat-2") if generation == 0 else (
            "owners", "modules", "slot", "flat-1", "flat-2")
        for kind in kinds:
            stage = "m%d-%s" % (generation, kind)
            predecessor = None
            if kind == "owners" and generation > 1:
                predecessor = "m%d-modules" % (generation - 1)
            elif kind == "modules":
                predecessor = "m%d-owners" % generation
            elif kind == "slot" and generation > 0:
                predecessor = "m%d-modules" % generation
            elif kind == "flat-1":
                predecessor = "m%d-slot" % generation
            elif kind == "flat-2":
                predecessor = "m%d-flat-1" % generation
            dependencies = sorted(set(([rows[-1]["stage"]] if rows else []) +
                                      ([predecessor] if predecessor else [])))
            rows.append({"stage": stage, "generation": generation, "kind": kind, "predecessor": predecessor,
                "dependencies": dependencies, "native_calls": {"interruption": 1, "owners": 8, "modules": 10,
                                                               "slot": 14, "flat-1": 10, "flat-2": 6}[kind]})
    return rows

PLAN = fixed_plan()
BY_STAGE = {row["stage"]: row for row in PLAN}

def stage_products(kind):
    if kind == "owners":
        return tuple(role + ".image.bin" for role in module.OWNER_ROLES)
    if kind == "modules":
        return ("compiled.linked", "compiled.elf", "compiled.abi", *(f"module-{i:03d}.o" for i in range(4)))
    if kind in ("slot", "flat-1", "flat-2"):
        return ("compiler.image.bin",)
    return ()

def generation_roster():
    names = {"generation.inputs.json": "inputs.json", "generation.report.json": "report.json",
        "generation.result.json": "result.json", "generation.controller-owner.json": "controller-owner.json",
        "generation.controller-request.json": "controller-owner.json.request.json",
        "generation.source-before.json": "source-before.json", "generation.source-after.json": "source-after.json",
        "generation.workspace.json": "compiler.workspace.json", "generation.partition.json": "compiler.partition.json"}
    for spec in PLAN:
        stage = spec["stage"]
        for target, source in (
            ("request.json", "request.json"), ("owner.json", "owner.json"),
            ("owner-request.json", "owner.json.request.json"), ("admission.json", "admission.json"),
            ("native.json", "interrupted-call.json" if spec["kind"] == "interruption" else "native-result.json")):
            names["generation." + stage + "." + target] = stage + "/" + source
        for name in stage_products(spec["kind"]):
            names["generation." + stage + "." + name] = stage + "/" + name
    for name in ("compiled.linked", *(f"module-{i:03d}.o" for i in range(4)), "cold-compiler.image.bin"):
        names["generation.seed." + name] = "seed/" + name
    return names

GENERATION_ROSTER = generation_roster()
FILES = tuple(sorted((*GENERATION_ROSTER, *INSTALL_IMAGES, *INSTALL_RECORDS)))

def capture_sources():
    original, originals = module.capture_sources()
    names = tuple(sorted(set(decode(original)["files"]) | set(SOURCE_EXTRA)))
    # Reuse only this call's immutable, physically captured base snapshots.
    # The final full-byte/metadata recheck below still covers every source.
    captured = {item.path.relative_to(ROOT).as_posix(): item for item in originals}
    captures = tuple(captured[name] if name in captured else
                     module._read(ROOT / name, module.SOURCE_FILE_LIMIT) for name in names)
    raw = wire({"schema": SOURCE_SCHEMA, "files": {
        name: {"bytes": len(item.raw), "sha256": digest(item.raw)}
        for name, item in zip(names, captures, strict=True)}})
    require(len(raw) <= LIMIT, "closed generation source map exceeds its bound")
    for item in captures:
        require(module._read(item.path, module.SOURCE_FILE_LIMIT) == item, "generation source changed during capture")
    return raw, captures

def scope():
    return {"default_selected": False, "release_qualified": False, "execution_authority": False,
        "object_only_runtime": True, "compiler_schema": "hepta.hia.program.v9", "generation": 3,
        "fixed_transitions": 3, "generation_native_calls": 175, "installation_native_calls": 16,
        "full_cold_qualification_inherited": False, "original_selector_changed": False,
        "original_generation_records_rewritten": False, "physical_custody_restored_by_publication": False,
        "worker_complete_compiler_object_executions": 0}

def canonical_external_directory(path):
    require(type(path) is str and path and "\0" not in path, "explicit generation directory required")
    value = Path(path)
    require(value.is_absolute() and value.resolve(strict=True) == value and value.is_dir() and
            value != ROOT and ROOT not in value.parents, "canonical external generation directory required")
    return value

def require_checkout(value, *, root=ROOT):
    require(type(value) is dict and set(value) == {"root", "head", "tree", "status"} and
            value["root"] == str(root) and type(value["head"]) is str and len(value["head"]) == 40 and
            all(c in "0123456789abcdef" for c in value["head"]) and
            type(value["tree"]) is str and len(value["tree"]) == 40 and
            all(c in "0123456789abcdef" for c in value["tree"]) and value["status"] == "",
            "exact original root and frozen checkout identity required")
    def git(*args):
        return subprocess.check_output(["git", "-c", "core.preloadIndex=false", "-C", str(root), *args],
            env={"PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}, text=True).strip()
    require(git("rev-parse", "HEAD") == value["head"] and git("rev-parse", "HEAD^{tree}") == value["tree"] and
            git("status", "--porcelain=v1") == "", "current HEAD/tree/source differs despite any equal machine bytes")



def validate_native_owner(owner, raw, request_raw, *, seconds=20, interrupted=False):
    from experiments.hia_compiler_modules_v9_generations import run as generation
    generation.validate_owner(owner, seconds=seconds, interrupted=interrupted)
    original, request = decode(raw), decode(request_raw)
    require(owner.get("receipt_sha256") == digest(raw) and
            same({k: v for k, v in owner.items() if k not in ("receipt_sha256", "supervisor_returncode")}, original),
            "original process owner bytes differ")
    implementation = digest(module._read(ROOT / "tools/hia_selfhost_process_owner.py", module.SOURCE_FILE_LIMIT).raw)
    require(type(request) is dict and request.get("schema") == "hepta.hia.selfhost-process-owner.v1" and
            owner.get("request_sha256") == digest(request_raw) and
            owner.get("implementation_sha256") == request.get("implementation_sha256") == implementation and
            owner.get("subreaper_enabled") is True and owner.get("qualification_started") is True and
            request.get("qualification_seconds") == seconds and type(request.get("qualification_seconds")) is int and
            request.get("cleanup_seconds") == 3 and type(request.get("cleanup_seconds")) is int and
            type(request.get("started_ns")) is int and type(request.get("deadline_ns")) is int and
            request["deadline_ns"] - request["started_ns"] == seconds * 1_000_000_000 and
            request.get("parent_pid") == owner.get("parent_pid"),
            "original process request, implementation or budget differs")
    return request


def expect_process(request, tail, folder, *, controller=False):
    from experiments.hia_compiler_modules_v9_generations import run as generation
    prefix = "controller" if controller else "child"
    receipt = "controller-owner.json" if controller else "owner.json"
    command = request.get("command")
    require(type(command) is list and command and type(command[0]) is str and
            Path(command[0]).is_absolute() and command[1:] == tail and
            request.get("cwd") == str(folder) and request.get("stdout_path") == str(folder / (prefix + ".stdout.raw")) and
            request.get("stderr_path") == str(folder / (prefix + ".stderr.raw")) and
            request.get("receipt_path") == str(folder / receipt) and same(request.get("env"), generation.CLEAN_ENV),
            "original owned process command, path or environment differs")


def pin_matches(pin, raw):
    identity = pin.get("identity") if type(pin) is dict else None
    require(type(pin) is dict and set(pin) == {"bytes", "sha256", "identity"} and
            type(pin["bytes"]) is int and pin["bytes"] == len(raw) and pin["sha256"] == digest(raw) and
            type(identity) is list and len(identity) == 9 and all(type(v) is int for v in identity) and
            identity[5] == 1 and identity[6] == len(raw) and stat.S_ISREG(identity[2]) and not identity[2] & 0o022,
            "original source or candidate artifact pin differs")
    return tuple(identity[:2])


def check_implementation_pin(path, pin):
    """Match the generation owner's complete nine-field opened-file identity."""
    from experiments.hia_compiler_modules_v5_workspace.owner_selection import capture_file
    item = capture_file(path, LIMIT)
    pin_matches(pin, item.raw)
    require(pin["identity"] == list(item.identity), "original implementation source custody changed")
    item.recheck()
    return item.raw


def call_interval(row, request):
    require(type(row) is dict and type(row.get("native_started_ns")) is int and
            type(row.get("native_finished_ns")) is int and
            request["started_ns"] <= row["native_started_ns"] <= row["native_finished_ns"] < request["deadline_ns"],
            "native invocation is outside its original owner budget")


def check_call_intervals(rows, request):
    require(type(rows) is list and rows, "actual native call windows required")
    for row in rows:
        call_interval(row, request)


def check_storage_sizes(row, output_size, workspace_size):
    for key, size in (("output", output_size), ("workspace", workspace_size)):
        value = row.get(key + "_identity")
        require(type(value) is dict and set(value) == {"dev", "ino", "mode", "uid", "gid", "nlink", "size"} and
                all(type(v) is int for v in value.values()) and value["nlink"] == 1 and
                value["size"] == size + 32 and stat.S_ISREG(value["mode"]) and not value["mode"] & 0o022,
                "complete original guarded allocation length or custody differs")


def paired_records(rows, cases, *, candidate_sha, slot, process_request, products):
    require(type(rows) is list and len(rows) == 2 * len(cases), "closed paired native invocation count required")
    pairs = []
    for index, (label, source, output_size, workspace_size, expected) in enumerate(cases):
        left, right = rows[2 * index:2 * index + 2]
        source_sha = digest(source)
        module.check_classic_call(left, label + "-candidate", candidate_sha, source_sha, slot=slot)
        module.check_classic_call(right, label + "-reference", module.COLD_IMAGE_SHA, source_sha)
        module.check_pair(left, right, "candidate/reference full output or workspace differs")
        for row in (left, right):
            call_interval(row, process_request)
            check_storage_sizes(row, output_size, workspace_size)
        if expected == "positive":
            require(0 < left["core_u32"] <= output_size, "positive candidate return extent differs")
        else:
            require(type(expected) is int and left["core_u32"] == expected, "negative candidate result differs")
        product = products.get(label)
        if product is not None:
            require(left["core_u32"] == len(product) and len(product) <= output_size and
                    left["output_sha256"] == digest(product + b"\xa5" * (output_size - len(product))),
                    "candidate output prefix or unchanged tail differs")
        pairs.append({"case": label, "expected": expected, "core_u32": left["core_u32"],
            "output_bytes": output_size, "workspace_bytes": workspace_size,
            "full_output_equal": True, "full_workspace_equal": True,
            "output_sha256": left["output_sha256"], "workspace_sha256": left["workspace_sha256"],
            "output_unchanged": left["output_sha256"] == digest(b"\xa5" * output_size)})
    return pairs


def check_product_capacities(row, role):
    expected_output, expected_work = {"object": (LIMIT, LIMIT), "linker": (8 << 20, 16 << 20)}[role]
    require(type(row.get("output_bytes")) is int and row["output_bytes"] == expected_output and
            type(row.get("workspace_bytes")) is int and row["workspace_bytes"] == expected_work,
            "original object/linker allocation capacities required before product hashing")


def check_module_stage(native, products):
    compiled, calls = native["result"], native["observations"]
    module.check_entry(compiled.get("entry"))
    modules, graph = compiled.get("modules"), compiled.get("graph")
    require(type(modules) is list and len(modules) == 4 and all(type(row) is dict for row in modules) and
            all(type(row.get("declared_budget")) is dict and
                all(type(row["declared_budget"].get(k)) is int and row["declared_budget"][k] >= 0
                    for k in ("functions", "blocks", "ops")) for row in modules) and type(graph) is dict and
            compiled.get("workspace_sha256") == module.WORKSPACE_SHA and
            compiled.get("descriptor_sha256") == module.DESCRIPTOR_SHA and
            compiled.get("linked_payload_sha256") == module.PAYLOAD_SHA and
            compiled.get("linked_image_sha256") == module.IMAGE_SHA and
            compiled.get("linked_image_bytes") == module.IMAGE_BYTES and
            compiled.get("linked_payload_bytes") == module.IMAGE_BYTES + 256 and
            compiled.get("status") == "NATIVE_WORKSPACE_COMPILED_UNEXECUTED" and
            compiled.get("target_image_loaded") is False and compiled.get("target_image_executed") is False and
            graph.get("functions") == 126 and graph.get("calls") == 1815 and graph.get("imports") == 121 and
            graph.get("whole_Core_admitted_before_module_inputs") is True and
            tuple(row.get("object_sha256") for row in modules) == module.OBJECT_SHA and
            tuple(sum(row["declared_budget"][key] for row in modules) for key in ("functions", "blocks", "ops"))
                == (126, 1520, 8057), "complete compiler materialization record differs")
    roles = ("graph", "frontend", "object", "frontend", "object", "frontend", "object", "frontend", "object", "linker")
    require(len(calls) == len(roles), "exact original module owner call count required")
    for index, (row, role) in enumerate(zip(calls, roles, strict=True)):
        require(row.get("role") == role and type(row.get("sequence")) is int and row["sequence"] == index and
                row.get("image_sha256") == module.OWNER_ROLES[role][2] and
                all(row.get(key) is True for key in ("full_RAX_zero_extended_u32", "source_unchanged",
                    "guards_unchanged", "RX_bytes_unchanged", "actual_backings_disjoint")),
                "actual owner sequence or mapped image differs")
        if role in ("object", "linker"):
            check_product_capacities(row, role)
    for index, item in enumerate(modules):
        raw, call = products[f"module-{index:03d}.o"], calls[2 * index + 2]
        require(item.get("source_index") == index and item.get("frontend_sequence") == 2 * index + 1 and
                item.get("object_sequence") == 2 * index + 2 and
                item.get("frontend_equals_independent_frame") is True and call.get("core_u32") == len(raw) and
                digest(raw) == module.OBJECT_SHA[index] and
                call.get("output_sha256") == digest(raw + b"\xa5" * (call["output_bytes"] - len(raw))),
                "new module object is not its exact actual output prefix")
    payload, image, descriptor = products["compiled.linked"], products["compiled.elf"], products["compiled.abi"]
    require(payload == image + descriptor and digest(payload) == module.PAYLOAD_SHA and
            digest(image) == module.IMAGE_SHA and len(image) == module.IMAGE_BYTES and
            digest(descriptor) == module.DESCRIPTOR_SHA and len(descriptor) == 256 and
            calls[-1].get("core_u32") == len(payload) and
            calls[-1].get("output_sha256") == digest(payload + b"\xa5" * (calls[-1]["output_bytes"] - len(payload))),
            "new module payload is not its actual linker output prefix")


def validate_generation(files, baseline, generation_root, source_map):
    from experiments.hia_compiler_modules_v9_generations import run as generation
    from tools.qualify_hia_selfhost import mutate_compiler
    require(generation.EXPERIMENT_ROOT == ROOT and same(generation.PLAN, PLAN),
            "generation implementation belongs to another source root or protocol")
    data = lambda name: decode(files["generation." + name])
    inputs, report, result = data("inputs.json"), data("report.json"), data("result.json")
    inputs_raw = files["generation.inputs.json"]
    require(type(inputs) is dict and set(inputs) == {"schema", "profile", "baseline", "implementation",
            "source_map_sha256", "module_manifest", "module_manifest_sha256", "m0_selection", "seed",
            "workspace_sha256", "compiler_source_sha256"} and inputs["schema"] == GEN_SCHEMA and
            inputs["profile"] == GEN_PROFILE and inputs["module_manifest_sha256"] == baseline.sha256 and
            inputs["module_manifest"] == str(baseline.snapshots[0][0].path) and
            same(inputs["m0_selection"], baseline.identity()), "exact fresh original M0 selection required")
    checkout = inputs["baseline"]
    require_checkout(checkout)
    require(checkout["head"] == baseline.proof["head"] and
            checkout["tree"] == baseline.proof["source_checkout"]["tree"],
            "generation and fresh M0 checkout differ")
    original_sources, _ = module.capture_sources()
    require(files["generation.source-before.json"] == files["generation.source-after.json"] == original_sources and
            inputs["source_map_sha256"] == digest(original_sources) and
            inputs["workspace_sha256"] == module.WORKSPACE_SHA == digest(files["generation.workspace.json"]) and
            inputs["compiler_source_sha256"] == module.SOURCE_SHA, "generation source or workspace closure differs")
    implementation = inputs["implementation"]
    require(type(implementation) is dict and set(implementation) == {
            "checkout", "files", "included_in_current_source_checkout"} and
            implementation["included_in_current_source_checkout"] is True and
            same(implementation["checkout"], checkout) and type(implementation["files"]) is dict and
            set(implementation["files"]) == set(IMPLEMENTATION_FILES),
            "generation implementation must be frozen in this same original checkout")
    for name, pin in implementation["files"].items():
        raw = check_implementation_pin(ROOT / name, pin)
        require(same(source_map.get(name), {"bytes": len(raw), "sha256": digest(raw)}),
                "generation driver implementation source differs")
    seed_names = ("compiled.linked", *(f"module-{i:03d}.o" for i in range(4)), "cold-compiler.image.bin")
    require(type(inputs["seed"]) is dict and set(inputs["seed"]) == set(seed_names),
            "original six captured M0 inputs required")
    for name in seed_names:
        raw = files["generation.seed." + name]
        pin_matches(inputs["seed"][name], raw)
        require(same(baseline.value["files"][name], {"bytes": len(raw), "sha256": digest(raw)}),
                "actual captured M0 input differs")
    cold = files["generation.seed.cold-compiler.image.bin"]
    complete = module._read(ROOT / "examples/hia_bootstrap/selfhost.hepta", module.SOURCE_FILE_LIMIT).raw
    sample = module._read(ROOT / "examples/hia_bootstrap/bytesum.hepta", module.SOURCE_FILE_LIMIT).raw
    require(type(report) is dict and report.get("schema") == GEN_SCHEMA and report.get("profile") == GEN_PROFILE and
            report.get("status") == "PASS" and report.get("inputs_sha256") == digest(inputs_raw) and
            same(report.get("baseline"), checkout) and same(report.get("implementation"), implementation) and
            same(report.get("plan"), PLAN) and report.get("completed_transitions") == 3 and
            report.get("all_published_products_reconciled_after_ECHILD") is True and
            all(type(report.get(k)) is int and report[k] == v for k, v in (
                ("completed_native_calls", 175), ("candidate_compiler_invocations", 72),
                ("reference_compiler_invocations", 72), ("actual_owner_invocations", 30),
                ("controlled_interruption_invocations", 1))),
            "complete original 19-stage experiment required")
    require(same(report.get("budgets"), {"controller_wall_seconds": 180, "stage_wall_seconds": 20,
            "stage_cpu_seconds": 10, "address_space_bytes": 256 << 20, "stack_bytes": 8 << 20,
            "cleanup_seconds": 3, "classic_buffer_bytes": LIMIT,
            "module_role_allocations": "original role-specific arena_sizes"}) and
            same(report.get("scope"), {"installed_module_compiler_execution_requested": True,
                "installed_module_compiler_actually_executed": True, "worker_complete_compiler_object_executions": 0,
                "default_worker_profile_changed": False, "MCP_execution_authority_added": False,
                "cold_qualification_inherited": False, "release_qualified": False, "Python_B0_invocations": 0,
                "host_partition_framing_and_ownership_retained": True}),
            "original generation budgets or limited execution scope changed")
    require(type(result) is dict and set(result) == {"schema", "profile", "status", "owner", "report_sha256",
            "completed_transitions", "completed_native_calls"} and result["schema"] == GEN_SCHEMA and
            result["profile"] == GEN_PROFILE and result["status"] == "EXPERIMENT_COMPLETED" and
            result["report_sha256"] == digest(files["generation.report.json"]) and
            type(result["completed_transitions"]) is int and result["completed_transitions"] == 3 and
            type(result["completed_native_calls"]) is int and result["completed_native_calls"] == 175,
            "generation controller did not publish complete original evidence")
    owner_request = validate_native_owner(result["owner"], files["generation.controller-owner.json"],
                                          files["generation.controller-request.json"], seconds=180)
    expect_process(owner_request, ["-I", "-S", "-B", str(ROOT / IMPLEMENTATION_FILES[0]),
        "--baseline-root", str(ROOT), "--expected-baseline-head", checkout["head"],
        "--module-manifest", inputs["module_manifest"], "--module-manifest-sha256", baseline.sha256,
        "--output", str(generation_root), "--controller"], generation_root, controller=True)
    require(type(report.get("stages")) is list and
            [row.get("stage") for row in report["stages"]] == [row["stage"] for row in PLAN],
            "exact stage names and ordering required even for byte-identical generations")
    original_artifacts = set()
    for spec, summary in zip(PLAN, report["stages"], strict=True):
        stage, kind = spec["stage"], spec["kind"]
        prefix = "generation." + stage + "."
        admission, request, native = (decode(files[prefix + name])
                                     for name in ("admission.json", "request.json", "native.json"))
        generation.validate_stage_request(request, digest(inputs_raw))
        require(request["stage"] == stage and same(request["prior"],
                {prior: digest(files["generation." + prior + ".admission.json"]) for prior in spec["dependencies"]}),
                "full exact predecessor admissions differ")
        require(type(admission) is dict and set(admission) == {"schema", "profile", "stage", "status",
                "inputs_sha256", "request_sha256", "native_sha256", "owner", "artifacts", "native_calls",
                "elapsed_seconds"} and admission["schema"] == GEN_SCHEMA and admission["profile"] == GEN_PROFILE and
                admission["stage"] == stage and admission["inputs_sha256"] == digest(inputs_raw) and
                admission["request_sha256"] == digest(files[prefix + "request.json"]) and
                admission["native_sha256"] == digest(files[prefix + "native.json"]) and
                type(admission["native_calls"]) is int and admission["native_calls"] == spec["native_calls"] and
                admission["status"] == ("INTERRUPTION_OBSERVED_NOT_ADMITTED" if kind == "interruption" else "ADMITTED"),
                "closed original stage admission differs")
        require(summary.get("native_calls_reconciled") is True and
                summary.get("admission_sha256") == digest(files[prefix + "admission.json"]) and
                all(same(summary.get(k), admission[k]) for k in (
                    "stage", "status", "owner", "artifacts", "native_calls", "elapsed_seconds")),
                "experiment summary differs from original stage admission")
        process_request = validate_native_owner(admission["owner"], files[prefix + "owner.json"],
            files[prefix + "owner-request.json"], interrupted=kind == "interruption")
        expect_process(process_request, ["-I", "-S", "-B", str(ROOT / IMPLEMENTATION_FILES[0]),
            "--baseline-root", str(ROOT), "--output", str(generation_root / stage), "--child",
            "--request-sha256", digest(files[prefix + "request.json"])], generation_root / stage)
        require(type(native) is dict and native.get("schema") == GEN_SCHEMA and native.get("stage") == stage and
                native.get("request_sha256") == admission["request_sha256"] and
                type(native.get("observations")) is list and len(native["observations"]) == spec["native_calls"],
                "original native stage record differs")
        check_call_intervals(native["observations"], process_request)
        if kind == "interruption":
            require(set(native) == {"schema", "stage", "request_sha256", "observations", "native_calls",
                    "product_admitted", "signal_after_native_return"} and native["product_admitted"] is False and
                    native["native_calls"] == 1 and native["signal_after_native_return"] == "SIGTERM",
                    "original interrupted invocation must remain unadmitted")
        else:
            require(set(native) == {"schema", "stage", "result", "observations", "completed_native_calls",
                    "source_unchanged", "request_sha256"} and native["source_unchanged"] is True and
                    type(native["completed_native_calls"]) is int and
                    native["completed_native_calls"] == spec["native_calls"], "native stage completion differs")
        products = {name: files[prefix + name] for name in stage_products(kind)}
        require(type(admission["artifacts"]) is dict and set(admission["artifacts"]) == set(products),
                "closed original stage candidate roster required")
        for name, raw in products.items():
            identity = pin_matches(admission["artifacts"][name], raw)
            require(identity not in original_artifacts, "a former product inode cannot become a new generation")
            original_artifacts.add(identity)
        if kind == "modules":
            check_module_stage(native, products)
            capacities = [{key: row[key] for key in
                ("sequence", "role", "source_bytes", "output_bytes", "workspace_bytes")}
                for row in native["observations"]]
            require(same(summary.get("role_capacities"), capacities) and
                    summary.get("construction_status") == native["result"]["status"],
                    "original role-specific allocation record differs")
            continue
        if kind == "interruption":
            row = native["observations"][0]
            module.check_classic_call(row, "complete-candidate", module.IMAGE_SHA, module.SOURCE_SHA,
                                      slot=True, product=cold)
            check_storage_sizes(row, LIMIT, LIMIT)
            call_interval(row, process_request)
            require(summary.get("pairs") == [], "interruption cannot admit a candidate/reference pair")
            continue
        if kind == "owners":
            cases = [(role, module._read(ROOT / item["source"], module.SOURCE_FILE_LIMIT).raw,
                      LIMIT, LIMIT, "positive") for role, item in module.owner_specs().items()]
            pair_products = {role: products[role + ".image.bin"] for role in module.OWNER_ROLES}
            for role, raw in pair_products.items():
                item = module.owner_specs()[role]
                require(digest(raw) == item["sha256"] and len(raw) == item["bytes"], "actual new owner differs")
        else:
            cases = generation.cases_for(kind, complete, sample, mutate_compiler)
            pair_products = {"complete": products["compiler.image.bin"]}
            require(pair_products["complete"] == cold, "actual new full-source compiler prefix differs")
        slot = kind in ("owners", "slot")
        candidate_sha = module.IMAGE_SHA if slot else module.COLD_IMAGE_SHA
        pairs = paired_records(native["observations"], cases, candidate_sha=candidate_sha, slot=slot,
                               process_request=process_request, products=pair_products)
        expected_result = {"paired": pairs, "candidate_image_sha256": candidate_sha,
            "reference_image_sha256": module.COLD_IMAGE_SHA,
            "slot_entry_offset": module.ENTRY_OFFSET if slot else None,
            "actual_candidate_calls": len(cases), "actual_reference_calls": len(cases),
            "reference_products_used_as_candidates": False}
        require(same(native["result"], expected_result) and same(summary.get("pairs"), pairs),
                "actual candidate pairing or source image provenance differs")
    return {"head": checkout["head"], "tree": checkout["tree"], "generation": 3, "native_calls": 175,
        "inputs_sha256": digest(inputs_raw), "result_sha256": digest(files["generation.result.json"]),
        "report_sha256": digest(files["generation.report.json"]),
        "m3_admission_sha256": digest(files["generation.m3-modules.admission.json"])}


def validate_installation(files, baseline, generation, generation_root, source_raw):
    source_map = decode(source_raw)["files"]
    proof, request, native = (decode(files[name]) for name in (
        "installation-build.json", "installation-request.json", "installation-native.json"))
    require(type(proof) is dict and set(proof) == {"schema", "status", "head", "source_map_sha256",
            "builder_sha256", "generation", "baseline_manifest_sha256", "installation_request_sha256",
            "installation_native_sha256", "owner", "original_guarded_storage_reconciled_after_ECHILD",
            "source_unchanged", "physical_custody_restored_by_publication"} and proof["schema"] == BUILD_SCHEMA and
            proof["status"] == "CURRENT_V9_GENERATION_INSTALLATION_PASS" and proof["head"] == generation["head"] and
            proof["source_map_sha256"] == digest(source_raw) and
            proof["builder_sha256"] == source_map[SOURCE_EXTRA[1]]["sha256"] and
            same(proof["generation"], generation) and proof["baseline_manifest_sha256"] == baseline.sha256 and
            proof["installation_request_sha256"] == digest(files["installation-request.json"]) and
            proof["installation_native_sha256"] == digest(files["installation-native.json"]) and
            proof["original_guarded_storage_reconciled_after_ECHILD"] is True and
            proof["source_unchanged"] is True and proof["physical_custody_restored_by_publication"] is False,
            "actual generation installation build provenance differs")
    expected_request = {"schema": REQUEST_SCHEMA, "root": str(ROOT), "head": generation["head"],
        "source_map_sha256": digest(source_raw), "generation_root": str(generation_root),
        "generation_inputs_sha256": generation["inputs_sha256"], "generation_result_sha256": generation["result_sha256"],
        "m3_admission_sha256": generation["m3_admission_sha256"],
        "module_manifest": str(baseline.snapshots[0][0].path), "module_manifest_sha256": baseline.sha256,
        "controlled_interrupt": False}
    require(same(request, expected_request), "installation request must name the exact completed M3 lineage")
    process_request = validate_native_owner(proof["owner"], files["installation-owner.json"],
                                            files["installation-process-request.json"])
    native_folder = canonical_external_directory(process_request["cwd"])
    require(native_folder.name == "native", "original bounded installation working directory required")
    expect_process(process_request, ["-I", "-S", "-B", str(ROOT / SOURCE_EXTRA[1]),
        "--output", str(native_folder), "--child", "--request-sha256", digest(files["installation-request.json"])],
        native_folder)
    require(type(native) is dict and set(native) == {"schema", "stage", "request_sha256", "result",
            "observations", "completed_native_calls", "source_unchanged"} and native["schema"] == NATIVE_SCHEMA and
            native["stage"] == "generation-installation" and
            native["request_sha256"] == digest(files["installation-request.json"]) and
            type(native["completed_native_calls"]) is int and native["completed_native_calls"] == 16 and
            native["source_unchanged"] is True and type(native["observations"]) is list and
            len(native["observations"]) == 16, "all 16 original actual installation calls required")
    check_call_intervals(native["observations"], process_request)
    actual_files = {name: files[name] for name in INSTALL_IMAGES}
    actual_files["compiled.linked"] = files["generation.m3-modules.compiled.linked"]
    module.check_installation_products(actual_files, native, source_map)
    for index, row in enumerate(native["observations"]):
        output_size, work_size = (16 if index in (11, 12) else LIMIT), (LIMIT - 1 if index in (13, 14) else LIMIT)
        check_storage_sizes(row, output_size, work_size)
    require(native["observations"][9]["core_u32"] == 0xffffffff and
            native["observations"][13]["core_u32"] == 0xfffffffe,
            "original malformed input and LIMIT-minus-one workspace refusals required")
    prefix, holes = module.template()
    expected = bytearray(prefix)
    struct.pack_into("<i", expected, holes["call_displacement"],
                     len(prefix) + module.ENTRY_OFFSET - holes["call_displacement"] - 4)
    adapted = files["adapted-compiler.image.bin"]
    require(len(prefix) == 99 and adapted == bytes(expected) + actual_files["compiled.linked"][:-256],
            "actual M3 bridge extent or slot entry displacement differs")
    from tools.generate_hia_core_json_cli import template as cli_template
    cli_prefix, cli_holes = cli_template()
    frontend, executable = files["frontend.image.bin"], files["hia-core-json"]
    expected = bytearray(cli_prefix + frontend + adapted)
    struct.pack_into("<QQ", expected, 96, len(expected), len(expected))
    struct.pack_into("<I", expected, cli_holes["profile"], 1)
    struct.pack_into("<i", expected, cli_holes["frontend"], len(cli_prefix) - cli_holes["frontend"] - 4)
    struct.pack_into("<i", expected, cli_holes["compiler"],
                     len(cli_prefix) + len(frontend) - cli_holes["compiler"] - 4)
    require(executable == bytes(expected) and len(executable) <= LIMIT, "actual M3 native CLI framing differs")
    return proof


def check_legacy(value, files):
    require(value["compiler_sha256"] == digest(files["adapted-compiler.image.bin"]) and
            value["frontend_sha256"] == digest(files["frontend.image.bin"]) and
            value["packer_sha256"] == digest(files["cli-packer.image.bin"]) and
            value["executable_sha256"] == digest(files["hia-core-json"]) and
            value["cold_report_sha256"] is None, "new generation delivery must retain its development scope")


def check_snapshots(snapshots):
    for item, limit in snapshots:
        require(module._read(item.path, limit) == item, "generation selection source or artifact changed during use")


class ModuleV9GenerationSelection:
    def __init__(self, path, expected_sha256):
        path = Path(path)
        require(path.is_absolute() and path.resolve(strict=True) == path and path.name == MANIFEST_NAME and
                path.parent.name == "installation-files", "only a completed atomic installation directory is selectable")
        require(module._digest(expected_sha256), "exact generation manifest SHA256 required")
        manifest = module._read(path, module.MANIFEST_LIMIT)
        require(digest(manifest.raw) == expected_sha256, "generation installation differs from operator pin")
        value = decode(manifest.raw)
        require(type(value) is dict and set(value) == {"schema", "profile", "target", "qualification", "scope",
                "source_map_sha256", "baseline_module_manifest", "baseline_module_manifest_sha256",
                "generation_root", "generation_inputs_sha256", "generation_result_sha256",
                "compiler_manifest_sha256", "files"} and value["schema"] == SCHEMA and value["profile"] == PROFILE and
                value["target"] == module.TARGET and value["qualification"] == "development" and
                same(value["scope"], scope()) and type(value["files"]) is dict and set(value["files"]) == set(FILES) and
                all(module._digest(value[k]) for k in ("source_map_sha256", "baseline_module_manifest_sha256",
                    "generation_inputs_sha256", "generation_result_sha256", "compiler_manifest_sha256")),
                "closed explicit M3 development installation required")
        self.baseline = module.ModuleV9Selection(value["baseline_module_manifest"], value["baseline_module_manifest_sha256"])
        generation_root = canonical_external_directory(value["generation_root"])
        files, self.snapshots = {}, [(manifest, module.MANIFEST_LIMIT)]
        for name in FILES:
            limit = 8 << 20 if name == "generation.workspace.json" else LIMIT
            item = module._read(path.parent / name, limit)
            require(same(value["files"][name], {"bytes": len(item.raw), "sha256": digest(item.raw)}),
                    "retained original generation or new installation bytes differ: " + name)
            files[name] = item.raw
            self.snapshots.append((item, limit))
        require(sum(len(raw) for raw in files.values()) <= 32 << 20, "closed retained evidence exceeds its bound")
        current_source, captures = capture_sources()
        require(files["source-map.json"] == current_source and value["source_map_sha256"] == digest(current_source),
                "current selector/builder/driver source closure differs")
        self.snapshots.extend((item, module.SOURCE_FILE_LIMIT) for item in captures)
        self.generation = validate_generation(files, self.baseline, generation_root, decode(current_source)["files"])
        require(value["generation_inputs_sha256"] == self.generation["inputs_sha256"] and
                value["generation_result_sha256"] == self.generation["result_sha256"],
                "operator-selected original generation records differ")
        self.proof = validate_installation(files, self.baseline, self.generation, generation_root, current_source)
        self.checkout = deepcopy(decode(files["generation.inputs.json"])["baseline"])
        self.base_path = path.parent / "compiler-manifest.json"
        self.base = _Selection(self.base_path, value["compiler_manifest_sha256"])
        check_legacy(self.base.value, files)
        self.value, self.sha256 = value, expected_sha256
        self._metadata_preimage = wire({"manifest": value, "proof": self.proof,
                                       "generation": self.generation, "checkout": self.checkout})
        self.check()

    def check(self):
        require_checkout(self.checkout)
        self.baseline.check()
        self.base.check()
        require(wire({"manifest": self.value, "proof": self.proof, "generation": self.generation,
                      "checkout": self.checkout}) == self._metadata_preimage, "generation metadata changed")
        check_snapshots(self.snapshots)

    def _identity_fields(self):
        return deepcopy({"schema": SCHEMA, "profile": PROFILE, "manifest_sha256": self.sha256,
            "source_map_sha256": self.value["source_map_sha256"], "compiler_source_sha256": module.SOURCE_SHA,
            "linked_payload_sha256": module.PAYLOAD_SHA, "linked_image_sha256": module.IMAGE_SHA,
            "baseline_module_manifest_sha256": self.baseline.sha256, "generation": self.generation,
            "qualification": "development", "scope": scope()})

    def identity(self):
        self.check()
        return self._identity_fields()


class ModuleV9GenerationProducer(module.ModuleV9Producer):
    def __init__(self, manifest, manifest_sha256):
        self.module_selection = ModuleV9GenerationSelection(manifest, manifest_sha256)
        module.SelfhostProducer.__init__(self, self.module_selection.base_path,
                                        self.module_selection.value["compiler_manifest_sha256"])


@contextmanager
def module_compiler_v9_generation_scope(manifest, manifest_sha256):
    require(COMPILER_PRODUCER.get() is None, "another compiler producer is already selected")
    producer = ModuleV9GenerationProducer(manifest, manifest_sha256)
    token = COMPILER_PRODUCER.set(producer)
    try:
        yield producer
        producer.module_selection.check()
    finally:
        COMPILER_PRODUCER.reset(token)
