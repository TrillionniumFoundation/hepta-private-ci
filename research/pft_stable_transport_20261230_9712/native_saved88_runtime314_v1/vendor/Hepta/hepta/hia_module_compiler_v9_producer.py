"""Explicit current-source word64 module compiler installation.

Four HIA owners compile the complete v9 compiler; HIA packers produce its
ordinary-worker executable. The frozen v5 selector is unchanged. An operator
pin selects trusted bytes, without granting correctness or execution authority.
"""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import struct
import time

from .hia_module_import_scope import select_repository_namespaces, check_repository_imports
select_repository_namespaces()
from .hia_compiler_producer import SelfhostProducer
from .hia_producer_scope_state import COMPILER_PRODUCER
from .hia_current_module_sources import DIRECTORIES as SOURCE_DIRECTORIES, EXTRA as MODULE_SOURCES
from .hia_program_selfhost import (SOURCE_FILES as LEGACY_SOURCES, TARGET,
    SelfhostBuildRejected, _Selection, _decode, _digest, _read)
from experiments.hia_compiler_modules_v5_install.generate_bridge import template

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "hepta.audit.current-v9-module-worker-installation.v1"
PROFILE = "hia.current-v9-module-compiler-linux-x86_64.v1"
WORKER_PROFILE = "module-built-classic-v9-object-development-v1"
BUILD_SCHEMA = "hepta.audit.current-v9-module-worker-build.v1"
REQUEST_SCHEMA = "hepta.audit.current-v9-module-worker-request.v1"
NATIVE_SCHEMA = "hepta.audit.current-v9-module-worker-native.v1"
SOURCE_MAP_SCHEMA = "hepta.audit.current-v9-module-source-map.v1"
LIMIT, SOURCE_FILE_LIMIT, MAX_SOURCE_FILES, MANIFEST_LIMIT = 1 << 20, 4 << 20, 2048, 65536
SOURCE_SHA = "30381e13a4a993d78d118169f4d5b91e6a6ac1dee4dc3adacc1d59b43a69da35"
COLD_IMAGE_SHA = "b795b6c7113388d6beb58e0e545164ad1cd03cc30ab07a7786b740efe4b9df96"
COLD_IMAGE_BYTES = 628108
PAYLOAD_SHA = "bfff4eef7b008d547c085ecae16fe4689eb95ccee71efbfa520db68db83855ef"
IMAGE_SHA = "e556fdf9a6829de204e92b91863025a78cc1918e294a037a04150ca8dc90b0ce"
IMAGE_BYTES, ENTRY_OFFSET = 679936, 676568
WORKSPACE_SHA = "4a9071d972bd3204bde7bd2ead5aa1dbc483a6a13121bf3b73b2242a0d12acec"
DESCRIPTOR_SHA = "7513e3c51acb9bd393afb616e115b40415a4806d7261a84f96b2d45a0d0df349"
OBJECT_SHA = (
    "198b8e685f65a3958dcb54d33912da0bb934c8b66923489a4ec0b0aa7f9ce45f",
    "f759d44e0b6841a721c84030f4db12a4e44ba02a788c6cd20798d57bb8101f7f",
    "6baa644fe453d217403ea3299f51e4ffad28f3324013ccacddaab5e82316b2f3",
    "a11011da4a4da97185d58530225e7e3cd16f8dfa52769c3594e5beb26b0991ea")
OWNER_ROLES = {
    "graph": ("examples/hia_bootstrap/core_module_graph.hepta",
        "35b7a42093ea22ab67ec27c5109646cf90de21ac83209920286c4a191a549452",
        "b0c888d84dacf24ca391ec6dc36fcdf2e21005476fa3f570aa8c8edce62150b8", 88396),
    "frontend": ("experiments/hia_compiler_owners_modular/frontend_bool_ops.hepta",
        "193a6692827a454e1eeea004582503d36c694073ac21fa6fa286d3795c8a8e7a",
        "e2955dad49e0a8da783ac5cb6adfd7239527a2d6928185c76d0c8d39bd759bcb", 264727),
    "object": ("experiments/hia_word64_consumers/word64_sources/object_recursive_bool_word64.hepta",
        "8a1fa7574fc6da1ea7dd8184dc93615d2854277ea7eae04df3b4e94ef88e7083",
        "9698433ca0cfcb5ac37d4400789138c03f31c164171bc8c3f1bb0d0910ecc904", 442374),
    "linker": ("experiments/hia_compiler_modules_v5/sources/compiler_module_v5_linker.hepta",
        "60f35b56c240f73c99957ad7bfad8b10b067b0c7cf0e34ce646f5332f67b7d16",
        "e2cddff198a4bbf3ef294e168a6c7e0fb3bb17991a78f54fadd41d02acb5582f", 150697)}
