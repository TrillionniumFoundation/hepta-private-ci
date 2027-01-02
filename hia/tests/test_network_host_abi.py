#!/usr/bin/env python3
"""Check real HIA buffers against literal fixtures and a Python wire model.

This raw ABI gate does not execute or replace the original Rust/public oracle.
"""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import itertools
import json
from pathlib import Path
import random
import re
import struct
import threading

from toolchain_identity import compiler_identity
from native_archive_admission import (
    admit as admit_archive,
    link_fields as archive_link_fields,
)
from native_producer_admission import (
    admit as admit_source_producer,
    compilation as source_compilation,
    native_mode,
)
from native_link_receipt_admission import admit as admit_link_receipt
from native_fd_link_receipt_admission import admit as admit_fd_link_receipt


INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
GUARD = bytes(range(1, 34))
SPACE = (
    set(range(9, 14))
    | {32, 133, 160, 5760, 8232, 8233, 8239, 8287, 12288}
    | set(range(8192, 8203))
)
TRIM = "".join(map(chr, sorted(SPACE)))
HEPTA_REVISION = "0de5657a80f96b138525ac7ee9ce11712a83a10d"
COMPILER_SHA = "76fe758bc49499046169a5b4798c31d57366344c23530b35bc489e4008639273"
MODULES = [
    "seek_sequence",
    "utf8_boundaries",
    "utf8_prefix",
    "metric_tag",
    "markdown_location",
    "ascii_json_fragment",
    "truncate",
    "token_budget",
    "source_file",
    "file_update",
    "parser",
    "patch_effects",
    "unified_diff",
    "patch_summary",
    "patch_application",
    "patch_standalone",
    "uuid_find",
    "template_parse",
    "template_render",
    "template_index",
    "uuid_matches",
    "template_parser",
    "prefix_match",
    "prefix_admission",
    "policy_summary",
    "network_domains",
    "allowed_prefixes",
    "command_dispatch",
    "network_host",
]

FULL_MODULE_PROFILES = {
    "full-native29": MODULES,
    "full-native30": [*MODULES, "output_lines"],
    "full-native31": [*MODULES, "output_lines", "output_item_budget"],
    "full-native32": [
        *MODULES,
        "output_lines",
        "output_item_budget",
        "format_env_display",
    ],
    "full-native33": [
        *MODULES,
        "output_lines",
        "output_item_budget",
        "format_env_display",
        "citation_stream_parser",
    ],
    "full-native34": [
        *MODULES,
        "output_lines",
        "output_item_budget",
        "format_env_display",
        "citation_stream_parser",
        "proposed_plan_parser",
    ],
    "full-native35": [
        *MODULES,
        "output_lines",
        "output_item_budget",
        "format_env_display",
        "citation_stream_parser",
        "proposed_plan_parser",
        "fuzzy_match",
    ],
    "full-native36": [
        *MODULES,
        "output_lines",
        "output_item_budget",
        "format_env_display",
        "citation_stream_parser",
        "proposed_plan_parser",
        "fuzzy_match",
        "utf8_stream",
    ],
    "full-native37": [
        *MODULES,
        "output_lines",
        "output_item_budget",
        "format_env_display",
        "citation_stream_parser",
        "proposed_plan_parser",
        "fuzzy_match",
        "utf8_stream",
        "inline_hidden_tag",
    ],
    "full-native38": [
        *MODULES,
        "output_lines",
        "output_item_budget",
        "format_env_display",
        "citation_stream_parser",
        "proposed_plan_parser",
        "fuzzy_match",
        "utf8_stream",
        "inline_hidden_tag",
        "assistant_text",
    ],
    "full-native39": [
        *MODULES,
        "output_lines",
        "output_item_budget",
        "format_env_display",
        "citation_stream_parser",
        "proposed_plan_parser",
        "fuzzy_match",
        "utf8_stream",
        "inline_hidden_tag",
        "assistant_text",
        "stream_text_helpers",
    ],
    "full-native40": [
        *MODULES,
        "output_lines",
        "output_item_budget",
        "format_env_display",
        "citation_stream_parser",
        "proposed_plan_parser",
        "fuzzy_match",
        "utf8_stream",
        "inline_hidden_tag",
        "assistant_text",
        "stream_text_helpers",
        "output_text_helpers",
    ],
    "full-native41": [
        *MODULES,
        "output_lines",
        "output_item_budget",
        "format_env_display",
        "citation_stream_parser",
        "proposed_plan_parser",
        "fuzzy_match",
        "utf8_stream",
        "inline_hidden_tag",
        "assistant_text",
        "stream_text_helpers",
        "output_text_helpers",
        "responses_dispatch",
    ],
    "full-native42": [
        *MODULES,
        "output_lines",
        "output_item_budget",
        "format_env_display",
        "citation_stream_parser",
        "proposed_plan_parser",
        "fuzzy_match",
        "utf8_stream",
        "inline_hidden_tag",
        "assistant_text",
        "stream_text_helpers",
        "output_text_helpers",
        "responses_dispatch",
        "responses_stream_state",
    ],
    "full-native43": [
        *MODULES,
        "output_lines",
        "output_item_budget",
        "format_env_display",
        "citation_stream_parser",
        "proposed_plan_parser",
        "fuzzy_match",
        "utf8_stream",
        "inline_hidden_tag",
        "assistant_text",
        "stream_text_helpers",
        "output_text_helpers",
        "responses_dispatch",
        "responses_stream_state",
        "responses_websocket_state",
    ],
    "full-native44": [
        *MODULES,
        "output_lines",
        "output_item_budget",
        "format_env_display",
        "citation_stream_parser",
        "proposed_plan_parser",
        "fuzzy_match",
        "utf8_stream",
        "inline_hidden_tag",
        "assistant_text",
        "stream_text_helpers",
        "output_text_helpers",
        "responses_dispatch",
        "responses_stream_state",
        "responses_websocket_state",
        "request_retry",
    ],
}


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


