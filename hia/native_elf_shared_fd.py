"""Transport actual FD objects to HIA; no ELF layout or relocation is implemented here."""
from pathlib import Path
import json
import struct

from fd_archive import PROFILES, adapter_text, members
from native_elf_shared_backend import CAPACITY, MODE, rendered, sha, unique

SCHEMA = "codex.hia.native-elf-shared-fd-emission.v1"


def emit(engine, name, kind, path, policy, *, adapter=None, archive=None,
         archive_backend=None, archive_recipe=None):
    if (engine.directory is None or name not in engine.lock.get("platform_components", [])
            or name not in PROFILES or kind not in ("raw", "namespaced")
            or kind in engine.rows.get(name, {})):
        raise ValueError("native shared FD module/kind inventory differs")
    profile, entry_symbol, policy_symbol, _, _ = PROFILES[name]
    packet_profile = 1 if name == "fd_transfer" else 2
    policy, path = Path(policy), Path(path)
    policy_raw = engine.observer_driver.bounded(policy, CAPACITY + 1024)
    if not 64 <= len(policy_raw) <= (CAPACITY if kind == "raw" else CAPACITY + 1024):
        raise ValueError("FD policy object extent differs")
    captured = {policy: policy_raw}
    adapter_raw = b""
    recipe = {
        "schema": SCHEMA, "status": "built", "backend": MODE, "module": name,
        "kind": kind, "profile": profile, "packet_profile": packet_profile,
        "symbol": "f0" if kind == "raw" else entry_symbol,
        "policy_symbol": "f0" if kind == "raw" else policy_symbol,
        "policy_object": policy.name, "policy_object_sha256": sha(policy_raw),
        "policy_object_bytes": len(policy_raw),
        "input_kind": "fd-policy-packet" if kind == "raw" else "fd-archive-members-packet",
    }
    if kind == "raw":
        if any(value is not None for value in (adapter, archive, archive_backend, archive_recipe)):
            raise ValueError("raw FD policy cannot claim adapter/archive inputs")
    else:
        if adapter is None or archive is None or archive_backend not in ("gnu-ar-crsD", "native-hia-ar-v1"):
            raise ValueError("FD shared link requires its actual ordered archive members")
        adapter, archive = Path(adapter), Path(archive)
        adapter_raw = engine.observer_driver.bounded(adapter, 1176)
        archive_raw = engine.observer_driver.bounded(archive, 2 * CAPACITY)
        adapter_text(adapter_raw, name)
        if members(archive_raw) != {"adapter.o/": adapter_raw, "policy.o/": policy_raw}:
            raise ValueError("FD shared archive differs from actual two objects")
        captured.update({adapter: adapter_raw, archive: archive_raw})
        recipe.update(adapter_object=adapter.name, adapter_object_sha256=sha(adapter_raw),
                      adapter_object_bytes=len(adapter_raw), archive_backend=archive_backend,
                      archive=archive.name, archive_sha256=sha(archive_raw), archive_bytes=len(archive_raw),
                      adapter_member="adapter.o", policy_member="policy.o")
        if archive_backend == "native-hia-ar-v1":
            archive_receipt = engine.output / "native-archive" / (name + ".json")
            encoded = archive_receipt.read_bytes()
            value = json.loads(encoded, object_pairs_hook=unique)
            if (not archive_recipe or sha(encoded) != archive_recipe or value.get("status") != "built"
                    or value.get("module") != name or value.get("profile") != "fd"
                    or value.get("member0_sha256") != sha(adapter_raw)
                    or value.get("member1_sha256") != sha(policy_raw)
                    or value.get("archive_sha256") != sha(archive_raw)):
                raise ValueError("FD native archive recipe/input disagreement")
            captured[archive_receipt] = encoded
            recipe["archive_recipe_sha256"] = archive_recipe
        elif archive_recipe is not None:
            raise ValueError("legacy FD archive cannot claim native recipe")
    packet = struct.pack("<8sQQQ", b"HIAFDL01", packet_profile,
                         len(adapter_raw), len(policy_raw)) + adapter_raw + policy_raw
    if len(packet) > CAPACITY + 1024:
        raise ValueError("FD input packet exceeds original stream extent")
    engine.inputs.update(captured)
    call_name = name + "-" + kind
    directory = engine.directory / "calls" / call_name
    engine.unchanged()
    driver, data = engine.observer_driver.invoke(
        engine.image, engine.config["kernel_image_sha256"], policy, directory,
        fd_profile=packet_profile, fd_adapter=adapter)
    engine.unchanged()
    invocation_raw = (directory / "invocation.json").read_bytes()
    invocation = json.loads(invocation_raw, object_pairs_hook=unique)
    if (engine.observer_driver.bounded(directory / "input.o", CAPACITY + 1024) != packet
            or invocation["source_sha256"] != sha(packet)
            or sha(data) != invocation["output_sha256"]):
        raise ValueError("FD shared captured packet or complete output differs")
    recipe.update(
        kernel_receipt_sha256=engine.kernel_sha256, image_sha256=engine.config["kernel_image_sha256"],
        source_packet_sha256=sha(packet), source_packet_bytes=len(packet),
        source_prefix_bytes=min(CAPACITY, len(packet)), source_tail_bytes=max(0, len(packet) - CAPACITY),
        library=path.name, library_sha256=sha(data), library_bytes=len(data),
        invocation_sha256=sha(invocation_raw), driver_receipt_sha256=sha((directory / "driver.json").read_bytes()),
        request_sha256=sha((directory / "request.json").read_bytes()), chunk_count=len(invocation["chunks"]),
        pid=invocation["pid"], process_start_ticks=invocation["process_start_ticks"], source_unchanged=True,
        complete_output_only=True, ld_invoked=False, per_segment_limit_reset=False)
    for index, chunk in enumerate(invocation["chunks"]):
        encoded = rendered(chunk)
        (directory / ("chunk" + str(index) + ".json")).write_bytes(encoded)
        recipe["chunk" + str(index) + "_sha256"] = sha(encoded)
    engine.unchanged()
    with path.open("xb") as stream:
        stream.write(data)
    raw = rendered(recipe)
    (engine.directory / (call_name + ".json")).write_bytes(raw)
    engine.rows.setdefault(name, {})[kind] = sha(raw)
    return sha(raw)