SOURCE_EXTRA = tuple(sorted(set(LEGACY_SOURCES) | set(MODULE_SOURCES)))
STAGE_CALLS = {"owners": 4, "compiler": 10, "successor": 8, "installation": 16}
IMAGE_FILES = ("compiled.linked", *(f"module-{i:03d}.o" for i in range(4)),
    *(role + "-owner.image.bin" for role in OWNER_ROLES), "cold-compiler.image.bin",
    "bridge-packer.image.bin", "frontend.image.bin", "cli-packer.image.bin",
    "adapted-compiler.image.bin", "hia-core-json")
RECORD_FILES = ("source-map.json", "build-observations.json", "cold-report.json",
    *(stage + suffix for stage in STAGE_CALLS for suffix in ("-owner.json", "-native.json", "-request.json")))
PRIOR_STAGES = {"owners": (), "compiler": ("owners",), "successor": ("compiler",),
                "installation": ("compiler", "successor")}


def digest(raw):
    return sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def same_json(left, right):
    try:
        return type(left) is type(right) and canonical(left) == canonical(right)
    except (TypeError, ValueError, RecursionError):
        return False


def require(condition, message):
    if not condition:
        raise SelfhostBuildRejected("E_HIA_MODULE_V9_INSTALLATION", message)


def source_paths():
    paths = set(SOURCE_EXTRA)
    for name in SOURCE_DIRECTORIES:
        directory = ROOT / name
        require(directory.is_dir() and directory.resolve(strict=True) == directory,
                "ordinary current-module source directory required")
        paths.update(path.relative_to(ROOT).as_posix() for path in directory.rglob("*.py"))
    require(0 < len(paths) <= MAX_SOURCE_FILES, "current-module source inventory exceeds its original bound")
    return tuple(sorted(paths))


def capture_sources():
    names = source_paths()
    captures = tuple(_read(ROOT / name, SOURCE_FILE_LIMIT) for name in names)
    value = {"schema": SOURCE_MAP_SCHEMA, "files": {
        name: {"bytes": len(item.raw), "sha256": digest(item.raw)}
        for name, item in zip(names, captures, strict=True)}}
    raw = canonical(value)
    require(len(raw) <= LIMIT and source_paths() == names, "current-module source inventory changed")
    for item in captures:
        require(_read(item.path, SOURCE_FILE_LIMIT) == item, "current-module source changed during capture")
    require(value["files"]["examples/hia_bootstrap/selfhost.hepta"]["sha256"] == SOURCE_SHA,
            "this explicit profile requires its complete current v9 compiler source")
    for path, source_sha, _image_sha, _size in OWNER_ROLES.values():
        require(value["files"][path]["sha256"] == source_sha, "current word64 owner source changed")
    return raw, captures


def installation_scope():
    return {"default_selected": False, "release_qualified": False,
        "full_cold_qualification_passed": False, "all_input_refinement_proved": False,
        "whole_worker_self_hosted": False, "arbitrary_user_module_partitioning": False,
        "compiler_schema": "hepta.hia.program.v9", "compiler_original_functions": 126,
        "compiler_original_blocks": 1520, "compiler_original_operations": 8057,
        "user_compiler_function_limit": 128, "user_compiler_operation_limit": 8192,
        "output_kind": "object", "execution_authority": False,
        "installation_kind": "explicit_administrator_repository_checkout",
        "ordinary_cold_gate_replaced": False, "historical_G3_lineage_inherited": False,
        "frozen_v5_profile_changed": False}


def owner_specs():
    return {role: {"source": path, "source_sha256": source_sha, "sha256": image_sha, "bytes": size}
            for role, (path, source_sha, image_sha, size) in OWNER_ROLES.items()}