def model(raw):
    """Independent contract model, explicitly not the original Rust oracle."""
    host = raw.decode("utf-8").strip(TRIM)
    if not host:
        return 1, b""
    if "://" in host or any(value in host for value in "/?#"):
        return 2, b""
    if host.startswith("["):
        close = host.find("]")
        if close < 0:
            return 3, b""
        rest = host[close + 1 :]
        if rest and not (
            rest.startswith(":") and rest[1:] and all("0" <= c <= "9" for c in rest[1:])
        ):
            return 4, b""
        host = host[1:close]
    elif host.count(":") == 1:
        candidate, port = host.rsplit(":", 1)
        if candidate and port and all("0" <= c <= "9" for c in port):
            host = candidate
    normalized = host.rstrip(".").strip(TRIM).encode("utf-8").lower()
    if not normalized:
        return 1, b""
    if b"*" in normalized:
        return 5, b""
    if any(ord(c) in SPACE for c in normalized.decode("utf-8")):
        return 6, b""
    return 0, normalized


def expected(raw, control, capacity):
    if len(control) != 32:
        return INVALID, b""
    version, mode, count, reserved = struct.unpack("<4Q", control)
    if version != 1 or mode not in (0, 1) or reserved:
        return INVALID, b""
    if (mode == 0 and count) or (mode == 1 and not 0 < count <= len(raw)):
        return INVALID, b""
    try:
        tag, value = model(raw)
    except UnicodeDecodeError:
        return INVALID, b""
    if mode == 0:
        return (SHORT, b"") if capacity < 16 else (0, words(tag, len(value)))
    if tag or len(value) != count:
        return INVALID, b""
    return (SHORT, b"") if capacity < count else (0, value)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def profile_module_count(source, profile):
    """Return the exact requested inventory size, including the current lock."""
    if profile in FULL_MODULE_PROFILES:
        return len(FULL_MODULE_PROFILES[profile])
    if profile != "current-locked":
        raise RuntimeError("unknown complete build profile: " + profile)
    lock = json.loads((source.parent / "toolchain.json").read_bytes())
    modules = lock.get("modules")
    if (
        not isinstance(modules, list)
        or not modules
        or any(
            not isinstance(name, str) or not re.fullmatch(r"[a-z0-9_]+", name)
            for name in modules
        )
        or len(modules) != len(set(modules))
    ):
        raise RuntimeError("current lock has an empty or invalid module inventory")
    return len(modules)


# BEGIN EXACT GAUSSIAN OWNED ARTIFACT ADMISSION
GAUSSIAN_OWNED_MODULES = ("gaussian_pairwise_frame", "gaussian_pairwise_forecast")
GAUSSIAN_ALLOCATION_DOMAINS = {
    "gaussian_pairwise_frame": {
        "maximum_live_payload_bytes": 62984,
        "maximum_seed_allocations": 3,
        "maximum_step_allocations": 4,
        "scope": "source bound; allocator bookkeeping and call time measured separately",
    },
    "gaussian_pairwise_forecast": {
        "maximum_live_payload_bytes": 36720,
        "maximum_forecast_allocations": 3,
        "scope": "source bound; allocator bookkeeping and call time measured separately",
    },
}


