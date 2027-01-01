"""Build the checked HIA components with a pinned compiler checkout.

The default builds a Python-created B0 seed, then three native HIA compiler
generations. B3 compiles each component to ELF. The explicit shared-link option
selects the repository HIA linker for pure products and both closed FD profiles;
legacy unselected linking and the compiler B0 GNU ld boundary remain separate.
--seed-only is an explicitly labelled development path, never a selfhost claim.
Build outputs belong outside the source tree and are not committed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import struct
import subprocess
import sys
import tempfile

import native_archive_backend as archive_backend
import native_elf_naming_backend as naming_backend
import native_elf_shared_backend as shared_backend
import native_source_layout_backend as layout_backend
import native_link_receipt_backend as receipt_backend
import native_fd_link_receipt_backend as fd_receipt_backend
import owned_allocator_backend as owned_backend


ROOT = Path(__file__).resolve().parent
LINK_FIELDS = (
    "module", "target", "mode", "revision", "symbol", "object", "archive",
    "archive_member", "source_sha256", "toolchain_lock_sha256",
    "build_driver_sha256", "cargo_helper_sha256", "object_sha256",
    "text_sha256", "archive_sha256", "compiler_sha256", "build_report_sha256",
)


def module_toolchains(root):
    """Read the main lock and each registered local lock without selecting code."""
    root = Path(root)
    main_path = root / "toolchain.json"
    if main_path.is_symlink() or not main_path.is_file():
        raise ValueError("main toolchain must be a regular source file")
    main_raw = main_path.read_bytes()
    main = json.loads(main_raw)
    if not isinstance(main, dict):
        raise ValueError("main toolchain must be an object")
    modules = main.get("modules")
    if (not isinstance(modules, list) or not modules or
            any(not isinstance(name, str) or not name or
                any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_" for c in name)
                for name in modules) or len(modules) != len(set(modules))):
        raise ValueError("main toolchain requires unique named modules")
    if (owned_backend.MODULE in modules or owned_backend.LOCK_FIELD in main or
            owned_backend.MODULE in main.get("entry_profiles", {})):
        raise ValueError("Gaussian numeric module requires its independent local toolchain")
    declarations = main.get("local_numeric_toolchains", {})
    allowed = {owned_backend.MODULE: "gaussian_pairwise_toolchain.json"}
    if not isinstance(declarations, dict) or declarations not in ({}, allowed):
        raise ValueError("unregistered local numeric toolchain")
    inputs = {main_path: main_raw}
    local = {}
    common = ("schema", "repository", "revision", "codex_baseline", "target",
              "borrowed_buffer_capacity", "bootstrap_sha256")
    for name, filename in declarations.items():
        path = root / filename
        if path.is_symlink() or not path.is_file():
            raise ValueError("local numeric toolchain must be a regular source file")
        raw = path.read_bytes()
        lock = json.loads(raw)
        fields = set(common) | {"modules", "entry_profiles", "platform_components",
                                "memory_profiles", owned_backend.LOCK_FIELD}
        if not isinstance(lock, dict) or set(lock) != fields:
            raise ValueError("local numeric toolchain fields differ")
        if any(key not in main or lock[key] != main[key] for key in common):
            raise ValueError("local numeric compiler or target binding differs")
        if (lock["modules"] != [name] or
                lock["entry_profiles"] != {name: "borrowed-buffers-u32-v1"} or
                lock["platform_components"] != [] or lock["memory_profiles"] != {} or
                lock[owned_backend.LOCK_FIELD] != owned_backend.PROFILE):
            raise ValueError("local numeric toolchain inventory or profile differs")
        inputs[path] = raw
        local[name] = {"path": path, "bytes": raw, "lock": lock}
    return {"main": {"path": main_path, "bytes": main_raw, "lock": main},
            "local": local, "source_inputs": inputs}


def select_module_toolchain(root, local_numeric=None):
    """Return one complete lock; never filter a selected lock's module order."""
    groups = module_toolchains(root)
    if local_numeric is None:
        selected = groups["main"]
        scope = "main"
    else:
        if local_numeric not in groups["local"]:
            raise ValueError("local numeric module is not registered")
        selected = groups["local"][local_numeric]
        scope = "local_numeric"
    return {**selected, "scope": scope, "local_numeric_module": local_numeric,
            "main_toolchain_lock_sha256": hashlib.sha256(groups["main"]["bytes"]).hexdigest(),
            "source_inputs": groups["source_inputs"]}


def entry_profile(lock, name, program):
    """Bind the component's native calling convention to its checked Core."""
    profiles = lock.get("entry_profiles", {})
    if not isinstance(profiles, dict) or set(profiles) - set(lock["modules"]):
        raise ValueError("entry profiles must name locked modules")
    profile = profiles.get(name, "borrowed-buffers-u32-v1")
    signatures = {
        "borrowed-buffers-u32-v1": (["readbuf", "mutbuf", "mutbuf"], ["u32"]),
        "u64-pair-to-u64-v1": (["u64", "u64"], ["u64"]),
    }
    if not isinstance(profile, str) or profile not in signatures:
        raise ValueError("unknown native entry profile")
    functions = [function for function in program["functions"] if function["name"] == "f0"]
    if len(functions) != 1:
        raise ValueError("native component requires one f0 entry")
    function = functions[0]
    actual = ([parameter["type"] for parameter in function["params"]], function["returns"])
    if actual != signatures[profile]:
        raise ValueError("native entry signature differs from the locked profile")
    if profile == "borrowed-buffers-u32-v1" and program["functions"][0]["name"] != "f0":
        raise ValueError("the borrowed-buffer source entry must be the first function")
    expected_exports = ["f0"] if profile == "u64-pair-to-u64-v1" else []
    if program.get("exports", []) != expected_exports:
        raise ValueError("native exports differ from the locked profile")
    return profile