def check_request(value, stage, source_sha):
    extra = {"owners": {"seed_files", "sources"}, "compiler": {"owners", "workspace_sha256"},
        "successor": {"payload_sha256", "objects", "compiler_sha256", "complete_source_sha256"},
        "installation": {"payload_sha256", "objects", "compiler_sha256", "complete_source_sha256"}}
    require(stage in STAGE_CALLS and type(value) is dict and set(value) == {
        "schema", "profile", "stage", "root", "source_map_sha256", "prior"} | extra[stage]
        and value["schema"] == REQUEST_SCHEMA and value["profile"] == PROFILE
        and value["stage"] == stage and value["root"] == str(ROOT)
        and value["source_map_sha256"] == source_sha and type(value["prior"]) is dict
        and set(value["prior"]) == set(PRIOR_STAGES[stage])
        and all(_digest(pin) for pin in value["prior"].values()), "closed current-source stage request required")
    if stage == "owners":
        require(type(value["seed_files"]) is dict and set(value["seed_files"]) == {
            "compiler-selection.json", "compiler.image.bin", "cold-report.json", "cold-qualification.json"}
            and all(_digest(pin) for pin in value["seed_files"].values())
            and value["seed_files"]["compiler.image.bin"] == COLD_IMAGE_SHA
            and same_json(value["sources"], {role: spec[1] for role, spec in OWNER_ROLES.items()}),
            "source-built owner seed or source identity differs")
    elif stage == "compiler":
        require(same_json(value["owners"], owner_specs()) and value["workspace_sha256"] == WORKSPACE_SHA,
                "source-built current owner role set differs")
    else:
        require(value["payload_sha256"] == PAYLOAD_SHA and type(value["objects"]) is list
            and tuple(value["objects"]) == OBJECT_SHA and value["compiler_sha256"] == COLD_IMAGE_SHA
            and value["complete_source_sha256"] == SOURCE_SHA, "current module successor inputs differ")


def completed_owner(value):
    cleanup = value.get("cleanup") if type(value) is dict else None
    return (type(value) is dict and value.get("status") == "OWNED_PROCESS_COMPLETED"
        and type(value.get("returncode")) is int and value["returncode"] == 0
        and type(value.get("supervisor_returncode")) is int and value["supervisor_returncode"] == 0
        and value.get("timed_out") is False and value.get("exit_observed_before_deadline") is True
        and type(value.get("qualification_seconds")) is int and value["qualification_seconds"] == 20
        and type(value.get("cleanup_seconds")) is int and value["cleanup_seconds"] == 3
        and value.get("event_overflow") is False and type(cleanup) is dict
        and cleanup.get("complete") is True and cleanup.get("observed_echild") is True
        and cleanup.get("leader_reaped") is True and cleanup.get("remaining_direct_children") == []
        and cleanup.get("errors") == [])


def check_stage(row, native, raw_owner):
    require(type(row) is dict and set(row) == {"stage", "elapsed_seconds", "owner",
        "completed_native_calls", "native_report_sha256", "request_sha256"}
        and row["stage"] in STAGE_CALLS and type(row["elapsed_seconds"]) in (int, float)
        and row["elapsed_seconds"] >= 0, "closed native stage record required")
    owner = row["owner"]
    require(completed_owner(owner) and owner.get("receipt_sha256") == digest(raw_owner)
        and same_json({k: v for k, v in owner.items()
            if k not in ("receipt_sha256", "supervisor_returncode")}, _decode(raw_owner)),
        "native stage lacks its original completed owner")
    require(type(native) is dict and set(native) == {"schema", "stage", "result", "observations",
        "completed_native_calls", "source_unchanged", "request_sha256"}
        and native["schema"] == NATIVE_SCHEMA and native["stage"] == row["stage"]
        and type(native["result"]) is dict
        and native["source_unchanged"] is True
        and native["request_sha256"] == row["request_sha256"]
        and type(row["completed_native_calls"]) is int
        and type(native["completed_native_calls"]) is int
        and row["completed_native_calls"] == native["completed_native_calls"] == STAGE_CALLS[row["stage"]]
        and type(native["observations"]) is list
        and len(native["observations"]) == native["completed_native_calls"]
        and all(type(item) is dict for item in native["observations"]),
        "native stage request, observations or exact original call count differs")


