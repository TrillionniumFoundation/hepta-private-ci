"""Saved-byte custody for the declared B3/GNU build; no compiler is invoked.

native_source_preparation.capture belongs to the incompatible source-CLI route.
Original build/Cargo profile admission and real protocol tests remain required.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from qualification_custody import native_inventory, put

ROOT = Path(__file__).resolve().parent
MODULE = "gaussian_pairwise_frame"
OWNED_MODULES = (MODULE, "gaussian_pairwise_forecast")
PROFILE = "libc-calloc-free-v1"
MODES = {"build_mode": "native-selfhost", "archive_backend": "gnu-ar-crsD",
         "object_naming": "gnu-objcopy-f0", "shared_linking": "gnu-ld-shared"}
SOURCES = {"build_driver_sha256": "build.py", "cargo_helper_sha256": "cargo_build.rs",
           "owned_build_helper_sha256": "owned_allocator_backend.py",
           "owned_cargo_helper_sha256": "cargo_owned_build.rs",
           "owned_object_helper_sha256": "cargo_owned_object.rs"}
LINK_FIELDS = ("module", "target", "mode", "revision", "symbol", "object", "archive",
               "archive_member", "source_sha256", "toolchain_lock_sha256",
               "build_driver_sha256", "cargo_helper_sha256", "object_sha256",
               "text_sha256", "archive_sha256", "compiler_sha256", "build_report_sha256")
OWNED_FIELDS = ("allocator_profile", "owned_build_helper_sha256",
                "owned_cargo_helper_sha256", "owned_object_helper_sha256")
SELECTED_FIELDS = ("native_producer_receipt_sha256", "native_source_layout_receipt_sha256",
                   "native_source_layout_recipe_sha256", "source_package_framing",
                   "native_archive_receipt_sha256", "native_elf_naming_receipt_sha256",
                   "native_elf_shared_receipt_sha256", "link_receipt_backend",
                   "fd_link_receipt_backend")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    def reject(text):
        raise ValueError("nonfinite JSON constant: " + text)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject)


def validate(artifacts, source_root, before):
    """Bind saved route, sources, real compiler generations and linked bytes."""
    artifacts, source_root = Path(artifacts), Path(source_root)
    inventory = {Path(row["path"]).relative_to(artifacts).as_posix(): row for row in before}

    def raw(name):
        require(name in inventory, "missing native artifact: " + name)
        data = (artifacts / name).read_bytes()
        row = inventory[name]
        require(len(data) == row["bytes"] and digest(data) == row["sha256"],
                "changed native artifact: " + name)
        return data

    build_raw, lock_raw = raw("build.json"), (source_root / "toolchain.json").read_bytes()
    build, lock = decode(build_raw), decode(lock_raw)
    require(build.get("schema") == "codex.hia.native-build.v1" and
            build.get("status") == "built" and build.get("compiler_fixed_point") is True,
            "incomplete default native build")
    require(all(build.get(key) == value for key, value in MODES.items()) and
            not any(key in build for key in SELECTED_FIELDS),
            "custody requires exactly the declared native-selfhost/GNU route")
    require(build["toolchain"] == lock and build["toolchain_lock_sha256"] == digest(lock_raw),
            "current toolchain bytes differ")
    require(lock.get("gaussian_pairwise_allocator_profile") == PROFILE and
            build.get("gaussian_pairwise_allocator_profile") == PROFILE and
            MODULE in lock["modules"] and
            all(lock.get("entry_profiles", {}).get(name) == "borrowed-buffers-u32-v1"
                for name in OWNED_MODULES if name in lock["modules"]),
            "allocator profile is not explicitly admitted")
    sources = {"toolchain.json": digest(lock_raw)}
    for field, name in SOURCES.items():
        sources[name] = digest((source_root / name).read_bytes())
        require(build.get(field) == sources[name], "build helper source changed: " + name)
    for name in ("ndu_bridge_selfhost_custody.py", "qualification_custody.py"):
        sources[name] = digest((source_root / name).read_bytes())
    compiler_hash = lock["bootstrap_sha256"]
    require(build.get("compiler_sha256") == compiler_hash, "compiler differs from locked B3")
    generations = build["bootstrap_generations"]
    require(type(generations) is list and len(generations) == 3, "three real generations required")
    previous = digest(raw("bootstrap/B0.so"))
    for ordinal, row in enumerate(generations, 1):
        name = "B" + str(ordinal)
        image = raw("bootstrap/" + name + ".image.bin")
        receipt = decode(raw("bootstrap/" + name + ".receipt.json"))
        require(row == receipt and row.get("case") == name and row.get("status") == "returned" and
                type(row.get("abi_status")) is int and row["abi_status"] == 0 and
                row.get("source_unchanged") is True and row.get("forbidden_compiler_modules_loaded") == [] and
                row.get("format") == ("seed-shared" if ordinal == 1 else "flat-x86-64") and
                row.get("artifact_sha256") == previous and
                type(row.get("core_u32")) is int and row["core_u32"] == len(image) and
                row.get("produced_bytes") == len(image) and
                row.get("produced_sha256") == digest(image) == compiler_hash,
                "generation receipt or real compiler image differs: " + name)
        previous = compiler_hash
    require(set(build["modules"]) == set(lock["modules"]) and
            len(lock["modules"]) == len(set(lock["modules"])) and
            set(build["platform_components"]) == set(lock.get("platform_components", [])),
            "incomplete locked native component inventory")
    build_hash = digest(build_raw)
    for name, row in build["modules"].items():
        source_name = name + ".hepta"
        source = (source_root / source_name).read_bytes()
        sources[source_name] = digest(source)
        require(row.get("source_sha256") == sources[source_name] and
                row.get("build_status") == "built_not_yet_behaviorally_verified",
                "component source/status differs: " + name)
        compilation, obj = row["compilation"], raw(name + ".o")
        compiler_input = raw(name + ".input.bin")
        header, tail = source.split(b"\n", 1)
        words = header.split(b" ")
        require(len(words) == 3 and words[0] == b"hia-asm.v1" and
                words[1] in (b"hepta.hia.program.v8", b"hepta.hia.program.v9") and
                compiler_input == b" ".join([words[0], words[1], b"selfhost_elf"]) + b"\n" + tail,
                "actual compiler input is not the unchanged source with the official header")
        require(compilation == decode(raw(name + ".receipt.json")) and
                compilation.get("status") == "returned" and
                type(compilation.get("abi_status")) is int and compilation["abi_status"] == 0 and
                compilation.get("source_unchanged") is True and
                compilation.get("artifact_sha256") == compiler_hash and
                compilation.get("forbidden_compiler_modules_loaded") == [] and
                compilation.get("format") == "flat-x86-64" and
                type(compilation.get("core_u32")) is int and compilation["core_u32"] == len(obj) and
                compilation.get("produced_bytes") == len(obj) and
                compilation.get("produced_sha256") == digest(obj) and
                compilation.get("input_bytes") == len(compiler_input) and
                compilation.get("input_sha256") == digest(compiler_input),
                "component compilation receipt differs: " + name)
        abi = row["codex_link_abi"]
        expected_names = {"symbol": "codex_hia_" + name, "object": name + ".namespaced.o",
                          "archive": "libcodex_hia_" + name + ".a",
                          "library": "libcodex_hia_" + name + ".so", "archive_member": "hia.o"}
        require(all(abi.get(key) == value for key, value in expected_names.items()),
                "unexpected component artifact names: " + name)
        for field in ("object", "archive", "library"):
            require(abi[field + "_sha256"] == digest(raw(abi[field])),
                    "linked component bytes changed: " + name)
        library = raw(name + ".so")
        require(row["library_sha256"] == digest(library) and row["library_bytes"] == len(library),
                "raw shared object changed: " + name)
        owned = name in OWNED_MODULES
        require((row.get("allocator_profile") == PROFILE and
                 row.get("entry_profile") == "borrowed-buffers-u32-v1") if owned else
                ("allocator_profile" not in row), "allocator module scope changed")
        values = {"module": name, "target": lock["target"], "mode": build["build_mode"],
                  "revision": lock["revision"], "archive_member": "hia.o",
                  "source_sha256": row["source_sha256"], "build_report_sha256": build_hash}
        values.update({key: abi[key] for key in
                       ("symbol", "object", "archive", "object_sha256", "text_sha256", "archive_sha256")})
        values.update({key: build[key] for key in
                       ("toolchain_lock_sha256", "build_driver_sha256", "cargo_helper_sha256", "compiler_sha256")})
        fields, version, suffix = LINK_FIELDS, "codex.hia.static-link.v1", ".link"
        if owned:
            fields += OWNED_FIELDS
            values.update({key: PROFILE if key == "allocator_profile" else build[key]
                           for key in OWNED_FIELDS})
            version, suffix = "codex.hia.owned-static-link.v1", ".owned.link"
        expected = (version + "\n" + "".join(key + "=" + str(values[key]) + "\n" for key in fields)).encode("ascii")
        require(raw(name + suffix) == expected, "canonical static receipt changed: " + name)
    for name, row in build["platform_components"].items():
        source_name = name + ".hepta"
        sources[source_name] = digest((source_root / source_name).read_bytes())
        require(row["source_sha256"] == sources[source_name], "platform source changed: " + name)
    return build_raw, lock_raw, sources, {
        "schema": "codex.hia.ndu-default-selfhost-custody.v1",
        "status": "captured", "declared_route": MODES,
        "toolchain_revision": lock["revision"], "compiler_sha256": compiler_hash,
        "gaussian_pairwise_allocator_profile": PROFILE, "build_report_sha256": build_hash,
        "source_identities": sources, "native_artifacts": before,
        "native_artifact_count": len(before),
        "compiler_generations": ["B1", "B2", "B3"],
        "module_count": len(build["modules"]),
        "platform_component_count": len(build["platform_components"]),
        "selected_source_cli_used": False, "native_source_preparation_qualified": False,
        "native_algorithms_executed_by_custody": 0,
        "behavioral_qualification_transferred": False, "whole_native_delivery_qualified": False,
        "scope": "Saved-byte/route custody only; original build/Cargo admission and real Rust protocol tests remain required.",
    }


def capture(artifacts, hepta, output):
    artifacts, hepta = Path(artifacts).resolve(strict=True), Path(hepta).resolve(strict=True)
    output = Path(output).absolute()
    require(output == output.resolve() and not output.exists() and
            not output.is_relative_to(artifacts) and not output.is_relative_to(ROOT.parent) and
            not output.is_relative_to(hepta) and
            not any(path.is_symlink() for path in (output, *output.parents)),
            "custody output must be new, independent and nonsymlink")
    before = native_inventory(artifacts)
    build_raw, lock_raw, sources, report = validate(artifacts, ROOT, before)
    # Read-only Git metadata; no compiler, tests, repair or alternative build route.
    require(subprocess.check_output(["git", "-C", str(hepta), "rev-parse", "HEAD"],
                                    text=True).strip() == report["toolchain_revision"] and
            not subprocess.check_output(["git", "-C", str(hepta), "status", "--porcelain",
                                         "--untracked-files=normal"]).strip(),
            "compiler checkout identity or cleanliness changed")
    output.mkdir(mode=0o700)
    put(output / "build.original.json", build_raw)
    put(output / "toolchain.original.json", lock_raw)
    require(native_inventory(artifacts) == before and
            all(digest((ROOT / name).read_bytes()) == expected for name, expected in sources.items()),
            "original native/source bytes changed during custody")
    report["originals_postchecked"] = True
    report["retention"] = "Upload entire original hia-ndu-native/** plus this custody directory; hashes alone are not copied binaries."
    put(output / "custody.json", (json.dumps(report, indent=2) + "\n").encode())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = capture(args.artifacts, args.hepta_root, args.output)
    print(json.dumps({"status": report["status"], "report": str(args.output / "custody.json"),
                      "whole_native_delivery_qualified": False}))


if __name__ == "__main__":
    main()
