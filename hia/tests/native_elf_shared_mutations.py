"""Rehash real selected shared-link evidence to test semantic rejection.

These mutations are test-only. Each callback sees a consistently rebound
recipe/backend/build/static-link chain, then the original bytes are restored.
No production receipt is synthesized and no positive result is fabricated.
"""
import copy
import hashlib
import json
from pathlib import Path
import struct

from native_elf_shared_admission import decode, require, selected


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rejected_cases(directory, module, check):
    directory = Path(directory)
    build_path = directory / "build.json"
    original_build = decode(build_path.read_bytes())
    require(selected(original_build), "shared semantic controls require the selected real build")
    platforms = original_build["toolchain"].get("platform_components", [])
    platform = module in platforms
    require((platform and module in ("fd_transfer", "fd_sync")) or
            (not platform and module in original_build["toolchain"]["modules"]),
            "shared mutation module is not in the selected pure/FD inventory")
    group = "platform_components" if platform else "modules"
    abi = "fd_link_abi" if platform else "codex_link_abi"
    parent = directory / "native-elf-shared"

    def mutation(label, layer, change, kind="namespaced"):
        originals = {}
        def write(path, raw):
            if path not in originals:
                originals[path] = path.read_bytes() if path.exists() else None
            path.write_bytes(raw)
        def record(path, value):
            raw = encoded(value)
            write(path, raw)
            return sha(raw)
        try:
            build = copy.deepcopy(original_build)
            backend_path = parent / "backend.json"
            backend = decode(backend_path.read_bytes())
            call_name = module + "-" + kind
            recipe_path = parent / (call_name + ".json")
            recipe = decode(recipe_path.read_bytes())
            calls = parent / "calls" / call_name
            if layer == "backend":
                change(backend)
            else:
                if layer == "recipe":
                    change(recipe)
                else:
                    request_path, invocation_path, driver_path = (
                        calls / "request.json", calls / "invocation.json", calls / "driver.json")
                    request = decode(request_path.read_bytes())
                    invocation = decode(invocation_path.read_bytes())
                    driver = decode(driver_path.read_bytes())
                    if layer == "packet":
                        require(platform, "packet controls require an actual FD emission")
                        packet_path = calls / "input.o"
                        packet = change(packet_path.read_bytes())
                        write(packet_path, packet)
                        recipe.update(source_packet_sha256=sha(packet), source_packet_bytes=len(packet),
                                      source_prefix_bytes=min(1 << 20, len(packet)),
                                      source_tail_bytes=max(0, len(packet) - (1 << 20)))
                        request["source_sha256"] = sha(packet)
                        invocation.update(source_sha256=sha(packet), source_bytes=len(packet))
                        driver["source_sha256"] = sha(packet)
                    if layer in ("request", "packet"):
                        if layer == "request":
                            change(request)
                        recipe["request_sha256"] = record(request_path, request)
                        invocation["request_sha256"] = recipe["request_sha256"]
                        driver["request_sha256"] = recipe["request_sha256"]
                    elif layer == "invocation":
                        change(invocation)
                    elif layer == "chunk":
                        change(invocation["chunks"][0])
                    elif layer == "chunk-list":
                        change(invocation["chunks"])
                    elif layer != "driver":
                        raise AssertionError("unknown shared mutation layer")
                    if layer != "driver":
                        for key in list(recipe):
                            if key.startswith("chunk") and key.endswith("_sha256"):
                                del recipe[key]
                        for index, chunk in enumerate(invocation["chunks"]):
                            recipe["chunk" + str(index) + "_sha256"] = record(
                                calls / ("chunk" + str(index) + ".json"), chunk)
                        recipe["chunk_count"] = len(invocation["chunks"])
                        recipe["pid"] = invocation["pid"]
                        recipe["process_start_ticks"] = invocation["process_start_ticks"]
                        recipe["invocation_sha256"] = record(invocation_path, invocation)
                        driver["invocation_sha256"] = recipe["invocation_sha256"]
                        driver["chunks"] = len(invocation["chunks"])
                        stdout = encoded(invocation)
                        write(calls / "stdout", stdout)
                        driver["stdout_sha256"] = sha(stdout)
                    if layer == "driver":
                        change(driver)
                    recipe["driver_receipt_sha256"] = record(driver_path, driver)
                recipe_hash = record(recipe_path, recipe)
                backend["recipe_" + module + "_" + kind + "_sha256"] = recipe_hash
                key = "shared_raw_recipe_sha256" if kind == "raw" else "shared_named_recipe_sha256"
                build[group][module][key] = recipe_hash
                if kind == "namespaced":
                    build[group][module][abi]["shared_recipe_sha256"] = recipe_hash
            backend_hash = record(backend_path, backend)
            build["native_elf_shared_receipt_sha256"] = backend_hash
            build_hash = record(build_path, build)
            for name in [*build["toolchain"]["modules"], *build["toolchain"].get("platform_components", [])]:
                link_path = directory / (name + ".link")
                lines = link_path.read_text().splitlines()
                replacements = {"build_report_sha256": build_hash, "shared_backend_receipt_sha256": backend_hash}
                row = build["platform_components" if name in platforms else "modules"][name]
                replacements.update({key: row[key] for key in
                                     ("shared_raw_recipe_sha256", "shared_named_recipe_sha256")})
                for key, value in replacements.items():
                    found = [index for index, line in enumerate(lines) if line.startswith(key + "=")]
                    require(len(found) == 1, "shared static mutation field inventory")
                    lines[found[0]] = key + "=" + value
                write(link_path, ("\n".join(lines) + "\n").encode())
            check("rehashed-shared-" + label)
        finally:
            for path, original in reversed(list(originals.items())):
                if original is None:
                    path.unlink()
                else:
                    path.write_bytes(original)

    def field(key, value):
        return lambda row: row.__setitem__(key, value)

    for key, value in (
        ("budget_cpu_seconds", 11), ("budget_wall_seconds", 21),
        ("budget_input_buffer_bytes", 2 << 20), ("budget_output_buffer_bytes", 2 << 20),
        ("budget_workspace_buffer_bytes", 2 << 20), ("budget_per_segment_reset", True),
        ("source_repository", "Hepta"), ("source_origin_commit", "0" * 40),
        ("runtime_ld", True), ("runtime_python", False),
        ("whole_native_delivery_qualified", True), ("module_count", 0),
    ):
        mutation("backend-" + key, "backend", field(key, value))
    for key, value in (
        ("ld_invoked", True), ("complete_output_only", False),
        ("per_segment_limit_reset", True), ("source_tail_bytes", 1025),
    ):
        mutation("recipe-" + key, "recipe", field(key, value))
    if platform:
        for key, value in (
            ("schema", "codex.hia.native-elf-shared-emission.v1"),
            ("profile", "borrowed-buffers-u32-v1"),
            ("packet_profile", 2 if module == "fd_transfer" else 1),
            ("symbol", "unrelated_export"), ("policy_symbol", "unrelated_policy"),
            ("policy_object", "../policy.o"), ("adapter_object", "../adapter.o"),
            ("policy_member", "adapter.o"), ("adapter_member", "policy.o"),
            ("policy_object_sha256", "0" * 64), ("adapter_object_sha256", "0" * 64),
            ("archive_sha256", "0" * 64), ("source_packet_sha256", "0" * 64),
            ("source_packet_bytes", 0), ("policy_object_bytes", 0),
            ("adapter_object_bytes", 0), ("input_kind", "object"),
        ):
            mutation("fd-recipe-" + key, "recipe", field(key, value))

        def changed_packet_word(offset, value):
            def change(packet):
                altered = bytearray(packet)
                struct.pack_into("<Q", altered, offset, value)
                return bytes(altered)
            return change

        mutation("fd-packet-magic", "packet", lambda packet: b"X" + packet[1:])
        mutation("fd-packet-profile", "packet",
                 changed_packet_word(8, 2 if module == "fd_transfer" else 1))
        mutation("fd-packet-adapter-extent", "packet", changed_packet_word(16, 0))
        mutation("fd-packet-policy-extent", "packet", changed_packet_word(24, 0))
        mutation("fd-packet-adapter-bytes", "packet",
                 lambda packet: packet[:32] + bytes([packet[32] ^ 1]) + packet[33:])
        mutation("fd-packet-policy-bytes", "packet",
                 lambda packet: packet[:-1] + bytes([packet[-1] ^ 1]))

        def swapped_packet_members(packet):
            adapter_bytes = struct.unpack_from("<Q", packet, 16)[0]
            require(adapter_bytes > 0, "named FD mutation needs both actual members")
            return packet[:32] + packet[32 + adapter_bytes:] + packet[32:32 + adapter_bytes]

        mutation("fd-packet-member-order", "packet", swapped_packet_members)
        mutation("fd-raw-packet-profile", "packet", changed_packet_word(8, 0), kind="raw")
        mutation("fd-raw-claims-adapter", "recipe", field("adapter_object", "unexecuted.o"), kind="raw")
        mutation("fd-raw-claims-policy-member", "recipe", field("policy_member", "policy.o"), kind="raw")
    else:
        mutation("recipe-archive_member_sha256", "recipe", field("archive_member_sha256", "0" * 64))
    mutation("raw-claims-archive", "recipe", field("archive", "unexecuted.a"), kind="raw")
    if original_build["archive_backend"] == "native-hia-ar-v1":
        mutation("native-archive-causality", "recipe", field("input_kind", "object"))
        mutation("native-archive-recipe", "recipe", field("archive_recipe_sha256", "0" * 64))
    else:
        mutation("legacy-archive-claims-native", "recipe", field("archive_recipe_sha256", "0" * 64))
    mutation("request-extra-capacity", "request", field("capacity", 2 << 20))
    mutation("request-wrong-output", "request", field("output", "/unrelated/output.partial.bin"))
    for key, value in (
        ("input_unchanged", False), ("per_segment_limit_reset", True),
        ("per_buffer_capacity", 2 << 20), ("maximum_workspace_bytes", 1 << 20),
        ("one_process_for_complete_operation", False), ("runtime_linker", True),
        ("dumpable", 1), ("pid", 0), ("process_start_ticks", 0),
        ("elapsed_ns", 20_000_000_001), ("cpu_user_seconds", 10.1),
    ):
        mutation("invocation-" + key, "invocation", field(key, value))
    mutation("actual-soft-limit", "invocation",
             lambda row: row["limits"]["0"].__setitem__(0, 11))
    mutation("combined-cpu-budget", "invocation",
             lambda row: row.update(cpu_user_seconds=6.0, cpu_system_seconds=6.0))
    for key, value in (
        ("offset", 1), ("written", 0), ("total", 0), ("pid", 0),
        ("process_start_ticks", 0), ("input_unchanged", False),
        ("request_tail_guards_unchanged", False), ("native_elapsed_ns", 20_000_000_001),
        ("extra_field", True),
    ):
        mutation("window-" + key, "chunk", field(key, value))
    mutation("missing-windows", "chunk-list", lambda rows: rows.clear())
    mutation("duplicated-window", "chunk-list", lambda rows: rows.append(copy.deepcopy(rows[0])))
    mutation("extra-window-receipt", "recipe", field("chunk99_sha256", "0" * 64))
    for key, value in (
        ("budget_wall_seconds", 21), ("budget_cpu_seconds", 11),
        ("elapsed_seconds", 20.1), ("segments_share_one_process", False),
        ("runtime_linker", True), ("runtime_python", False), ("bounded_host_reads", False),
    ):
        mutation("driver-" + key, "driver", field(key, value))
    mutation("driver-interpreter", "driver",
             lambda row: row["command"].__setitem__(0, "/usr/bin/ld"))
    mutation("driver-observer", "driver",
             lambda row: row["command"].__setitem__(2, "/unrelated/observer.py"))