def check_classic_call(row, name, image_sha, source_sha, *, slot=False, product=None):
    require(type(row) is dict and row.get("name") == name
        and row.get("image_sha256") == image_sha and row.get("source_sha256") == source_sha
        and type(row.get("C_status")) is int and row["C_status"] == 0
        and type(row.get("core_u32")) is int and 0 <= row["core_u32"] <= 0xffffffff
        and row.get("ABI") == ("three-logical-16-byte-slots-and-result" if slot else "classic-six-C-arguments")
        and all(row.get(role + "_storage") == "owned-cfg-" + name + "-" + role + ".bin"
                for role in ("output", "workspace"))
        and all(row.get(key) is True for key in ("source_unchanged", "slots_unchanged", "guards_unchanged",
            "actual_backings_disjoint", "Core_result_zero_extended_u32"))
        and all(_digest(row.get(key)) for key in ("output_sha256", "workspace_sha256")),
        "completed native invocation differs: " + name)
    if product is not None:
        require(row["core_u32"] == len(product) <= LIMIT
            and row["output_sha256"] == digest(product + b"\xa5" * (LIMIT - len(product))),
            "native product or untouched output tail differs: " + name)


def check_pair(left, right, message):
    require(all(left.get(key) == right.get(key) for key in
        ("core_u32", "output_sha256", "workspace_sha256")), message)


def check_entry(value):
    require(same_json(value, {"schema": "hepta.audit.compiler-module-slot-entry.v5",
        "profile": "hia.classic-compiler-slots.v5-linux-x86_64", "callable_offset": ENTRY_OFFSET,
        "descriptor_sha256": DESCRIPTOR_SHA, "image_sha256": IMAGE_SHA, "payload_sha256": PAYLOAD_SHA,
        "entry_symbol": ".hia_compiler_v5_r6m7m7_r3_e0e_p03.f0", "object_index": 3,
        "object_sha256": OBJECT_SHA[3], "symbol_index": 3, "parameters": ["readbuf", "mutbuf", "mutbuf"],
        "returns": ["u32"], "effects": ["read", "write", "trap"], "os_entry_action": "trap",
        "memory_authority_required": "owned-disjoint-readbuf-two-exclusive-mutbuf.v1",
        "pointer_ownership_established": False}), "current v9 module slot descriptor differs")


def check_installation_products(files, native, source_map):
    from experiments.hia_compiler_modules_v5_install.generate_bridge import MAGIC
    from tools.generate_hia_core_json_cli import MAGIC as CLI_MAGIC
    result, calls = native["result"], native["observations"]
    require(type(result) is dict and set(result) == {"paired_images", "bridge_pairs", "module_entry",
        "bridge_prefix_bytes", "compiler_image_sha256", "cli_sha256", "cli_bytes"},
        "closed native installation result required")
    check_entry(result["module_entry"])
    sources = {"bridge-packer": "experiments/hia_compiler_modules_v5_install/bridge_packer.hepta",
        "frontend": "examples/hia_bootstrap/core_json_frontend.hepta",
        "cli-packer": "examples/hia_bootstrap/core_json_cli_packer.hepta"}
    paired = {}
    for index, (role, source) in enumerate(sources.items()):
        image, source_sha = files[role + ".image.bin"], source_map[source]["sha256"]
        left, right = calls[2 * index:2 * index + 2]
        check_classic_call(left, "reference-compile-" + role, COLD_IMAGE_SHA, source_sha, product=image)
        check_classic_call(right, "module-compile-" + role, IMAGE_SHA, source_sha, slot=True, product=image)
        check_pair(left, right, "native module/classic packer source compilation differs")
        paired[role] = {"source_sha256": source_sha, "image_sha256": digest(image), "image_bytes": len(image),
            "full_output_equal": True, "full_workspace_equal": True,
            "reference_observation": 2 * index, "module_observation": 2 * index + 1}
    require(same_json(result["paired_images"], paired), "native packer image summary differs")
    image, adapted = files["compiled.linked"][:-256], files["adapted-compiler.image.bin"]
    frame = struct.pack("<4Q", MAGIC, len(image), ENTRY_OFFSET, 0) + image
    check_classic_call(calls[6], "native-bridge-pack", digest(files["bridge-packer.image.bin"]),
                       digest(frame), product=adapted)
    pairs = []
    sample_sha = source_map["examples/hia_bootstrap/bytesum.hepta"]["sha256"]
    for index, (name, source_sha) in enumerate((("valid_sample", sample_sha),
        ("invalid_source", digest(b"not HIA")), ("short_output", sample_sha), ("short_workspace", sample_sha))):
        left, right = calls[7 + 2 * index:9 + 2 * index]
        check_classic_call(left, "slot-" + name, IMAGE_SHA, source_sha, slot=True)
        check_classic_call(right, "bridge-" + name, digest(adapted), source_sha)
        check_pair(left, right, "classic bridge differs from native true slot entry")
        if name == "short_output":
            require(right["core_u32"] == 0xfffffffe and right["output_sha256"] == digest(b"\xa5" * 16),
                    "short output capacity changed its preimage or status")
        pairs.append({"case": name, "core_u32": right["core_u32"], "full_output_equal": True,
            "full_workspace_equal": True, "output_sha256": right["output_sha256"]})
    require(same_json(result["bridge_pairs"], pairs), "actual bridge pair summary differs")
    frontend, cli = files["frontend.image.bin"], files["hia-core-json"]
    frame = struct.pack("<4Q", CLI_MAGIC, len(frontend), len(adapted), 1) + frontend + adapted
    check_classic_call(calls[15], "native-cli-pack", digest(files["cli-packer.image.bin"]), digest(frame), product=cli)
    require(len(frame) <= LIMIT and result["compiler_image_sha256"] == digest(adapted)
        and result["cli_sha256"] == digest(cli) and type(result["cli_bytes"]) is int
        and result["cli_bytes"] == len(cli) and type(result["bridge_prefix_bytes"]) is int
        and result["bridge_prefix_bytes"] == len(template()[0]) == 99,
        "native classic compiler/CLI extent differs")


