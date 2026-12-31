"""Admit both actual FD objects, their exact packet and the unchanged stream custody."""
import struct

from fd_archive import PROFILES, adapter_text, members
from native_elf_shared_backend import CAPACITY, MODE
from native_elf_shared_fd import SCHEMA
from native_elf_shared_admission import admit_stream, decode, fixed, require, sha


def admit_fd(directory, parent, source_root, build, backend, selection, image, name, bind):
    require(name in PROFILES, "unknown shared FD profile")
    profile, entry_symbol, policy_symbol, _, _ = PROFILES[name]
    row = build["platform_components"][name]
    abi = row["fd_link_abi"]
    fixed(abi, {"symbol": entry_symbol, "policy_symbol": policy_symbol,
                "adapter_object": name + ".adapter.o", "policy_object": name + ".namespaced.o",
                "archive": "lib" + entry_symbol + ".a", "library": "lib" + entry_symbol + ".so",
                "adapter_member": "adapter.o", "policy_member": "policy.o"}, "FD shared ABI inventory differs")
    require(type(abi["platform_commands"]) is list and
            all(type(command) is list and command and command[0] in ("as", "objcopy")
                for command in abi["platform_commands"]), "selected FD shared route claims a legacy linker")
    require(abi["shared_recipe_sha256"] == row["shared_named_recipe_sha256"],
            "FD shared build recipe differs")
    from build import text_section
    named = bind(directory / abi["policy_object"], abi["policy_object_sha256"])
    adapter = bind(directory / abi["adapter_object"], abi["adapter_object_sha256"])
    archive = bind(directory / abi["archive"], abi["archive_sha256"])
    require(members(archive) == {"adapter.o/": adapter, "policy.o/": named},
            "FD shared archive members differ")
    require(sha(adapter_text(adapter, name)) == abi["adapter_text_sha256"] and
            sha(text_section(named)) == abi["policy_text_sha256"], "FD shared actual instruction identity differs")
    packet_profile = 1 if name == "fd_transfer" else 2
    for kind, key in (("raw", "shared_raw_recipe_sha256"), ("namespaced", "shared_named_recipe_sha256")):
        recipe_hash = backend["recipe_" + name + "_" + kind + "_sha256"]
        require(row[key] == recipe_hash, "FD shared recipe/build disagreement")
        call_name = name + "-" + kind
        recipe = decode(bind(parent / (call_name + ".json"), recipe_hash))
        policy_name = name + (".o" if kind == "raw" else ".namespaced.o")
        policy = bind(directory / policy_name, recipe["policy_object_sha256"])
        require(64 <= len(policy) <= (CAPACITY if kind == "raw" else CAPACITY + 1024),
                "FD shared policy extent differs")
        require(text_section(policy) == text_section(named), "FD shared raw/named policy text differs")
        component = b"" if kind == "raw" else adapter
        packet = struct.pack("<8sQQQ", b"HIAFDL01", packet_profile, len(component), len(policy)) + component + policy
        require(len(packet) <= CAPACITY + 1024, "FD shared packet exceeds original bound")
        library_name = name + ".so" if kind == "raw" else abi["library"]
        library = bind(directory / library_name, row["library_sha256"] if kind == "raw" else abi["library_sha256"])
        require(0 < len(library) <= 2 * CAPACITY, "FD shared output extent differs")
        fixed(recipe, {
            "schema": SCHEMA, "status": "built", "backend": MODE, "module": name, "kind": kind,
            "profile": profile, "packet_profile": packet_profile,
            "symbol": "f0" if kind == "raw" else entry_symbol,
            "policy_symbol": "f0" if kind == "raw" else policy_symbol,
            "input_kind": "fd-policy-packet" if kind == "raw" else "fd-archive-members-packet",
            "policy_object": policy_name, "policy_object_sha256": sha(policy), "policy_object_bytes": len(policy),
            "kernel_receipt_sha256": backend["kernel_receipt_sha256"], "image_sha256": sha(image),
            "source_packet_sha256": sha(packet), "source_packet_bytes": len(packet),
            "source_prefix_bytes": min(CAPACITY, len(packet)), "source_tail_bytes": max(0, len(packet) - CAPACITY),
            "library": library_name, "library_sha256": sha(library), "library_bytes": len(library),
            "source_unchanged": True, "complete_output_only": True, "ld_invoked": False,
            "per_segment_limit_reset": False,
        }, "FD shared packet, output or source identity differs")
        if kind == "raw":
            require(not any(k.startswith(("archive", "adapter")) for k in recipe) and
                    "policy_member" not in recipe, "raw FD policy claims adapter/archive")
        else:
            require(policy == named, "FD shared policy differs from the actual archive member")
            fixed(recipe, {"adapter_object": abi["adapter_object"], "adapter_object_sha256": sha(adapter),
                           "adapter_object_bytes": len(adapter), "archive_backend": build["archive_backend"],
                           "archive": abi["archive"], "archive_sha256": sha(archive), "archive_bytes": len(archive),
                           "adapter_member": "adapter.o", "policy_member": "policy.o"},
                  "FD shared two-member archive identity differs")
            if build["archive_backend"] == "native-hia-ar-v1":
                require(recipe["archive_recipe_sha256"] == row["archive_recipe_sha256"],
                        "FD shared selected archive recipe differs")
                archive_recipe = decode(bind(directory / "native-archive" / (name + ".json"), recipe["archive_recipe_sha256"]))
                fixed(archive_recipe, {"status": "built", "module": name, "profile": "fd", "member0_sha256": sha(adapter),
                                       "member1_sha256": sha(named), "archive_sha256": sha(archive)},
                      "FD shared native archive recipe/input disagreement")
            else:
                require(build["archive_backend"] == "gnu-ar-crsD" and "archive_recipe_sha256" not in recipe,
                        "legacy FD shared archive claims native receipt")
        admit_stream(directory, parent, source_root, selection, image, call_name, recipe, packet, library, bind)