def gaussian_owned_inputs(source, lock, build, bind):
    """Bind both exact owned routes without changing pure-module admission."""
    import importlib.util

    present = [name for name in GAUSSIAN_OWNED_MODULES if name in lock["modules"]]
    field = "gaussian_pairwise_allocator_profile"
    if not present:
        if field in lock or field in build:
            raise RuntimeError("orphan Gaussian allocator profile")
        return None
    if (
        lock.get(field) != "libc-calloc-free-v1"
        or build.get(field) != "libc-calloc-free-v1"
        or build.get("schema") != "codex.hia.native-build.v1"
        or build.get("build_mode") != "native-selfhost"
    ):
        raise RuntimeError(
            "Gaussian allocator requires the exact complete native-selfhost profile"
        )
    for path, key in (
        ("owned_allocator_backend.py", "owned_build_helper_sha256"),
        ("cargo_owned_build.rs", "owned_cargo_helper_sha256"),
        ("cargo_owned_object.rs", "owned_object_helper_sha256"),
    ):
        bind(source.parent / path, build[key])
    path = source.parent / "owned_allocator_backend.py"
    spec = importlib.util.spec_from_file_location(
        "current_gaussian_owned_admission", path
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load the bound Gaussian object admission")
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    if (
        api.MODULE != GAUSSIAN_OWNED_MODULES[0]
        or api.MODULES != GAUSSIAN_OWNED_MODULES
        or api.PROFILE != "libc-calloc-free-v1"
        or api.admitted_profile(lock, seed_only=False) != api.PROFILE
        or api.PROFILE_FIELDS
        != (
            "allocator_profile",
            "owned_build_helper_sha256",
            "owned_cargo_helper_sha256",
            "owned_object_helper_sha256",
        )
    ):
        raise RuntimeError("bound Gaussian allocator helper contract differs")
    return api


def gaussian_owned_link(api, directory, name, module, build, fields, bind):
    """Verify the complete named object and the distinct canonical owned receipt."""
    if (
        name not in GAUSSIAN_OWNED_MODULES
        or name not in api.MODULES
        or module.get("allocator_profile") != api.PROFILE
    ):
        raise RuntimeError("allocator artifacts require their exact explicit module")
    original_fields = (
        "module",
        "target",
        "mode",
        "revision",
        "symbol",
        "object",
        "archive",
        "archive_member",
        "source_sha256",
        "toolchain_lock_sha256",
        "build_driver_sha256",
        "cargo_helper_sha256",
        "object_sha256",
        "text_sha256",
        "archive_sha256",
        "compiler_sha256",
        "build_report_sha256",
    )
    if tuple(fields) != original_fields:
        raise RuntimeError("Gaussian owned receipt lost original field order")
    domain = GAUSSIAN_ALLOCATION_DOMAINS[name]
    canonical = lambda value: json.dumps(value, sort_keys=True, allow_nan=False)
    if canonical(module.get("allocation_domain")) != canonical(domain):
        raise RuntimeError("Gaussian allocation domain differs")
    link = module["codex_link_abi"]
    named_path = directory / link["object"]
    bind(named_path, link["object_sha256"])
    actual = api.inspect_named_object(named_path.read_bytes(), fields["symbol"])
    if (
        canonical(actual) != canonical(module.get("named_owned_inventory"))
        or actual["text_sha256"] != link["text_sha256"]
    ):
        raise RuntimeError("Gaussian named object inventory differs")
    api.require_same_relocations(module["object_inventory"], actual)
    values = dict(fields)
    values.update(
        allocator_profile=api.PROFILE,
        owned_build_helper_sha256=build["owned_build_helper_sha256"],
        owned_cargo_helper_sha256=build["owned_cargo_helper_sha256"],
        owned_object_helper_sha256=build["owned_object_helper_sha256"],
    )
    expected = "codex.hia.owned-static-link.v1\n" + "".join(
        f"{key}={value}\n" for key, value in values.items()
    )
    return expected, directory / f"{name}.owned.link"


# END EXACT GAUSSIAN OWNED ARTIFACT ADMISSION


def native_inputs(library, source, profile, report):
    """Bind existing artifacts only; never load or execute native code here."""
    compiler_sha = COMPILER_SHA
    library = library.resolve(strict=True)
    directory = library.parent
    build_path = directory / "build.json"
    build = json.loads(build_path.read_bytes())
    inputs = report["inputs"] = {}

    def bind(path, expected=None, size=None):
        actual = sha(path)
        inputs[str(path)] = actual
        if expected is not None and actual != expected:
            raise RuntimeError(f"native input identity mismatch: {path}")
        if size is not None and path.stat().st_size != size:
            raise RuntimeError(f"native input size mismatch: {path}")
        return actual

    bind(build_path)
    source_sha = bind(source)
    bind(Path(__file__).resolve())
    if library.name != "network_host.so":
        raise RuntimeError("raw gate requires the network_host.so f0 entry")
    schema = build.get("schema")
    if profile == "local-incremental":
        if (
            schema != "codex.hia.network-host.local-incremental-build.v1"
            or build.get("passed") is not True
            or build.get("compiler_bootstrap_rerun") is not False
            or build.get("source_sha256") != source_sha
            or build.get("compiler_sha256") != compiler_sha
            or build.get("entry_profile") != "borrowed-buffers-u32-v1"
            or build.get("protected_unchanged") is not True
            or build.get("inputs_unchanged") is not True
            or build.get("protected_before") != build.get("protected_after")
            or build.get("protected_after", {}).get("head") != HEPTA_REVISION
        ):
            raise RuntimeError("incremental build/source/compiler identity is invalid")
        names = [
            "network_host.so",
            "network_host.o",
            "network_host.hepta",
            "network_host.namespaced.o",
            "libcodex_hia_network_host.a",
            "libcodex_hia_network_host.so",
            "compiler.image.bin",
        ]
        for name in names:
            expected = build["artifacts"][name]
            bind(directory / name, expected["sha256"], expected["bytes"])
        if (
            inputs[str(directory / "compiler.image.bin")] != compiler_sha
            or inputs[str(directory / "network_host.hepta")] != source_sha
            or build["compilation"]["status"] != "returned"
            or build["compilation"]["abi_status"] != 0
            or build["compilation"]["image_sha256"] != compiler_sha
            or build["compilation"]["produced_sha256"]
            != inputs[str(directory / "network_host.o")]
            or build["object_inventory"]["object_sha256"]
            != inputs[str(directory / "network_host.o")]
        ):
            raise RuntimeError("incremental compiler/object binding is invalid")
        report["native_build"] = {
            "schema": schema,
            "profile": profile,
            "module_count": 1,
            "compiler_generations_verified": [],
            "full29_manifest_verified": False,
            "compiler_bootstrap_rerun": False,
            "scope": "One existing module compiled by a reused B3; no full twenty-nine-module bootstrap claim.",
        }
    elif profile in FULL_MODULE_PROFILES or profile == "current-locked":
        modules = FULL_MODULE_PROFILES.get(profile)
        source_producer = native_mode(build) if profile == "current-locked" else False
        if profile != "current-locked" and schema != "codex.hia.native-build.v1":
            raise RuntimeError(
                f"{profile} profile rejects incremental or unknown schemas"
            )
        lock_path = source.parent / "toolchain.json"
        lock = json.loads(lock_path.read_bytes())
        expected_revision = HEPTA_REVISION
        if profile in ("full-native44", "current-locked"):
            expected_revision, compiler_sha = compiler_identity(lock)
        if profile == "current-locked":
            profile_module_count(source, profile)
            modules = lock["modules"]
        entry_profiles = {
            "token_budget": "u64-pair-to-u64-v1",
            "prefix_admission": "u64-pair-to-u64-v1",
        }
        if profile == "current-locked" and "neuron_phase_belief" in modules:
            entry_profiles["neuron_phase_belief"] = "borrowed-buffers-u32-v1"
        if profile == "current-locked":
            for name in GAUSSIAN_OWNED_MODULES:
                if name in modules:
                    entry_profiles[name] = "borrowed-buffers-u32-v1"
        if (
            build.get("status") != "built"
            or (not source_producer and build.get("build_mode") != "native-selfhost")
            or build.get("compiler_fixed_point") is not True
            or build.get("compiler_sha256") != compiler_sha
            or build.get("toolchain") != lock
            or lock.get("revision") != expected_revision
            or lock.get("target") != "x86_64-unknown-linux-gnu"
            or lock.get("modules") != modules
            or set(build.get("modules", {})) != set(modules)
            or lock.get("entry_profiles") != entry_profiles
        ):
            raise RuntimeError(f"{profile} lock/compiler/module contract is invalid")
        bind(lock_path, build["toolchain_lock_sha256"])
        bind(source.parent / "build.py", build["build_driver_sha256"])
        bind(source.parent / "cargo_build.rs", build["cargo_helper_sha256"])
        owned_api = (
            gaussian_owned_inputs(source, lock, build, bind)
            if profile == "current-locked"
            else None
        )
        if source_producer:
            for path, expected in admit_source_producer(
                directory, build, source.parent
            ).items():
                bind(path, expected)
        if profile == "current-locked":
            for path, expected in admit_archive(
                directory, build, source.parent
            ).items():
                bind(path, expected)
            for path, expected in admit_link_receipt(
                directory, build, source.parent
            ).items():
                bind(path, expected)
            for path, expected in admit_fd_link_receipt(
                directory, build, source.parent
            ).items():
                bind(path, expected)
        generations = build["bootstrap_generations"]
        if [item["case"] for item in generations] != ["B1", "B2", "B3"]:
            raise RuntimeError(
                f"{profile} requires exactly three ordered compiler generations"
            )
        for index, generation in enumerate(generations):
            name = generation["case"]
            image = directory / "bootstrap" / f"{name}.image.bin"
            if (
                generation["status"] != "returned"
                or generation["abi_status"] != 0
                or generation["source_unchanged"] is not True
                or generation["produced_sha256"] != compiler_sha
                or generation["format"]
                != ("seed-shared" if index == 0 else "flat-x86-64")
                or generation["forbidden_compiler_modules_loaded"]
                or (index and generation["artifact_sha256"] != compiler_sha)
            ):
                raise RuntimeError(f"{profile} compiler generation is invalid: {name}")
            bind(image, compiler_sha, generation["produced_bytes"])
        for name in modules:
            module = build["modules"][name]
            link = module["codex_link_abi"]
            owned = owned_api is not None and name in owned_api.MODULES
            symbol = "codex_hia_" + name
            profile_name = (
                "u64-pair-to-u64-v1"
                if name in ("prefix_admission", "token_budget")
                else "borrowed-buffers-u32-v1"
            )
            if (
                module["entry_profile"] != profile_name
                or (
                    not source_producer
                    and (
                        module["compilation"]["status"] != "returned"
                        or module["compilation"]["abi_status"] != 0
                        or module["compilation"]["image_sha256"] != compiler_sha
                        or module["compilation"]["source_unchanged"] is not True
                    )
                )
                or link["symbol"] != symbol
                or link["defined_symbols"] != [symbol]
                or (
                    link["undefined_symbols"] != ["calloc", "free"]
                    if owned
                    else link["undefined_symbols"]
                )
                or link["archive_member"] != "hia.o"
                or link["archive"] != f"lib{symbol}.a"
                or link["library"] != f"lib{symbol}.so"
                or link["object"] != f"{name}.namespaced.o"
            ):
                raise RuntimeError(f"{profile} module binding is invalid: {name}")
            bind(source.parent / f"{name}.hepta", module["source_sha256"])
            bind(
                directory / f"{name}.so",
                module["library_sha256"],
                module["library_bytes"],
            )
            object_sha = bind(
                directory / f"{name}.o", module["object_inventory"]["object_sha256"]
            )
            if object_sha != module["compilation"]["produced_sha256"]:
                raise RuntimeError(f"{profile} emitted object mismatch: {name}")
            bind(
                directory / link["archive"],
                link["archive_sha256"],
                link["archive_bytes"],
            )
            bind(directory / link["object"], link["object_sha256"])
            bind(directory / link["library"], link["library_sha256"])
            if source_producer:
                source_compilation(build, module, name, directory)
            compilation = module["compilation"]
            compiler_input = directory / f"{name}.input.bin"
            input_sha = bind(
                compiler_input, compilation["source_sha256"], compilation["input_bytes"]
            )
            if compilation["input_sha256"] != input_sha or (
                not source_producer
                and (
                    compilation["artifact_sha256"] != compiler_sha
                    or compilation["forbidden_compiler_modules_loaded"]
                )
            ):
                raise RuntimeError(f"{profile} actual compiler input mismatch: {name}")
            fields = {
                "module": name,
                "target": lock["target"],
                "mode": build["build_mode"],
                "revision": lock["revision"],
                "symbol": symbol,
                "object": link["object"],
                "archive": link["archive"],
                "archive_member": "hia.o",
                "source_sha256": module["source_sha256"],
                "toolchain_lock_sha256": build["toolchain_lock_sha256"],
                "build_driver_sha256": build["build_driver_sha256"],
                "cargo_helper_sha256": build["cargo_helper_sha256"],
                "object_sha256": link["object_sha256"],
                "text_sha256": link["text_sha256"],
                "archive_sha256": link["archive_sha256"],
                "compiler_sha256": compiler_sha,
                "build_report_sha256": inputs[str(build_path)],
            }
            # Exact field order from the unchanged builder and Cargo helper.
            fields.update(archive_link_fields(build, module))
            if owned:
                expected_link, receipt = gaussian_owned_link(
                    owned_api, directory, name, module, build, fields, bind
                )
            else:
                if module.get("allocator_profile") is not None:
                    raise RuntimeError("allocator profile on an ordinary module")
                version = build["schema"].rsplit(".", 1)[1]
                expected_link = f"codex.hia.static-link.{version}\n" + "".join(
                    f"{key}={value}\n" for key, value in fields.items()
                )
                receipt = directory / f"{name}.link"
            bind(receipt)
            if receipt.read_bytes() != expected_link.encode("ascii"):
                raise RuntimeError(
                    f"{profile} actual static-link receipt mismatch: {name}"
                )
        if profile == "current-locked":
            roles_path = source.parent / "joint_module_roles.json"
            bind(roles_path)
            roles = json.loads(roles_path.read_bytes())
            rows = roles.get("modules", [])
            if (
                roles.get("schema") != "codex.hia.joint-module-roles.v1"
                or len(rows) != len(modules)
                or {row["module"] for row in rows} != set(modules)
            ):
                raise RuntimeError(
                    "current source roles differ from the complete build"
                )
            for row in rows:
                name = row["module"]
                if (
                    row["hia_source"] != f"hia/{name}.hepta"
                    or row["source_sha256"] != build["modules"][name]["source_sha256"]
                    or row["entry_profile"] != build["modules"][name]["entry_profile"]
                ):
                    raise RuntimeError("current source role binding differs: " + name)
        if build["modules"]["network_host"]["source_sha256"] != source_sha:
            raise RuntimeError(f"{profile} network-host source mismatch")
        report["native_build"] = {
            "schema": schema,
            "profile": profile,
            "module_count": len(modules),
            "compiler_generations_verified": ["B1", "B2", "B3"],
            "full29_manifest_verified": profile == "full-native29",
            "full30_manifest_verified": profile == "full-native30",
            "full31_manifest_verified": profile == "full-native31",
            "full32_manifest_verified": profile == "full-native32",
            "full33_manifest_verified": profile == "full-native33",
            "full34_manifest_verified": profile == "full-native34",
            "full35_manifest_verified": profile == "full-native35",
            "full36_manifest_verified": profile == "full-native36",
            "full37_manifest_verified": profile == "full-native37",
            "full38_manifest_verified": profile == "full-native38",
            "full39_manifest_verified": profile == "full-native39",
            "full40_manifest_verified": profile == "full-native40",
            "full41_manifest_verified": profile == "full-native41",
            "full42_manifest_verified": profile == "full-native42",
            "full43_manifest_verified": profile == "full-native43",
            "full44_manifest_verified": profile == "full-native44",
            "current_manifest_verified": profile == "current-locked",
            "scope": f"Existing native-selfhost report, all {len(modules)} module artifacts and three fixed-point image identities; no compilation performed by this raw gate.",
        }
    else:
        raise RuntimeError("unknown native build profile")
    report["compiler_sha256"] = compiler_sha
    report["compiler_bootstrap_executed_by_raw_gate"] = False


def recheck_inputs(report):
    try:
        return all(sha(path) == value for path, value in report["inputs"].items())
    except OSError as error:
        report["input_recheck_error"] = f"{type(error).__name__}: {error}"
        return False


class ProbeFailure(Exception):
    def __init__(self, record):
        self.record = record
        super().__init__(record["label"])


class Probe:
    def __init__(self, library):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.counts = Counter()
        self.lock = threading.Lock()
        self.largest = 0

    def call(self, raw, control, capacity, label):
        wanted_code, payload = expected(raw, control, capacity)
        source = bytearray(GUARD + raw + GUARD)
        workspace = bytearray(GUARD + control + GUARD)
        output = bytearray(GUARD + b"\xb7" * capacity + GUARD)
        source_before, workspace_before, output_before = (
            bytes(source),
            bytes(workspace),
            bytes(output),
        )
        buffers = [
            (ctypes.c_ubyte * len(value)).from_buffer(value)
            for value in (source, output, workspace)
        ]
        pointers = [
            ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p)
            for value in buffers
        ]
        result = self.function(
            pointers[0], len(raw), pointers[1], capacity, pointers[2], len(control)
        )
        wanted = bytearray(output_before)
        if wanted_code == 0:
            wanted[len(GUARD) : len(GUARD) + len(payload)] = payload
        with self.lock:
            self.counts["calls"] += 1
            self.counts["returned_success" if result == 0 else "returned_error"] += 1
            self.counts[label.split("/")[0]] += 1
            self.largest = max(self.largest, len(raw))
        if (
            result != wanted_code
            or source != source_before
            or workspace != workspace_before
            or output != wanted
        ):
            raise ProbeFailure(
                {
                    "label": label,
                    "raw_hex": raw.hex(),
                    "control_hex": control.hex(),
                    "capacity": capacity,
                    "expected_return": wanted_code,
                    "actual_return": result,
                    "expected_output_hex": bytes(wanted).hex(),
                    "actual_output_hex": bytes(output).hex(),
                    "source_unchanged": source == source_before,
                    "workspace_unchanged": workspace == workspace_before,
                }
            )

    def host(self, value, label):
        raw = value.encode("utf-8")
        self.call(raw, words(1, 0, 0, 0), 23, label + "/plan")
        tag, normalized = model(raw)
        if not tag:
            self.call(
                raw,
                words(1, 1, len(normalized), 0),
                len(normalized) + 9,
                label + "/run",
            )


