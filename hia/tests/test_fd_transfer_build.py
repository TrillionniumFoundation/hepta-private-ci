"""Test the real Cargo FD helper with isolated source and artifact mutations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from fd_admission import HIA, admit, unchanged
from fd_build import inputs
from test_build_receipt import update_field
from native_producer_admission import fixture_inputs
from native_archive_admission import mutation_paths, selected as archive_selected
from native_archive_mutations import rejected_cases as rejected_archive_cases
from native_elf_naming_admission import selected as naming_selected
from native_elf_naming_mutations import rejected_cases as rejected_naming_cases
from native_elf_shared_admission import selected as shared_selected
from native_elf_shared_mutations import rejected_cases as rejected_shared_cases
from native_fd_link_receipt_admission import fixture_inputs as fd_receipt_fixture_inputs, selected as fd_receipt_selected, rejected_cases as rejected_fd_receipt_cases


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main(module="fd_transfer"):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--rustc", default=os.environ.get("RUSTC") or shutil.which("rustc"))
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if not args.rustc:
        parser.error("the real Rust compiler is required")
    report = {"schema": "codex.hia.fd-build-receipt-test.v1", "passed": False,
              "skipped": 0, "checks": 0, "cases": [], "module": module}
    try:
        custody = admit(args.artifacts, module)
        with tempfile.TemporaryDirectory(prefix="hia-fd-admission-") as temp:
            base = Path(temp); source = base / "source/hia"; source.mkdir(parents=True)
            manifest = base / "source/codex-rs/utils/hia-native"; manifest.mkdir(parents=True)
            native = base / "native"; (native / "bootstrap").mkdir(parents=True)
            saved = {}
            for name in ("build.py", "cargo_build.rs", "toolchain.json", f"{module}.hepta", *inputs(module).values()):
                saved[source / name] = (HIA / name).read_bytes()
            for name in ("build.json", f"{module}.link", f"{module}.namespaced.o", f"{module}.adapter.o",
                         f"libcodex_hia_{module}.a", *(f"bootstrap/B{i}.image.bin" for i in (1, 2, 3))):
                saved[native / name] = (args.artifacts / name).read_bytes()
            saved.update(fixture_inputs(args.artifacts, source, native))
            saved.update(fd_receipt_fixture_inputs(args.artifacts, source, native))
            for path, raw in saved.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            driver = base / "helper.rs"
            driver.write_text('include!("source/hia/cargo_build.rs");\ninclude!("source/hia/cargo_fd_build.rs");\nfn main(){link_native_fd("' + module + '");}\n')
            executable = base / "helper"
            subprocess.run([args.rustc, "--edition=2024", "-O", str(driver), "-o", str(executable)],
                           check=True, capture_output=True, timeout=120)
            feature = "CARGO_FEATURE_" + module.upper()
            env = {**os.environ, "CARGO_FEATURE_HIA_NATIVE": "1", feature: "1", "CARGO_MANIFEST_DIR": str(manifest),
                   "CODEX_HIA_NATIVE_LIB_DIR": str(native), "OUT_DIR": str(base / "out"),
                   "CARGO_CFG_TARGET_OS": "linux", "CARGO_CFG_TARGET_ARCH": "x86_64",
                   "CARGO_CFG_TARGET_ENV": "gnu", "CARGO_CFG_TARGET_POINTER_WIDTH": "64",
                   "CARGO_CFG_TARGET_ENDIAN": "little"}

            def restore():
                for path, raw in saved.items():
                    if path.read_bytes() != raw:
                        path.write_bytes(raw)

            def run(label, accepted=False, overrides=None, remove=()):
                current = {**env, **(overrides or {})}
                for key in remove:
                    current.pop(key, None)
                try:
                    result = subprocess.run([str(executable)], env=current, capture_output=True,
                                            text=True, timeout=30)
                    report["cases"].append({"name": label, "accepted": result.returncode == 0,
                                            "returncode": result.returncode, "stderr": result.stderr[-2000:]})
                    if (result.returncode == 0) != accepted:
                        raise AssertionError(label + ": " + result.stderr)
                    report["checks"] += 1
                finally:
                    restore()

            run("admit-exact-native", True)
            if (base / f"out/libcodex_hia_{module}.a").read_bytes() != saved[native / f"libcodex_hia_{module}.a"]:
                raise AssertionError("Cargo changed the captured archive")
            run("disabled-feature", True, {"CARGO_MANIFEST_DIR": "/nonexistent", "CARGO_CFG_TARGET_OS": "windows",
                                             "CODEX_HIA_TOOLCHAIN_JSON": "/missing/explicit/toolchain.json"},
                ("CARGO_FEATURE_HIA_NATIVE", "CODEX_HIA_NATIVE_LIB_DIR", "OUT_DIR"))
            relocated = base / "fd-build-script.crf" / "m"
            relocated.mkdir(parents=True)
            declared_out = base / "declared-fd-out"
            declared = {"CODEX_HIA_TOOLCHAIN_JSON": str(source / "toolchain.json"),
                        "CARGO_MANIFEST_DIR": str(relocated), "OUT_DIR": str(declared_out)}
            run("fd-declared-source-outside-manifest-ancestors", True, declared)
            if (declared_out / f"libcodex_hia_{module}.a").read_bytes() != saved[native / f"libcodex_hia_{module}.a"]:
                raise AssertionError("Declared FD source changed the captured archive")
            run("fd-declared-source-without-cargo-manifest", True, declared, ("CARGO_MANIFEST_DIR",))
            wrong_hia = base / "wrong-source" / "hia"
            wrong_hia.mkdir(parents=True)
            (wrong_hia / "toolchain.json").write_bytes(saved[source / "toolchain.json"] + b"\n")
            rejected_out = base / "rejected-declared-fd"
            run("fd-declared-source-does-not-fall-back-to-valid-manifest", overrides={
                "CODEX_HIA_TOOLCHAIN_JSON": str(wrong_hia / "toolchain.json"),
                "OUT_DIR": str(rejected_out)})
            if rejected_out.exists():
                raise AssertionError("Wrong declared FD source staged an archive")
            for path in mutation_paths(saved, module):
                raw = saved[path]
                if path.name != f"{module}.link":
                    path.write_bytes(raw + b"\n"); run("changed-" + path.name)
            receipt = native / f"{module}.link"
            for key, value in (("mode", "seed-only"), ("module", "wire_frame"), ("profile", "borrowed-buffers-u32-v1"),
                               ("symbol", f"hia_{module}_v1"), ("policy_symbol", "other_policy"),
                               ("policy_object", "../policy.o"), ("adapter_object", "../adapter.o"),
                               ("archive", "../other.a"), ("adapter_member", "policy.o"), ("revision", "0" * 40)):
                update_field(receipt, key, value); run("wrong-field-" + key)
            for label, raw in (("extra", saved[receipt] + b"unexpected=value\n"),
                               ("schema", saved[receipt].replace(b"fd-static-link.", b"static-link.")),
                               ("CRLF", saved[receipt].replace(b"\n", b"\r\n"))):
                receipt.write_bytes(raw); run("noncanonical-" + label)
            for key, value in (("status", "failed"), ("build_mode", "seed-only"), ("compiler_fixed_point", False)):
                path = native / "build.json"; obj = json.loads(saved[path]); obj[key] = value
                path.write_text(json.dumps(obj, indent=2) + "\n")
                update_field(receipt, "build_report_sha256", digest(path.read_bytes()))
                run("rehashed-build-" + key)
            for key, value in (("CARGO_CFG_TARGET_OS", "windows"), ("CARGO_CFG_TARGET_ARCH", "aarch64"),
                               ("CARGO_CFG_TARGET_ENV", "musl"), ("CARGO_CFG_TARGET_POINTER_WIDTH", "32"),
                               ("CARGO_CFG_TARGET_ENDIAN", "big")):
                run("unsupported-" + key, overrides={key: value})
            run("missing-libdir", remove=("CODEX_HIA_NATIVE_LIB_DIR",))
            run("missing-fd-feature", remove=(feature,))
            adapter = native / f"{module}.adapter.o"; original = saved[adapter]
            table = struct.unpack_from("<Q", original, 40)[0]
            sections = [struct.unpack_from("<IIQQQQIIQQ", original, table + i * 64) for i in range(9)]
            sym, relocation = sections[6][4], sections[2][4]
            changes = [("weak-entry", sym + 28, b"\x22"), ("visible-import", sym + 53, b"\0"),
                       ("import-name", sections[7][4] + struct.unpack_from("<I", original, sym + 48)[0], b"x"),
                       ("relocation-target", relocation + 8, struct.pack("<Q", (1 << 32) | 4)),
                       ("relocation-kind", relocation + 8, struct.pack("<Q", (2 << 32) | 1)),
                       ("relocation-offset", relocation, struct.pack("<Q", 0)),
                       ("relocation-addend", relocation + 16, struct.pack("<q", 0))]
            archive = native / f"libcodex_hia_{module}.a"
            for label, at, change in changes:
                altered = bytearray(original); altered[at:at + len(change)] = change
                adapter.write_bytes(altered); archive.write_bytes(saved[archive].replace(original, altered))
                update_field(receipt, "adapter_object_sha256", digest(altered))
                update_field(receipt, "archive_sha256", digest(archive.read_bytes()))
                run("rehashed-adapter-" + label)
            policy = native / f"{module}.namespaced.o"; raw = saved[policy]
            table = struct.unpack_from("<Q", raw, 40)[0]; count = struct.unpack_from("<H", raw, 60)[0]
            entries = []
            for i in range(count):
                row = struct.unpack_from("<IIQQQQIIQQ", raw, table + i * 64)
                if row[1] == 2:
                    entries.extend(range(row[4], row[4] + row[5], 24))
            public = next(at for at in entries if raw[at + 4] >> 4 == 1)
            changed = bytearray(raw); changed[public + 6:public + 8] = b"\0\0"
            policy.write_bytes(changed); archive.write_bytes(saved[archive].replace(raw, changed))
            update_field(receipt, "policy_object_sha256", digest(changed))
            update_field(receipt, "archive_sha256", digest(archive.read_bytes()))
            run("rehashed-policy-import")
            raw = saved[archive]; at = 8
            while raw[at:at + 16].rstrip() != b"adapter.o/":
                size = int(raw[at + 48:at + 58]); at += 60 + size + size % 2
            size = int(raw[at + 48:at + 58]); member = raw[at:at + 60 + size + size % 2]
            archive.write_bytes(raw + member)
            update_field(receipt, "archive_sha256", digest(archive.read_bytes()))
            run("rehashed-extra-archive-member")
            if archive_selected(json.loads(saved[native / "build.json"])):
                rejected_archive_cases(native, module, lambda label: run(label))
            if naming_selected(json.loads(saved[native / "build.json"])):
                rejected_naming_cases(native, module, lambda label: run(label))
            if shared_selected(json.loads(saved[native / "build.json"])):
                rejected_shared_cases(native, module, lambda label: run(label))
                run("admit-exact-native-after-shared-mutations", True)
            if fd_receipt_selected(json.loads(saved[native / "build.json"])):
                rejected_fd_receipt_cases(native, module, lambda label: run(label))
                run("admit-exact-native-after-fd-receipt-mutations", True)
            report["helper_executable_sha256"] = digest(executable.read_bytes())
        unchanged(custody); report["passed"] = True
    finally:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "checks": report["checks"], "report": str(args.report)}))


if __name__ == "__main__":
    main()