def admitted_memory_profiles(lock, *, seed_only):
    """Require the dedicated Candidate extent profile and its full B3 build."""
    profiles = lock.get("memory_profiles", {})
    expected = ({"control_candidate_digest": "candidate-owned-slice-extents-v1"}
                if "control_candidate_digest" in lock["modules"] else {})
    if "model_metadata_lookup" in lock["modules"]:
        expected["model_metadata_lookup"] = "model-metadata-owned-slice-extents-v1"
    if "native_turn_capture_state" in lock["modules"]:
        expected["native_turn_capture_state"] = "worker-capture-state-owned-slice-extents-v1"
    if "knowledge_support_normalize" in lock["modules"]:
        expected["knowledge_support_normalize"] = "knowledge-support-normalize-owned-slice-extents-v1"
    if not isinstance(profiles, dict) or profiles != expected:
        if "model_metadata_lookup" in lock["modules"]:
            raise ValueError("memory profiles must exactly bind the admitted Candidate and model metadata modules")
        raise ValueError("memory profiles must exactly bind the admitted Candidate module")
    if "control_candidate_digest" in expected:
        entries = lock.get("entry_profiles", {})
        if (not isinstance(entries, dict)
                or entries.get("control_candidate_digest", "borrowed-buffers-u32-v1")
                != "borrowed-buffers-u32-v1"):
            raise ValueError("Candidate memory profile requires its borrowed-buffer entry")
        if seed_only:
            raise ValueError("seed-only does not support candidate-owned-slice-extents-v1; use the complete B3 build")
    if "model_metadata_lookup" in expected:
        entries = lock.get("entry_profiles", {})
        if (not isinstance(entries, dict)
                or entries.get("model_metadata_lookup", "borrowed-buffers-u32-v1")
                != "borrowed-buffers-u32-v1"):
            raise ValueError("Model metadata extent profile requires its borrowed-buffer entry")
        if seed_only:
            raise ValueError("seed-only does not support model-metadata-owned-slice-extents-v1; use the complete B3 build")
    if "native_turn_capture_state" in expected:
        entries = lock.get("entry_profiles", {})
        if (not isinstance(entries, dict)
                or entries.get("native_turn_capture_state", "borrowed-buffers-u32-v1")
                != "borrowed-buffers-u32-v1"):
            raise ValueError("Worker capture state requires its borrowed-buffer entry")
        if seed_only:
            raise ValueError("seed-only does not support worker-capture-state-owned-slice-extents-v1; use the complete B3 build")
    if "knowledge_support_normalize" in expected:
        entries = lock.get("entry_profiles", {})
        if (not isinstance(entries, dict)
                or entries.get("knowledge_support_normalize", "borrowed-buffers-u32-v1")
                != "borrowed-buffers-u32-v1"):
            raise ValueError("Support normalization requires its borrowed-buffer entry")
        if seed_only:
            raise ValueError("seed-only does not support knowledge-support-normalize-owned-slice-extents-v1; use the complete B3 build")
    return dict(profiles)


def selfhost_object_source(source, program):
    """Rename a checked module for ELF emission without changing its schema."""
    schema = program["schema"]
    if schema not in ("hepta.hia.program.v8", "hepta.hia.program.v9"):
        raise ValueError("unsupported HIA assembly schema")
    header, remainder = source.split(b"\n", 1)
    expected = f"hia-asm.v1 {schema} {program['module']}".encode("ascii")
    if header != expected:
        raise ValueError("HIA assembly header differs from the checked Core")
    return f"hia-asm.v1 {schema} selfhost_elf\n".encode("ascii") + remainder