def check_products(files, natives, proof, source_map):
    for index, (role, (_path, source_sha, _image_sha, _size)) in enumerate(OWNER_ROLES.items()):
        check_classic_call(natives["owners"]["observations"][index], role, COLD_IMAGE_SHA,
                           source_sha, product=files[role + "-owner.image.bin"])
    compiled = proof["compiled"]
    check_entry(compiled.get("entry"))
    modules, graph = compiled.get("modules"), compiled.get("graph")
    require(type(modules) is list and len(modules) == 4 and all(type(row) is dict for row in modules)
        and all(type(row.get("declared_budget")) is dict
            and all(type(row["declared_budget"].get(key)) is int and row["declared_budget"][key] >= 0
                    for key in ("functions", "blocks", "ops")) for row in modules)
        and type(graph) is dict
        and compiled.get("workspace_sha256") == WORKSPACE_SHA
        and compiled.get("descriptor_sha256") == DESCRIPTOR_SHA
        and compiled.get("linked_payload_sha256") == PAYLOAD_SHA
        and compiled.get("linked_image_sha256") == IMAGE_SHA
        and compiled.get("linked_image_bytes") == IMAGE_BYTES
        and compiled.get("linked_payload_bytes") == IMAGE_BYTES + 256
        and compiled.get("status") == "NATIVE_WORKSPACE_COMPILED_UNEXECUTED"
        and compiled.get("target_image_loaded") is False and compiled.get("target_image_executed") is False
        and graph.get("functions") == 126 and graph.get("calls") == 1815 and graph.get("imports") == 121
        and graph.get("whole_Core_admitted_before_module_inputs") is True
        and tuple(row.get("object_sha256") for row in modules) == OBJECT_SHA
        and tuple(sum(row["declared_budget"][key] for row in modules)
                  for key in ("functions", "blocks", "ops")) == (126, 1520, 8057),
        "whole current compiler module graph or source counts differ")
    calls = natives["compiler"]["observations"]
    roles = ("graph", "frontend", "object", "frontend", "object", "frontend", "object", "frontend", "object", "linker")
    for index, (row, role) in enumerate(zip(calls, roles, strict=True)):
        require(row.get("role") == role and type(row.get("sequence")) is int and row["sequence"] == index
            and row.get("image_sha256") == OWNER_ROLES[role][2]
            and all(row.get(key) is True for key in ("full_RAX_zero_extended_u32", "source_unchanged",
                "guards_unchanged", "RX_bytes_unchanged", "actual_backings_disjoint")),
            "current compiler graph/frontend/object/link native sequence differs")
    for index, module in enumerate(modules):
        require(module.get("source_index") == index and module.get("frontend_sequence") == 2 * index + 1
            and module.get("object_sequence") == 2 * index + 2
            and module.get("frontend_equals_independent_frame") is True
            and calls[2 * index + 2]["core_u32"] == len(files[f"module-{index:03d}.o"]),
            "current compiler object differs from its native module observation")
    successor = proof["successor"]
    check_entry(successor.get("entry"))
    require(successor.get("current_full_source_reproduced_cold_B3") is True,
            "whole current compiler successor evidence absent")
    from tools.qualify_hia_selfhost import mutate_compiler
    complete = _read(ROOT / "examples/hia_bootstrap/selfhost.hepta", SOURCE_FILE_LIMIT).raw
    cases = (("complete-v9", SOURCE_SHA, COLD_IMAGE_BYTES),
        ("modified-v9", digest(mutate_compiler(complete)), COLD_IMAGE_BYTES),
        ("sample", source_map["examples/hia_bootstrap/bytesum.hepta"]["sha256"], 1549),
        ("malformed", digest(b"hia-asm.v1 hepta.hia.program.v9\n"), 0xffffffff))
    paired = []
    for index, (name, source_sha, status) in enumerate(cases):
        left, right = natives["successor"]["observations"][2 * index:2 * index + 2]
        product = files["cold-compiler.image.bin"] if index == 0 else None
        check_classic_call(left, name + "-module", IMAGE_SHA, source_sha, slot=True, product=product)
        check_classic_call(right, name + "-classic", COLD_IMAGE_SHA, source_sha, product=product)
        check_pair(left, right, "current module/full cold compiler successor differs")
        require(left["core_u32"] == status, "current compiler successor status differs")
        paired.append({"case": name, "status": status, "full_output_equal": True,
            "full_workspace_equal": True, "output_sha256": left["output_sha256"]})
    require(same_json(successor.get("paired"), paired), "current compiler successor summary differs")
    check_installation_products(files, natives["installation"], source_map)