def verify(args, report):
    library = args.library.resolve(strict=True)
    source = Path(__file__).resolve().parents[1] / "network_host.hepta"
    native_inputs(library, source, args.build_profile, report)
    probe = Probe(library)
    report["probe"] = probe
    literal = [
        ("", 1, ""),
        (" \t\n", 1, ""),
        ("EXAMPLE.COM.", 0, "example.com"),
        ("Api.Example.COM.:443", 0, "api.example.com"),
        ("[AbC. ]:80", 0, "abc."),
        ("[ .AbC ]", 0, ".abc"),
        ("[A..]:999999", 0, "a"),
        ("[]", 1, ""),
        ("[", 3, ""),
        ("[a]oops", 4, ""),
        (" [a]oops ", 4, ""),
        ("[a]:", 4, ""),
        ("[a]:１２", 4, ""),
        ("a:１２", 0, "a:１２"),
        ("a:abc", 0, "a:abc"),
        (":123", 0, ":123"),
        ("a:b:c", 0, "a:b:c"),
        ("[::1]:999999", 0, "::1"),
        ("ÄBC", 0, "Äbc"),
        ("a\0b", 0, "a\0b"),
        ("[a?]* ", 2, ""),
        ("[a* ", 3, ""),
        ("[a*]oops ", 4, ""),
        ("a* b", 5, ""),
        ("a b", 6, ""),
        ("\u0085A\u00a0", 0, "a"),
        ("\u001cA\u001f", 0, "\u001ca\u001f"),
        ("a. :80", 0, "a."),
        ("A..:80", 0, "a"),
        ("[. ]", 0, "."),
        ("[ .]", 1, ""),
    ]
    for index, (raw, tag, normalized) in enumerate(literal):
        if model(raw.encode()) != (tag, normalized.encode()):
            raise RuntimeError(f"literal fixture/model mismatch: {index}")
        probe.host(raw, f"literal/{index}")
    report["literal_fixtures"] = len(literal)
    for point in sorted(
        SPACE
        | {
            8,
            14,
            28,
            29,
            30,
            31,
            132,
            134,
            159,
            161,
            5761,
            6158,
            8203,
            8234,
            8288,
            65279,
        }
    ):
        char = chr(point)
        for shape in (
            char,
            char + "A" + char,
            "A" + char + "B",
            "[" + char + "A." + char + "]:80",
        ):
            probe.host(shape, f"unicode/{point}")
    alphabet = "a:. []/*0"
    enumerated = 0
    for count in range(5):
        for values in itertools.product(alphabet, repeat=count):
            probe.host("".join(values), f"enumerated/{enumerated}")
            enumerated += 1
    report["enumerated_hosts"] = enumerated
    rng = random.Random(0x17_0DE)
    choices = list("AaZz09:. []/?#*\x00\t\r\n") + [
        "Ä",
        "é",
        "中",
        "😀",
        "\u0085",
        "\u00a0",
        "\u2003",
        "\u200b",
        "\ufeff",
    ]
    for index in range(1024):
        value = "".join(rng.choice(choices) for _ in range(rng.randrange(81)))
        probe.host(value, f"random/{index}")
    for raw in (b"a", b"", b"[x]oops", b"a b", b"\xff", b"[\xc0\x80]"):
        base = words(1, 0, 0, 0)
        controls = [base[:length] for length in range(32)] + [
            base + b"\0",
            base + words(0),
        ]
        controls += [
            words(*values)
            for values in (
                (0, 0, 0, 0),
                (2, 0, 0, 0),
                (MAX, 0, 0, 0),
                (1, 2, 0, 0),
                (1, MAX, 0, 0),
                (1, 0, 1, 0),
                (1, 0, MAX, 0),
                (1, 0, 0, 1),
                (1, 0, 0, MAX),
                (1, 1, 0, 0),
                (1, 1, MAX, 0),
            )
        ]
        for control in controls:
            for capacity in (0, 15, 16, 17):
                probe.call(raw, control, capacity, "malformed-control")
    malformed = [bytes([value]) for value in range(128, 256)]
    malformed += [
        b"\xc0\x80",
        b"\xc1\xbf",
        b"\xe0\x80\x80",
        b"\xed\xa0\x80",
        b"\xed\xbf\xbf",
        b"\xf0\x80\x80\x80",
        b"\xf4\x90\x80\x80",
        b"\xf5\x80\x80\x80",
    ]
    for value in ["é".encode(), "中".encode(), "😀".encode()]:
        malformed.extend(value[:length] for length in range(1, len(value)))
    for index, raw in enumerate(malformed):
        for prefix in (b"", b"A" * 7, b"http://", b"*"):
            for capacity in (0, 16):
                probe.call(
                    prefix + raw, words(1, 0, 0, 0), capacity, f"malformed-utf8/{index}"
                )
    for raw in (b"", b"ABC", b"[ABC]:80", b"a b", "Ä中😀".encode(), b"[AbC. ]:80"):
        for capacity in (0, 1, 7, 8, 15, 16, 17, 32):
            probe.call(raw, words(1, 0, 0, 0), capacity, "output-boundary/plan")
        tag, normalized = model(raw)
        for count in {0, 1, len(normalized), len(normalized) + 1, MAX}:
            for capacity in {
                0,
                max(0, len(normalized) - 1),
                len(normalized),
                len(normalized) + 1,
            }:
                probe.call(raw, words(1, 1, count, 0), capacity, "output-boundary/run")
    for raw in (b"DEF", b"x y", b"[AB]:1", b"a", b"\xffxx"):
        probe.call(raw, words(1, 1, 3, 0), 12, "revalidated-run")
    large = [
        "A" * 2_097_153,
        "http://" + "A" * 2_097_153,
        "[" + "A" * 2_097_153,
        "A" * 2_097_153 + "*",
        "\u2003" * 65_537 + "AbC." + "\u2003" * 65_537,
    ]
    for index, value in enumerate(large):
        probe.host(value, f"large/{index}")
    concurrent = [
        "a",
        "ÄBC",
        "[AbC. ]:80",
        "a b",
        "[a]oops",
        "\0",
        "\u2003A\u2003",
        "[::1]:123",
    ]

    def work(index):
        probe.host(concurrent[index % len(concurrent)], f"concurrent/{index}")

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(work, range(256)))
    report["concurrent_hosts_included"] = 256
    report["counts"] = dict(probe.counts)
    report["maximum_source_bytes"] = probe.largest
    report["inputs_unchanged"] = recheck_inputs(report)
    if not report["inputs_unchanged"]:
        raise RuntimeError("source or native input changed during the raw ABI gate")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument(
        "--build-profile",
        choices=[
            "full-native29",
            "full-native30",
            "full-native31",
            "full-native32",
            "full-native33",
            "full-native34",
            "full-native35",
            "full-native36",
            "full-native37",
            "full-native38",
            "full-native39",
            "full-native40",
            "full-native41",
            "full-native42",
            "full-native43",
            "full-native44",
            "current-locked",
            "local-incremental",
        ],
        default="full-native29",
        help="Default requires all twenty-nine modules; local incremental evidence must be selected explicitly.",
    )
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists():
        raise SystemExit("report must be new; preserve prior results")
    report = {
        "schema": "codex.hia.network-host.raw-abi.v1",
        "passed": False,
        "requested_build_profile": args.build_profile,
        "semantic_reference": "Literal fixtures and independent Python contract/wire model",
        "original_rust_oracle_executed": False,
        "public_owner_qualified": False,
        "performance_qualified": False,
        "skipped": 0,
    }
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        if isinstance(error, ProbeFailure):
            failure = args.report.with_name(args.report.stem + "-failure.json")
            failure.write_text(json.dumps(error.record, indent=2) + "\n")
            report["failure_case"] = {"path": str(failure), "sha256": sha(failure)}
    finally:
        probe = report.pop("probe", None)
        if probe is not None:
            report["counts"] = dict(probe.counts)
            report["maximum_source_bytes"] = probe.largest
        if "inputs" in report:
            report["inputs_unchanged"] = recheck_inputs(report)
            report["passed"] &= report["inputs_unchanged"]
        args.report.write_text(json.dumps(report, indent=2) + "\n")
        print(
            json.dumps(
                {
                    "passed": report["passed"],
                    "report": str(args.report),
                    "sha256": sha(args.report),
                    "counts": report.get("counts"),
                    "error": report.get("error"),
                }
            )
        )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