def inspect_scalar_object(data):
    """Admit the pinned single scalar export, including an empty relocation section."""
    if len(data) < 64:
        raise ValueError("truncated scalar ELF object")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    ident, kind, machine, version, entry, phoff, shoff, flags, ehsize, phsize, phnum, shsize, shnum, names_index = header
    if (ident != b"\x7fELF\x02\x01\x01\x00" + b"\0" * 8
            or (kind, machine, version, entry, phoff, flags, ehsize, phsize, phnum, shsize, shnum, names_index)
            != (1, 62, 1, 0, 0, 0, 64, 0, 0, 64, 7, 4)
            or shoff % 8 or shoff + 7 * 64 != len(data)):
        raise ValueError("ELF header is outside the closed scalar profile")
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, shoff + i * 64) for i in range(7)]
    if any(sections[0]):
        raise ValueError("non-null scalar ELF null section")
    for row in sections[1:]:
        if row[3] or row[4] < 64 or row[4] + row[5] > shoff:
            raise ValueError("scalar ELF section outside the object payload")
    text, sym, strings, names, stack, rela = sections[1:]
    expected_names = b"\0.text\0.symtab\0.strtab\0.shstrtab\0.note.GNU-stack\0.rela.text\0"
    if (data[names[4]:names[4] + names[5]] != expected_names
            or [row[0] for row in sections] != [0, 1, 7, 15, 23, 33, 49]):
        raise ValueError("scalar ELF section-name inventory differs")
    if ((text[1], text[2], text[4], text[6], text[7], text[8], text[9]) != (1, 6, 64, 0, 0, 16, 0)
            or (sym[1], sym[2], sym[5], sym[6], sym[7], sym[8], sym[9]) != (2, 0, 72, 3, 2, 8, 24)
            or (strings[1], strings[2], strings[5], strings[6], strings[7], strings[8], strings[9]) != (3, 0, 4, 0, 0, 1, 0)
            or (names[1], names[2], names[5], names[6], names[7], names[8], names[9]) != (3, 0, 60, 0, 0, 1, 0)
            or (stack[1], stack[2], stack[5], stack[6], stack[7], stack[8], stack[9]) != (1, 0, 0, 0, 0, 1, 0)
            or (rela[1], rela[2], rela[5], rela[6], rela[7], rela[8], rela[9]) != (4, 0, 0, 2, 1, 8, 24)):
        raise ValueError("scalar ELF flags, empty relocation section or links differ")
    if (sym[4] != ((64 + text[5] + 7) & ~7) or strings[4] != sym[4] + 72
            or names[4] != strings[4] + 4 or stack[4] != names[4] + 60
            or rela[4] != ((stack[4] + 7) & ~7) or shoff != rela[4]):
        raise ValueError("scalar ELF payload layout differs")
    symbols = [struct.unpack_from("<IBBHQQ", data, sym[4] + i * 24) for i in range(3)]
    exported = symbols[2]
    if (any(symbols[0]) or symbols[1] != (0, 3, 0, 1, 0, 0)
            or exported[:4] != (1, 18, 0, 1) or exported[5] != 59
            or exported[4] + exported[5] != text[5]
            or data[strings[4]:strings[4] + 4] != b"\0f0\0"):
        raise ValueError("scalar ELF symbol inventory differs")
    wrapper = data[64 + exported[4]:64 + text[5]]
    prefix = bytes.fromhex(
        "554889e54881ec600000004889f8488985a0ffffff"
        "4889f0488985b0ffffff488dbda0ffffff488db5c0ffffffe8"
    )
    suffix = bytes.fromhex("488b85c0ffffffc9c3")
    if wrapper[:len(prefix)] != prefix or wrapper[len(prefix) + 4:] != suffix:
        raise ValueError("scalar entry wrapper differs from the locked two-u64 ABI")
    displacement = struct.unpack_from("<i", wrapper, len(prefix))[0]
    target = exported[4] + len(prefix) + 4 + displacement
    if not 0 <= target < exported[4]:
        raise ValueError("scalar wrapper call does not target its internal function text")
    return {"format": "ELF64-ET_REL", "machine": "EM_X86_64", "exports": ["f0"],
            "undefined_symbols": [], "external_relocations": [], "nonexecuting_stack_note": True,
            "text_offset": 64, "text_bytes": text[5],
            "text_sha256": hashlib.sha256(data[64:64 + text[5]]).hexdigest(),
            "entry_wrapper_offset": exported[4], "entry_wrapper_bytes": exported[5],
            "object_sha256": hashlib.sha256(data).hexdigest(), "empty_relocation_section": True}


def text_section(data):
    """Read the admitted ELF object's text, without changing machine bytes."""
    table = struct.unpack_from("<Q", data, 40)[0]
    count, names_index = struct.unpack_from("<HH", data, 60)
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, table + i * 64) for i in range(count)]
    names = sections[names_index]
    strings = data[names[4]:names[4] + names[5]]
    matches = [row for row in sections if strings[row[0]:].split(b"\0", 1)[0] == b".text"]
    if len(matches) != 1:
        raise ValueError("ELF must contain exactly one .text section")
    row = matches[0]
    return data[row[4]:row[4] + row[5]]


def archive_member(data):
    """Accept one ordinary hia.o member plus the optional GNU symbol index."""
    if not data.startswith(b"!<arch>\n"):
        raise ValueError("not an ordinary static archive")
    at, members, indexes = 8, [], 0
    while at < len(data):
        header = data[at:at + 60]
        if len(header) != 60 or header[58:] != b"`\n":
            raise ValueError("invalid archive header")
        name = header[:16].decode("ascii").rstrip(" ")
        size_text = header[48:58].decode("ascii").strip(" ")
        if not size_text or not size_text.isascii() or not size_text.isdigit():
            raise ValueError("invalid archive member length")
        size, at = int(size_text), at + 60
        end = at + size
        if end > len(data) or size % 2 and data[end:end + 1] != b"\n":
            raise ValueError("truncated archive member")
        if name == "/":
            indexes += 1
        elif name == "hia.o/":
            members.append(data[at:end])
        else:
            raise ValueError("unexpected archive member")
        at = end + size % 2
    if at != len(data) or len(members) != 1 or indexes > 1:
        raise ValueError("archive inventory differs from one HIA object")
    return members[0]


def write_link_receipt(output, name, row, record, report_hash, *, emitter=None):
    abi = row["codex_link_abi"]
    fields = {
        "module": name, "target": record["toolchain"]["target"],
        "mode": record["build_mode"], "revision": record["toolchain"]["revision"],
        "symbol": abi["symbol"], "object": abi["object"], "archive": abi["archive"],
        "archive_member": "hia.o", "source_sha256": row["source_sha256"],
        "toolchain_lock_sha256": record["toolchain_lock_sha256"],
        "build_driver_sha256": record["build_driver_sha256"],
        "cargo_helper_sha256": record["cargo_helper_sha256"],
        "object_sha256": abi["object_sha256"], "text_sha256": abi["text_sha256"],
        "archive_sha256": abi["archive_sha256"],
        "compiler_sha256": record["compiler_sha256"], "build_report_sha256": report_hash,
    }
    extra = archive_backend.link_fields(record, row)
    fields.update(extra)
    version = record["schema"].rsplit(".", 1)[1]
    if emitter is not None:
        emitter.emit(output, name, version, [(key, fields[key]) for key in (*LINK_FIELDS, *extra)], report_hash)
        return
    raw = f"codex.hia.static-link.{version}\n" + "".join(f"{key}={fields[key]}\n" for key in (*LINK_FIELDS, *extra))
    (output / f"{name}.link").write_text(raw, encoding="ascii")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True,
                          capture_output=True, text=True, timeout=30).stdout.strip()