def check_layout(files, proof, legacy):
    """Admit current-source bytes and original builder observations; no execution."""
    require(set(files) == set(IMAGE_FILES + RECORD_FILES), "closed current-module installation files required")
    payload = files["compiled.linked"]
    require(digest(payload) == PAYLOAD_SHA and len(payload) == IMAGE_BYTES + 256
        and digest(payload[:-256]) == IMAGE_SHA, "current complete v9 module image differs")
    require(tuple(digest(files[f"module-{i:03d}.o"]) for i in range(4)) == OBJECT_SHA,
            "current complete v9 module objects differ")
    for role, (_path, _source_sha, image_sha, size) in OWNER_ROLES.items():
        raw = files[role + "-owner.image.bin"]
        require(len(raw) == size and digest(raw) == image_sha, "actual word64 compiler owner differs")
    cold_image = files["cold-compiler.image.bin"]
    require(len(cold_image) == COLD_IMAGE_BYTES and digest(cold_image) == COLD_IMAGE_SHA,
            "current source cold B3 differs")
    from tools.build_hia_json_preflight import admit_cold_build
    admit_cold_build(cold_image, files["cold-report.json"])
    require(type(proof) is dict and set(proof) == {"schema", "status", "head", "script_sha256",
        "source_checkout", "stages", "source_map_sha256", "cold_report_sha256", "compiler_source_sha256",
        "scope", "owners", "compiled", "successor", "installation", "source_unchanged"}
        and proof.get("schema") == BUILD_SCHEMA
        and proof.get("status") == "CURRENT_V9_MODULE_WORKER_INSTALLATION_PASS"
        and proof.get("source_unchanged") is True
        and proof.get("source_map_sha256") == digest(files["source-map.json"])
        and proof.get("cold_report_sha256") == digest(files["cold-report.json"])
        and proof.get("compiler_source_sha256") == SOURCE_SHA
        and same_json(proof.get("scope"), installation_scope()), "current-module build provenance differs")
    source_map = _decode(files["source-map.json"])["files"]
    checkout = proof["source_checkout"]
    require(type(checkout) is dict and set(checkout) == {"head", "tree", "files", "file_inventory_sha256"}
        and type(checkout["head"]) is str and len(checkout["head"]) == 40
        and all(c in "0123456789abcdef" for c in checkout["head"])
        and type(checkout["tree"]) is str and len(checkout["tree"]) == 40
        and all(c in "0123456789abcdef" for c in checkout["tree"])
        and type(checkout["files"]) is int and checkout["files"] >= len(source_map)
        and _digest(checkout["file_inventory_sha256"])
        and proof["head"] == checkout["head"]
        and proof["script_sha256"] == source_map["experiments/hia_compiler_modules_v9_worker/build.py"]["sha256"]
        and same_json(proof["owners"], owner_specs()), "exact source checkout or owner build differs")
    stages = proof.get("stages")
    require(type(stages) is list and all(type(row) is dict for row in stages)
        and [row.get("stage") for row in stages] == list(STAGE_CALLS),
        "four original bounded native stages required")
    natives = {}
    for row in stages:
        stage = row["stage"]
        native_raw, request_raw = files[stage + "-native.json"], files[stage + "-request.json"]
        native, request = _decode(native_raw), _decode(request_raw)
        check_stage(row, native, files[stage + "-owner.json"])
        require(row["native_report_sha256"] == digest(native_raw)
            and row["request_sha256"] == digest(request_raw), "original native stage byte binding differs")
        check_request(request, stage, digest(files["source-map.json"]))
        require(same_json(request["prior"], {name: digest(canonical(stages[list(STAGE_CALLS).index(name)]))
            for name in PRIOR_STAGES[stage]}), "original bounded native stage lineage differs")
        result = {"owners": proof["owners"]} if stage == "owners" else proof["compiled" if stage == "compiler" else stage]
        require(same_json(native["result"], result), "native product summary differs from retained observation")
        if stage == "owners":
            require(request["seed_files"]["cold-report.json"] == digest(files["cold-report.json"]),
                    "original native owner seed cold report differs")
        natives[stage] = native
    check_products(files, natives, proof, source_map)
    prefix, holes = template()
    expected = bytearray(prefix)
    struct.pack_into("<i", expected, holes["call_displacement"],
                     len(prefix) + ENTRY_OFFSET - holes["call_displacement"] - 4)
    adapted = files["adapted-compiler.image.bin"]
    require(adapted == bytes(expected) + payload[:-256], "native bridge layout differs")
    from tools.generate_hia_core_json_cli import template as cli_template
    cli_prefix, cli_holes = cli_template()
    frontend, executable = files["frontend.image.bin"], files["hia-core-json"]
    expected = bytearray(cli_prefix + frontend + adapted)
    struct.pack_into("<QQ", expected, 96, len(expected), len(expected))
    struct.pack_into("<I", expected, cli_holes["profile"], 1)
    struct.pack_into("<i", expected, cli_holes["frontend"], len(cli_prefix) - cli_holes["frontend"] - 4)
    struct.pack_into("<i", expected, cli_holes["compiler"],
                     len(cli_prefix) + len(frontend) - cli_holes["compiler"] - 4)
    require(executable == bytes(expected) and len(executable) <= LIMIT, "native CLI packing layout differs")
    require(legacy["compiler_sha256"] == digest(adapted)
        and legacy["frontend_sha256"] == digest(frontend)
        and legacy["packer_sha256"] == digest(files["cli-packer.image.bin"])
        and legacy["executable_sha256"] == digest(executable)
        and legacy["cold_report_sha256"] is None, "module-built delivery provenance differs")


class ModuleV9Selection:
    def __init__(self, path, expected_sha256):
        path = Path(path).absolute()
        require(_digest(expected_sha256), "exact current-module manifest SHA256 required")
        manifest = _read(path, MANIFEST_LIMIT)
        require(digest(manifest.raw) == expected_sha256, "current-module manifest differs from its operator pin")
        value = _decode(manifest.raw)
        require(type(value) is dict and set(value) == {"schema", "profile", "target", "qualification",
            "source_map_sha256", "compiler_manifest_sha256", "files"}
            and value["schema"] == SCHEMA and value["profile"] == PROFILE and value["target"] == TARGET
            and value["qualification"] == "development" and _digest(value["source_map_sha256"])
            and _digest(value["compiler_manifest_sha256"]) and type(value["files"]) is dict
            and set(value["files"]) == set(IMAGE_FILES + RECORD_FILES), "closed v9 module installation required")
        self.snapshots = [(manifest, MANIFEST_LIMIT)]
        files = {}
        for name in IMAGE_FILES + RECORD_FILES:
            item = _read(path.parent / name, LIMIT)
            require(same_json(value["files"][name], {"bytes": len(item.raw), "sha256": digest(item.raw)}),
                    "current-module retained artifact differs: " + name)
            files[name] = item.raw
            self.snapshots.append((item, LIMIT))
        current_sources, captures = capture_sources()
        require(files["source-map.json"] == current_sources and digest(current_sources) == value["source_map_sha256"],
                "current-module installation source closure differs")
        self.source_names = source_paths()
        self.snapshots.extend((item, SOURCE_FILE_LIMIT) for item in captures)
        self.base_path = path.parent / "compiler-manifest.json"
        self.base = _Selection(self.base_path, value["compiler_manifest_sha256"])
        proof = _decode(files["build-observations.json"])
        check_layout(files, proof, self.base.value)
        self.value, self.sha256, self.proof = value, expected_sha256, proof
        self._metadata_preimage = canonical({"manifest": value, "proof": proof})
        self.check()

    def check(self):
        check_repository_imports()
        require(source_paths() == self.source_names, "current-module source member set changed")
        require(canonical({"manifest": self.value, "proof": self.proof}) == self._metadata_preimage,
                "current-module selection metadata changed")
        self.base.check()
        for item, limit in self.snapshots:
            require(_read(item.path, limit) == item, "current-module selection changed during use")

    def _identity_fields(self):
        return deepcopy({"schema": SCHEMA, "profile": PROFILE, "manifest_sha256": self.sha256,
            "source_map_sha256": self.value["source_map_sha256"], "compiler_source_sha256": SOURCE_SHA,
            "linked_payload_sha256": PAYLOAD_SHA, "linked_image_sha256": IMAGE_SHA,
            "qualification": "development", "scope": installation_scope()})

    def identity(self):
        self.check()
        return self._identity_fields()