def main():
    import fd_build

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--local-numeric", choices=[owned_backend.MODULE],
                        help="explicit separate numeric lock; not a production owner selection")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--seed-only", action="store_true")
    mode.add_argument("--native-source-producer", type=Path,
                      help="explicit pinned producer/manifest/cold selection JSON; never falls back")
    parser.add_argument("--native-archive", type=Path,
                        help="explicit checked HIA archive selection; independent of source producer")
    parser.add_argument("--native-elf-naming", type=Path,
                        help="explicit HIA ELF naming selection; independent of producer and archive")
    parser.add_argument("--native-elf-shared", type=Path,
                        help="explicit repository HIA shared linker; independent of producer, archive and naming")
    parser.add_argument("--native-source-layout", type=Path,
                        help="explicit HIA source-package layout; requires native producer and ELF naming")
    parser.add_argument("--native-link-receipt", type=Path,
                        help="explicit HIA canonical static-link receipt emission; retains original grammar")
    parser.add_argument("--native-fd-link-receipt", type=Path,
                        help="explicit qualified HIA FD receipt selection; pending selectors are refused")
    args = parser.parse_args()
    if args.seed_only and args.native_link_receipt:
        parser.error("native link receipts require the actual native B1/B2/B3 build")
    if args.seed_only and args.native_fd_link_receipt:
        parser.error("native FD link receipts require the actual native B1/B2/B3 build")
    if args.native_source_layout and (not args.native_source_producer or not args.native_elf_naming):
        parser.error("native source layout requires explicit native source producer and ELF naming")
    if args.seed_only and (args.native_archive or args.native_elf_naming or args.native_elf_shared):
        parser.error("native archive/ELF naming/shared linking requires the actual native B1/B2/B3 build")
    try:
        selection = select_module_toolchain(ROOT, args.local_numeric)
    except (OSError, TypeError, ValueError) as error:
        parser.error(str(error))
    lock_path, lock_bytes, lock = selection["path"], selection["bytes"], selection["lock"]
    if args.native_fd_link_receipt:
        try:
            fd_receipt_backend.check_selection(ROOT, args.native_fd_link_receipt, lock)
        except (OSError, TypeError, ValueError) as error:
            parser.error(str(error))
    try:
        memory_profiles = admitted_memory_profiles(lock, seed_only=args.seed_only)
        owned_profile = owned_backend.admitted_profile(lock, seed_only=args.seed_only)
    except ValueError as error:
        parser.error(str(error))
    if owned_profile and any((args.native_source_producer, args.native_archive,
                              args.native_elf_naming, args.native_elf_shared,
                              args.native_source_layout, args.native_link_receipt,
                              args.native_fd_link_receipt)):
        parser.error("the allocator profile v1 requires native-selfhost and explicit GNU postprocessing")
    owned_inputs = ({ROOT / name: (ROOT / name).read_bytes()
                     for name in ("owned_allocator_backend.py", "cargo_owned_build.rs", "cargo_owned_object.rs")}
                    if owned_profile else {})
    driver_path = Path(__file__)
    driver_bytes = driver_path.read_bytes()
    helper_path = ROOT / "cargo_build.rs"
    helper_bytes = helper_path.read_bytes()
    receipt_helper_path = ROOT / "cargo_native_link_receipt.rs"
    receipt_helper_bytes = receipt_helper_path.read_bytes()
    fd_receipt_helper_path = ROOT / "cargo_native_fd_link_receipt.rs"
    fd_receipt_helper_bytes = fd_receipt_helper_path.read_bytes()
    producer_helper_path = ROOT / "cargo_native_producer.rs"
    producer_helper_bytes = producer_helper_path.read_bytes()
    producer_batches_helper_path = ROOT / "cargo_native_source_batches.rs"
    producer_batches_helper_bytes = producer_batches_helper_path.read_bytes()
    producer_transport_helper_path = ROOT / "cargo_native_source_transport.rs"
    producer_transport_helper_bytes = producer_transport_helper_path.read_bytes()
    archive_driver = ROOT / "native_archive_backend.py"
    archive_helper = ROOT / "cargo_native_archive.rs"
    archive_inputs = {p: p.read_bytes() for p in (archive_driver, archive_helper)}
    naming_driver = ROOT / "native_elf_naming_backend.py"
    naming_helper = ROOT / "cargo_native_elf_naming.rs"
    remainder_helper = ROOT / "cargo_native_elf_remainders.rs"
    naming_inputs = {p: p.read_bytes() for p in (naming_driver, naming_helper, remainder_helper)}
    shared_driver = ROOT / "native_elf_shared_backend.py"
    shared_helper = ROOT / "cargo_native_elf_shared.rs"
    shared_fd_driver = ROOT / "native_elf_shared_fd.py"
    shared_fd_helper = ROOT / "cargo_native_elf_shared_fd.rs"
    shared_inputs = {p: p.read_bytes() for p in (shared_driver, shared_helper, shared_fd_driver, shared_fd_helper)}
    platform_inputs = fd_build.capture(ROOT, lock)
    expected_bootstrap = lock.get("bootstrap_sha256")
    if (not isinstance(expected_bootstrap, str) or len(expected_bootstrap) != 64
            or any(c not in "0123456789abcdef" for c in expected_bootstrap)):
        parser.error("toolchain lock requires a lowercase bootstrap SHA256")
    hepta = args.hepta_root.resolve()
    output = args.output.resolve()
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        parser.error("the pinned native compiler currently targets Linux x86-64")
    if git(hepta, "rev-parse", "HEAD") != lock["revision"]:
        parser.error("Hepta revision differs from hia/toolchain.json")
    if git(hepta, "status", "--porcelain", "--untracked-files=normal"):
        parser.error("the Hepta checkout must be clean, including untracked files")
    if output == ROOT.parent or ROOT.parent in output.parents:
        parser.error("build output must be outside the source checkout; use a temporary directory")
    output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(hepta))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    from tools.qualify_hia_selfhost import build_seed, compile_stage, inspect_selfhost_object, invoke
    from hepta.object_symbols import inspect_object_symbols
    from tools.qualify_hia_selfhost_owned_elf import inspect_owned_object

    record = {
        "schema": (shared_backend.SCHEMA if args.native_elf_shared else
                   naming_backend.SCHEMA if args.native_elf_naming else
                   archive_backend.SCHEMA if args.native_archive else "codex.hia.native-build.v1"), "status": "building",
        "toolchain": lock, "toolchain_lock_sha256": hashlib.sha256(lock_bytes).hexdigest(),
        "module_group": selection["scope"],
        "local_numeric_module": selection["local_numeric_module"],
        "main_toolchain_lock_sha256": selection["main_toolchain_lock_sha256"],
        "build_driver_sha256": hashlib.sha256(driver_bytes).hexdigest(),
        "cargo_helper_sha256": hashlib.sha256(helper_bytes).hexdigest(),
        "receipt_cargo_helper_sha256": hashlib.sha256(receipt_helper_bytes).hexdigest(),
        "fd_receipt_cargo_helper_sha256": hashlib.sha256(fd_receipt_helper_bytes).hexdigest(),
        "producer_cargo_helper_sha256": hashlib.sha256(producer_helper_bytes).hexdigest(),
        "producer_native_batches_cargo_helper_sha256": hashlib.sha256(producer_batches_helper_bytes).hexdigest(),
        "producer_source_transport_cargo_helper_sha256": hashlib.sha256(producer_transport_helper_bytes).hexdigest(),
        "archive_driver_sha256": hashlib.sha256(archive_inputs[archive_driver]).hexdigest(),
        "archive_cargo_helper_sha256": hashlib.sha256(archive_inputs[archive_helper]).hexdigest(),
        "archive_backend": archive_backend.MODE if args.native_archive else archive_backend.LEGACY,
        "object_naming": naming_backend.MODE if args.native_elf_naming else naming_backend.LEGACY,
        "shared_linking": shared_backend.MODE if args.native_elf_shared else shared_backend.LEGACY,
        "shared_driver_sha256": hashlib.sha256(shared_inputs[shared_driver]).hexdigest(),
        "shared_cargo_helper_sha256": hashlib.sha256(shared_inputs[shared_helper]).hexdigest(),
        "shared_fd_driver_sha256": hashlib.sha256(shared_inputs[shared_fd_driver]).hexdigest(),
        "shared_fd_cargo_helper_sha256": hashlib.sha256(shared_inputs[shared_fd_helper]).hexdigest(),
        "naming_driver_sha256": hashlib.sha256(naming_inputs[naming_driver]).hexdigest(),
        "naming_cargo_helper_sha256": hashlib.sha256(naming_inputs[naming_helper]).hexdigest(),
        "remainder_cargo_helper_sha256": hashlib.sha256(naming_inputs[remainder_helper]).hexdigest(),
        "build_mode": "seed-only" if args.seed_only else "native-selfhost",
        "bootstrap_generations": [], "modules": {},
        "whole_codex_rewritten": False, "production_dispatch_migrated": False,
    }
    if owned_profile:
        record.update(gaussian_pairwise_allocator_profile=owned_profile,
                      owned_build_helper_sha256=hashlib.sha256(owned_inputs[ROOT / "owned_allocator_backend.py"]).hexdigest(),
                      owned_cargo_helper_sha256=hashlib.sha256(owned_inputs[ROOT / "cargo_owned_build.rs"]).hexdigest(),
                      owned_object_helper_sha256=hashlib.sha256(owned_inputs[ROOT / "cargo_owned_object.rs"]).hexdigest())
    record["platform_components"] = {}
    record.update({key: hashlib.sha256(platform_inputs[ROOT / name]).hexdigest()
                   for key, name in fd_build.record_inputs(lock).items() if ROOT / name in platform_inputs})
    report = output / "build.json"
    report.write_text(json.dumps(record, indent=2) + "\n")
    try:
        compiler = None
        if not args.seed_only:
            bootstrap = output / "bootstrap"
            bootstrap.mkdir()
            own_source = (hepta / "examples/hia_bootstrap/selfhost.hepta").read_bytes()
            compiler, seed_receipt = build_seed(bootstrap, own_source)
            record["bootstrap_seed"] = seed_receipt
            for generation in ("B1", "B2", "B3"):
                compiler, receipt = compile_stage(
                    bootstrap, generation, compiler, own_source,
                    image_format="seed-shared" if generation == "B1" else "flat-x86-64",
                    workspace_fill=0x5A if generation == "B3" else 0,
                )
                record["bootstrap_generations"].append(receipt)
            hashes = {row["produced_sha256"] for row in record["bootstrap_generations"]}
            if len(hashes) != 1:
                raise RuntimeError("native compiler generations did not reproduce identical bytes")
            record["compiler_fixed_point"] = True
            record["compiler_sha256"] = hashes.pop()
            if record["compiler_sha256"] != expected_bootstrap:
                raise RuntimeError("native compiler differs from the locked bootstrap SHA256")
            record["compiler_qualification_scope"] = "three generation rebuild; component differential tests separate"
        source_inputs = dict(platform_inputs)
        source_inputs.update(selection["source_inputs"])
        source_inputs.update(owned_inputs)
        source_inputs[receipt_helper_path] = receipt_helper_bytes
        source_inputs[fd_receipt_helper_path] = fd_receipt_helper_bytes
        source_inputs[producer_helper_path] = producer_helper_bytes
        source_inputs[producer_batches_helper_path] = producer_batches_helper_bytes
        source_inputs[producer_transport_helper_path] = producer_transport_helper_bytes
        source_inputs.update(archive_inputs)
        source_inputs.update(naming_inputs)
        source_inputs.update(shared_inputs)
        archive_engine = archive_backend.NativeArchive(
            ROOT, args.native_archive, hepta, lock, assemble_program,
            selfhost_object_source, entry_profile, invoke, text_section) if args.native_archive else None
        if archive_engine is not None:
            source_inputs.update(archive_engine.inputs)
        naming_engine = naming_backend.NativeElfNaming(
            ROOT, args.native_elf_naming, hepta, lock, assemble_program,
            selfhost_object_source, entry_profile, invoke, text_section) if args.native_elf_naming else None
        if naming_engine is not None:
            naming_engine.remainders.bootstrap(
                output, compiler, compile_stage, inspect_selfhost_object,
                source_cli_selected=bool(args.native_source_producer))
            source_inputs.update(naming_engine.inputs)
        shared_engine = shared_backend.NativeElfShared(
            ROOT, args.native_elf_shared, hepta, lock, assemble_program,
            selfhost_object_source, entry_profile, text_section, archive_member) if args.native_elf_shared else None
        if shared_engine is not None:
            source_inputs.update(shared_engine.inputs)
        layout_engine = layout_backend.NativeSourceLayout(
            ROOT, args.native_source_layout, hepta, lock, assemble_program,
            selfhost_object_source, entry_profile, invoke, text_section) if args.native_source_layout else None
        if layout_engine is not None:
            layout_engine.bootstrap(output, compiler, compile_stage, inspect_selfhost_object)
            source_inputs.update(layout_engine.inputs)
            record["source_package_framing"] = layout_backend.MODE
        receipt_engine = receipt_backend.NativeLinkReceipt(
            ROOT, args.native_link_receipt, hepta, lock, assemble_program,
            selfhost_object_source, entry_profile, invoke, text_section) if args.native_link_receipt else None
        if receipt_engine is not None:
            source_inputs.update(receipt_engine.inputs)
            record["link_receipt_backend"] = receipt_backend.MODE
        fd_receipt_engine = fd_receipt_backend.NativeFdLinkReceipt(
            ROOT, args.native_fd_link_receipt, hepta, lock, assemble_program,
            selfhost_object_source, entry_profile, invoke, text_section) if args.native_fd_link_receipt else None
        if fd_receipt_engine is not None:
            source_inputs.update(fd_receipt_engine.inputs)
            record["fd_link_receipt_backend"] = fd_receipt_backend.MODE
        component_compile = compile_stage
        if args.native_source_producer:
            import native_source_producer as producer

            record.update(schema=(shared_backend.SCHEMA if shared_engine is not None else
                                  naming_backend.SCHEMA if naming_engine is not None else
                                  archive_backend.SCHEMA if archive_engine is not None else producer.SCHEMA),
                          build_mode=producer.MODE)
            prepared = {}
            for name in [*lock["modules"], *lock.get("platform_components", [])]:
                path = ROOT / f"{name}.hepta"
                source_inputs[path] = path.read_bytes()
                checked = assemble_program(source_inputs[path])
                entry_profile(lock, name, checked.as_dict())
                prepared[name] = selfhost_object_source(source_inputs[path], checked.as_dict())
            if archive_engine is not None:
                prepared[archive_backend.AUXILIARY] = archive_engine.prepared
            if naming_engine is not None:
                prepared[naming_backend.AUXILIARY] = naming_engine.prepared
            if shared_engine is not None:
                prepared[shared_backend.AUXILIARY] = shared_engine.prepared
            if layout_engine is not None:
                prepared[layout_backend.AUXILIARY] = layout_engine.prepared
            if receipt_engine is not None:
                prepared[receipt_backend.AUXILIARY] = receipt_engine.prepared
            if fd_receipt_engine is not None:
                prepared[fd_receipt_backend.AUXILIARY] = fd_receipt_engine.prepared
            component_compile, receipt_sha, producer_inputs = producer.compile_components(
                args.native_source_producer, compiler, prepared, output,
                text_builder=naming_engine.remainders if naming_engine is not None else None,
                source_framer=layout_engine)
            record["native_producer_receipt_sha256"] = receipt_sha
            producer_record = json.loads((output / "native-producer/producer-receipt.json").read_bytes())
            if producer_record["schema"] == "codex.hia.native-source-producer-batches.v2":
                record["native_producer_batch_schema"] = producer_record["schema"]
            source_inputs.update(producer_inputs)
            if layout_engine is not None:
                layout_engine.accept_batch(output, compiler, component_compile, receipt_sha)
                record["native_source_layout_recipe_sha256"] = layout_engine.recipe_sha256
                source_inputs.update(layout_engine.inputs)
        if archive_engine is not None:
            archive_engine.build(output, compiler, component_compile, inspect_selfhost_object,
                                 record["build_mode"], record.get("native_producer_receipt_sha256"))
            source_inputs.update(archive_engine.inputs)
        if naming_engine is not None:
            naming_engine.build(output, compiler, component_compile, inspect_selfhost_object,
                                record["build_mode"], record.get("native_producer_receipt_sha256"))
            source_inputs.update(naming_engine.inputs)
        if shared_engine is not None:
            shared_engine.build(output, compiler, component_compile, inspect_selfhost_object,
                                record["build_mode"], record.get("native_producer_receipt_sha256"))
            source_inputs.update(shared_engine.inputs)
        if receipt_engine is not None:
            receipt_engine.build(output, compiler, component_compile, inspect_selfhost_object,
                                 record["build_mode"], record.get("native_producer_receipt_sha256"))
            record.update(receipt_engine.record_fields())
            source_inputs.update(receipt_engine.inputs)
        if fd_receipt_engine is not None:
            fd_receipt_engine.build(output, compiler, component_compile, inspect_selfhost_object,
                                     record["build_mode"], record.get("native_producer_receipt_sha256"))
            record.update(fd_receipt_engine.record_fields())
            source_inputs.update(fd_receipt_engine.inputs)
        for name in lock["modules"]:
            source_path = ROOT / f"{name}.hepta"
            source = source_path.read_bytes()
            source_inputs[source_path] = source
            checked = assemble_program(source)
            profile = entry_profile(lock, name, checked.as_dict())
            owned = owned_profile and name == owned_backend.MODULE
            library = output / f"{name}.so"
            row = {"source_sha256": hashlib.sha256(source).hexdigest(), "core_sha256": checked.sha256,
                   "entry_profile": profile}
            if name in memory_profiles:
                if compiler is None or profile != "borrowed-buffers-u32-v1":
                    if name == "model_metadata_lookup":
                        raise ValueError("Model metadata dynamic extents require the complete B3 borrowed-buffer path")
                    raise ValueError("Candidate dynamic extents require the complete B3 borrowed-buffer path")
                row["memory_profile"] = memory_profiles[name]
            if compiler is None:
                row["build"] = build_program_machine(
                    checked, library, linker="ld",
                    foreign_buffer_exports=(("f0", lock["borrowed_buffer_capacity"]),)
                    if profile == "borrowed-buffers-u32-v1" else (),
                )
            else:
                object_source = selfhost_object_source(source, checked.as_dict())
                obj, receipt = component_compile(output, name, compiler, object_source,
                                             output_extension=".o")
                row["compilation"] = receipt
                if owned:
                    row["object_inventory"] = inspect_owned_object(obj.read_bytes())
                    row["allocator_profile"] = owned_profile
                    row["allocation_domain"] = {"maximum_live_payload_bytes": 62984,
                        "maximum_seed_allocations": 3, "maximum_step_allocations": 4,
                        "scope": "source bound; allocator bookkeeping and call time measured separately"}
                else:
                    row["object_inventory"] = (inspect_scalar_object(obj.read_bytes())
                                               if profile == "u64-pair-to-u64-v1"
                                               else inspect_selfhost_object(obj.read_bytes()))
                if shared_engine is None:
                    command = ["ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                               "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=gnu",
                               str(obj), *(["-lc"] if owned else []), "-o", str(library)]
                    subprocess.run(command, check=True, capture_output=True, timeout=60)
                    row["link_command"] = command
                    row["linker_role"] = "links HIA-emitted object; no C/Rust code generation"
                else:
                    row["shared_raw_recipe_sha256"] = shared_engine.emit(name, "raw", library, obj, "f0")
                    row["linker_role"] = "repository HIA emits complete closed ET_DYN; no ld for this product"
                # Each HIA component exports f0. Rename the generated ELF entry
                # for simultaneous linkage; all algorithm code remains HIA.
                public_symbol = f"codex_hia_{name}"
                named_obj = output / f"{name}.namespaced.o"
                objcopy_command = None
                if naming_engine is None:
                    objcopy_command = ["objcopy"]
                    if profile == "u64-pair-to-u64-v1":
                        # The strict scalar inspection proved this section empty.
                        # Keep the existing six-section Cargo admission contract.
                        objcopy_command.append("--remove-section=.rela.text")
                    objcopy_command += [f"--redefine-sym=f0={public_symbol}", str(obj), str(named_obj)]
                    subprocess.run(objcopy_command, check=True, capture_output=True, timeout=60)
                else:
                    row["naming_recipe_sha256"] = naming_engine.emit(
                        name, named_obj, obj, public_symbol, profile)
                original_bytes, named_bytes = obj.read_bytes(), named_obj.read_bytes()
                symbols = inspect_object_symbols(named_bytes, "ELF64", 62)
                if symbols != {"defined": frozenset({public_symbol}),
                               "undefined": frozenset({"calloc", "free"}) if owned else frozenset()}:
                    raise ValueError("namespaced object has unexpected exports or imports")
                original_text, named_text = text_section(original_bytes), text_section(named_bytes)
                if original_text != named_text:
                    raise ValueError("ELF symbol renaming changed HIA machine code")
                if owned:
                    row["named_owned_inventory"] = owned_backend.inspect_named_object(named_bytes, public_symbol)
                    owned_backend.require_same_relocations(row["object_inventory"], row["named_owned_inventory"])
                if profile == "u64-pair-to-u64-v1":
                    if struct.unpack_from("<H", named_bytes, 60)[0] != 6:
                        raise ValueError("scalar ELF normalization must retain six sections")
                    row["object_normalization"] = {
                        "removed_section": ".rela.text", "removed_payload_bytes": 0,
                        "text_unchanged": True, "imports_added": False,
                        "source_object_sha256": hashlib.sha256(original_bytes).hexdigest(),
                        "normalized_object_sha256": hashlib.sha256(named_bytes).hexdigest(),
                    }
                archive = output / f"lib{public_symbol}.a"
                if archive_engine is None:
                    with tempfile.TemporaryDirectory(prefix=".hia-archive-", dir=output) as temporary:
                        member = Path(temporary) / "hia.o"
                        member.write_bytes(named_bytes)
                        subprocess.run(["ar", "crsD", str(archive), str(member)], check=True,
                                       capture_output=True, timeout=60)
                else:
                    row["archive_recipe_sha256"] = archive_engine.emit(name, archive, [named_bytes], "pure")
                archive_bytes = archive.read_bytes()
                if archive_member(archive_bytes) != named_bytes:
                    raise ValueError("archive member differs from the HIA object")
                named_library = output / f"lib{public_symbol}.so"
                named_link_command = None
                if shared_engine is None:
                    named_link_command = [
                        "ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z",
                        "noexecstack", "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=gnu",
                        *(["--undefined=" + public_symbol, str(archive)] if archive_engine is not None else [str(named_obj)]),
                        *(["-lc"] if owned else []), "-o", str(named_library),
                    ]
                    subprocess.run(named_link_command, check=True, capture_output=True, timeout=60)
                else:
                    row["shared_named_recipe_sha256"] = shared_engine.emit(
                        name, "namespaced", named_library, named_obj, public_symbol,
                        archive=archive, archive_backend=record["archive_backend"],
                        archive_recipe=row.get("archive_recipe_sha256"))
                row["codex_link_abi"] = {
                    "symbol": public_symbol, "library": named_library.name,
                    "object": named_obj.name, "archive": archive.name,
                    "archive_member": "hia.o", "archive_bytes": len(archive_bytes),
                    "archive_sha256": hashlib.sha256(archive_bytes).hexdigest(),
                    "text_sha256": hashlib.sha256(named_text).hexdigest(),
                    "defined_symbols": sorted(symbols["defined"]), "undefined_symbols": sorted(symbols["undefined"]),
                    "object_sha256": digest(named_obj),
                    "library_sha256": digest(named_library),
                    "naming_backend": record["object_naming"],
                    **({"link_command": named_link_command} if named_link_command is not None else
                       {"shared_recipe_sha256": row["shared_named_recipe_sha256"]}),
                    "scope": "ELF namespaced symbol; HIA-compiled machine implementation",
                }
                if naming_engine is None:
                    row["codex_link_abi"]["objcopy_command"] = objcopy_command
            row["library_sha256"] = digest(library)
            row["library_bytes"] = library.stat().st_size
            row["build_status"] = "built_not_yet_behaviorally_verified"
            record["modules"][name] = row
        for name in lock.get("platform_components", []):
            source_path = ROOT / f"{name}.hepta"
            source = source_path.read_bytes()
            source_inputs[source_path] = source
            checked = assemble_program(source)
            record["platform_components"][name] = fd_build.build(
                ROOT, output, compiler, source, checked, component_compile, inspect_selfhost_object,
                inspect_object_symbols, selfhost_object_source, text_section, archive_builder=archive_engine,
                naming_builder=naming_engine, shared_builder=shared_engine, module=name)
        if archive_engine is not None:
            record["native_archive_receipt_sha256"] = archive_engine.finish(
                [*lock["modules"], *lock.get("platform_components", [])])
            record["native_archive_module_count"] = len(archive_engine.rows)
        if naming_engine is not None:
            record["native_elf_naming_receipt_sha256"] = naming_engine.finish(
                [*lock["modules"], *lock.get("platform_components", [])])
            record["native_elf_naming_module_count"] = len(naming_engine.rows)
            source_inputs.update(naming_engine.inputs)
        if shared_engine is not None:
            record["native_elf_shared_receipt_sha256"] = shared_engine.finish([*lock["modules"], *lock.get("platform_components", [])])
            record["native_elf_shared_module_count"] = len(shared_engine.rows)
            source_inputs.update(shared_engine.inputs)
        if layout_engine is not None:
            record["native_source_layout_receipt_sha256"] = layout_engine.finish()
            source_inputs.update(layout_engine.inputs)
        if git(hepta, "rev-parse", "HEAD") != lock["revision"] or git(hepta, "status", "--porcelain"):
            raise RuntimeError("Hepta checkout changed during build")
        if (lock_path.read_bytes() != lock_bytes or driver_path.read_bytes() != driver_bytes
                or helper_path.read_bytes() != helper_bytes):
            raise RuntimeError("build driver, Cargo helper or toolchain lock changed during build")
        if any(path.read_bytes() != captured for path, captured in source_inputs.items()):
            raise RuntimeError("HIA component source changed during build")
        record["status"] = "built"
    except BaseException as error:
        record["status"] = "failed"
        record["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        report.write_text(json.dumps(record, indent=2) + "\n")
    if not args.seed_only:
        report_hash = digest(report)
        try:
            for name, row in record["modules"].items():
                if row.get("allocator_profile"):
                    owned_backend.write_receipt(output, name, row, record, report_hash, LINK_FIELDS)
                else:
                    write_link_receipt(output, name, row, record, report_hash, emitter=receipt_engine)
            fd_build.write_receipt(output, record, report_hash, emitter=fd_receipt_engine)
            if fd_receipt_engine is not None:
                fd_receipt_engine.finish(lock.get("platform_components", []), report_hash)
            if receipt_engine is not None:
                receipt_engine.finish(lock["modules"], report_hash)
                if (lock_path.read_bytes() != lock_bytes or driver_path.read_bytes() != driver_bytes
                        or helper_path.read_bytes() != helper_bytes
                        or any(path.read_bytes() != raw for path, raw in source_inputs.items())):
                    raise RuntimeError("native receipt source or build inputs changed during emission")
        except BaseException as error:
            record.update(status="failed", error=f"{type(error).__name__}: {error}")
            raise
        finally:
            errors = []
            if receipt_engine is not None or fd_receipt_engine is not None:
                captured = {lock_path: lock_bytes, driver_path: driver_bytes, helper_path: helper_bytes,
                            **source_inputs,
                            **(receipt_engine.inputs if receipt_engine is not None else {}),
                            **(fd_receipt_engine.inputs if fd_receipt_engine is not None else {})}
                for path, raw in captured.items():
                    try:
                        if path.read_bytes() != raw:
                            raise RuntimeError("captured receipt input changed")
                    except BaseException as error:
                        errors.append({"path": str(path), "error": f"{type(error).__name__}: {error}"})
            if errors:
                record.update(status="failed", receipt_finally_errors=errors)
            if record["status"] == "failed":
                report.write_text(json.dumps(record, indent=2) + "\n")
            if errors and sys.exc_info()[0] is None:
                raise RuntimeError("native receipt input finally failed")
    print(json.dumps({"status": record["status"], "build_mode": record["build_mode"],
                      "report": str(report), "modules": list(record["modules"])}))


if __name__ == "__main__":
    main()