class ModuleV9Producer(SelfhostProducer):
    core_schemas = ("hepta.hia.program.v8", "hepta.hia.program.v9")
    object_only_runtime = True

    def __init__(self, manifest, manifest_sha256):
        self.module_selection = ModuleV9Selection(manifest, manifest_sha256)
        super().__init__(self.module_selection.base_path,
                         self.module_selection.value["compiler_manifest_sha256"])

    @staticmethod
    def require_core(program):
        from .hia_program import VerifiedProgram, verify_program
        checked = program if type(program) is VerifiedProgram else verify_program(program)
        require(checked.structured_bytes is None
            and checked.as_dict().get("schema") in {"hepta.hia.program.v8", "hepta.hia.program.v9"},
            "selected current-module producer requires explicit primitive Core v8 or v9")
        return checked

    def description(self):
        value = super().description()
        value["module_installation"] = self.module_selection.identity()
        return value

    def build(self, program, output, **kwargs):
        deadline = time.monotonic() + kwargs["timeout_seconds"]
        self.module_selection.check()
        kwargs["timeout_seconds"] = deadline - time.monotonic()
        result = super().build(program, output, **kwargs)
        result["module_installation"] = self.module_selection.identity()
        if time.monotonic() >= deadline:
            raise SelfhostBuildRejected("E_HIA_SELFHOST_TIMEOUT", "v9 module selection exhausted the original build deadline")
        return result

    def check_receipt(self, receipt, program, data):
        super().check_receipt(receipt, program, data)
        require(same_json(receipt.get("module_installation"), self.module_selection.identity()),
                "receipt belongs to another v9 module installation")


@contextmanager
def module_compiler_v9_scope(manifest, manifest_sha256):
    require(COMPILER_PRODUCER.get() is None, "another compiler producer is already selected")
    producer = ModuleV9Producer(manifest, manifest_sha256)
    token = COMPILER_PRODUCER.set(producer)
    try:
        yield producer
    finally:
        COMPILER_PRODUCER.reset(token)
