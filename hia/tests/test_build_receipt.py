"""Run the real Cargo helper against native builds and isolated input mutations."""

import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from native_producer_admission import fixture_inputs, native_mode
from native_link_receipt_admission import (
    fixture_inputs as receipt_fixture_inputs,
    selected as receipt_selected,
    rejected_cases as rejected_receipt_cases,
)
from native_archive_admission import mutation_paths, selected as archive_selected
from native_archive_mutations import rejected_cases as rejected_archive_cases
from native_elf_naming_admission import selected as naming_selected
from native_elf_naming_mutations import rejected_cases as rejected_naming_cases
from native_elf_shared_admission import selected as shared_selected
from native_elf_shared_mutations import rejected_cases as rejected_shared_cases
from native_source_layout_mutations import (
    selected as layout_selected,
    rejected_cases as rejected_layout_cases,
)

ROOT = Path(__file__).resolve().parents[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def update_field(path, key, value):
    lines = path.read_text().splitlines()
    matches = [i for i, line in enumerate(lines) if line.startswith(key + "=")]
    if len(matches) != 1:
        raise AssertionError(f"expected one receipt field {key}")
    lines[matches[0]] = key + "=" + value
    path.write_text("\n".join(lines) + "\n")


OWNED_MODULES = ("gaussian_pairwise_frame", "gaussian_pairwise_forecast")
OWNED_FEATURES = {
    "gaussian_pairwise_frame": "CARGO_FEATURE_GAUSSIAN_PAIRWISE_FRAME",
    "gaussian_pairwise_forecast": "CARGO_FEATURE_GAUSSIAN_PAIRWISE_FORECAST",
}
OWNED_HELPERS = {
    "gaussian_pairwise_frame": "gaussian_owned",
    "gaussian_pairwise_forecast": "gaussian_forecast_owned",
}
OWNED_INPUTS = (
    "owned_allocator_backend.py",
    "cargo_owned_build.rs",
    "cargo_owned_object.rs",
)


def owned_modules(lock):
    from owned_allocator_backend import admitted_profile

    if admitted_profile(lock, seed_only=False) is None:
        return ()
    return tuple(name for name in OWNED_MODULES if name in lock["modules"])


def receipt_name(module, owned):
    return module + (".owned.link" if module in owned else ".link")


def helper_source(owned):
    if type(owned) is not tuple or owned != tuple(
        name for name in OWNED_MODULES if name in owned
    ):
        raise ValueError("unexpected owned receipt module sequence")
    declarations = "".join(
        "mod "
        + OWNED_HELPERS[name]
        + ' { include!("source/hia/cargo_owned_build.rs"); }\n'
        for name in owned
    )
    branches = []
    for name in owned:
        branches.extend(
            (
                'if arg == "'
                + name
                + '" { '
                + OWNED_HELPERS[name]
                + "::link_owned_native(&arg); }",
                'if arg == "--pure-owned:'
                + name
                + '" { link_native("'
                + name
                + '"); }',
            )
        )
    dispatch = " else ".join(branches)
    dispatch += " else { link_native(&arg); }" if branches else "link_native(&arg);"
    return (
        'include!("source/hia/cargo_build.rs");\n' + declarations + "fn main() {\n"
        "  let arg = std::env::args().nth(1).unwrap_or_default();\n"
        '  if arg == "--sha256" {\n'
        "    let mut input = Vec::new();\n"
        "    std::io::Read::read_to_end(&mut std::io::stdin(), &mut input)"
        '.unwrap_or_else(|e| panic!("{e}"));\n'
        '    println!("{}", hia_sha256(&input));\n'
        "  } else { " + dispatch + " }\n"
        "}\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--rustc", default=shutil.which("rustc"))
    parser.add_argument("--report", type=Path)
    parser.add_argument(
        "--mutation-module",
        help="module whose artifact/receipt mutations are exercised",
    )
    args = parser.parse_args()
    if not args.rustc:
        parser.error("rustc is required; this test never skips the Rust helper")
    artifacts = args.artifacts.resolve()
    lock = json.loads((ROOT / "toolchain.json").read_bytes())
    modules = lock["modules"]
    owned = owned_modules(lock)
    mutation_module = (
        args.mutation_module if args.mutation_module is not None else modules[0]
    )
    if mutation_module not in modules:
        parser.error("--mutation-module must name a locked HIA module")
    observed = []
    with tempfile.TemporaryDirectory(prefix="codex-hia-build-check-") as temporary:
        base = Path(temporary)
        fixture_hia = base / "source" / "hia"
        fixture_hia.mkdir(parents=True)
        manifest = base / "source" / "codex-rs" / "apply-patch"
        manifest.mkdir(parents=True)
        native = base / "artifacts"
        (native / "bootstrap").mkdir(parents=True)
        inputs = {}
        for name in [
            "build.py",
            "cargo_build.rs",
            "toolchain.json",
            *(f"{m}.hepta" for m in modules),
            *(OWNED_INPUTS if owned else ()),
        ]:
            inputs[fixture_hia / name] = (ROOT / name).read_bytes()
        for name in [
            "build.json",
            *(f"bootstrap/B{i}.image.bin" for i in (1, 2, 3)),
            *(receipt_name(m, owned) for m in modules),
            *(f"{m}.namespaced.o" for m in modules),
            *(f"libcodex_hia_{m}.a" for m in modules),
        ]:
            inputs[native / name] = (artifacts / name).read_bytes()
        extra = fixture_inputs(artifacts, fixture_hia, native)
        extra.update(receipt_fixture_inputs(artifacts, fixture_hia, native))
        inputs.update(extra)
        for path, raw in inputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        helper = fixture_hia / "cargo_build.rs"
        driver = base / "helper.rs"
        driver.write_text(helper_source(owned))
        executable = base / "helper"
        subprocess.run(
            [args.rustc, "--edition=2024", "-O", str(driver), "-o", str(executable)],
            check=True,
            capture_output=True,
            timeout=120,
        )
        for length in (0, 1, 3, 55, 56, 63, 64, 65, 1000, 1_000_000):
            raw = bytes((i * 37 + 19) % 256 for i in range(length))
            result = (
                subprocess.run(
                    [str(executable), "--sha256"],
                    input=raw,
                    capture_output=True,
                    check=True,
                    timeout=30,
                )
                .stdout.decode()
                .strip()
            )
            if result != digest(raw):
                raise AssertionError(f"SHA256 disagrees with hashlib at {length} bytes")
            observed.append(f"sha256-{length}")
        env = dict(os.environ)
        for feature in OWNED_FEATURES.values():
            env.pop(feature, None)
        env.update(
            {
                "CARGO_FEATURE_HIA_NATIVE": "1",
                "CARGO_MANIFEST_DIR": str(manifest),
                "CODEX_HIA_NATIVE_LIB_DIR": str(native),
                "OUT_DIR": str(base / "out"),
                "CARGO_CFG_TARGET_OS": "linux",
                "CARGO_CFG_TARGET_ARCH": "x86_64",
                "CARGO_CFG_TARGET_ENV": "gnu",
                "CARGO_CFG_TARGET_POINTER_WIDTH": "64",
                "CARGO_CFG_TARGET_ENDIAN": "little",
            }
        )

        def run(label, module, accepted, overrides=None, remove=()):
            current = dict(env)
            if module in owned:
                current[OWNED_FEATURES[module]] = "1"
            current.update(overrides or {})
            for key in remove:
                current.pop(key, None)
            result = subprocess.run(
                [str(executable), module],
                env=current,
                capture_output=True,
                text=True,
                timeout=30,
            )
            if (result.returncode == 0) != accepted:
                raise AssertionError(
                    f"{label}: exit {result.returncode}: {result.stderr}"
                )
            observed.append(label)

        run(
            "feature-disabled-needs-no-files-or-target",
            modules[0],
            True,
            {
                "CARGO_MANIFEST_DIR": "/nonexistent",
                "CARGO_CFG_TARGET_OS": "windows",
                "CODEX_HIA_TOOLCHAIN_JSON": "/missing/explicit/toolchain.json",
            },
            ("CARGO_FEATURE_HIA_NATIVE", "CODEX_HIA_NATIVE_LIB_DIR", "OUT_DIR"),
        )
        for module in modules:
            run(f"accepted-{module}", module, True)
            staged = base / "out" / f"libcodex_hia_{module}.a"
            if staged.read_bytes() != inputs[native / staged.name]:
                raise AssertionError("Cargo staging changed archive bytes")
        for owned_name in owned:
            owned_receipt = native / receipt_name(owned_name, owned)
            run(
                "owned-requires-independent-feature-" + owned_name,
                owned_name,
                False,
                remove=(OWNED_FEATURES[owned_name],),
            )
            for other in owned:
                if other == owned_name:
                    continue
                run(
                    "owned-crossed-feature-" + owned_name,
                    owned_name,
                    False,
                    overrides={OWNED_FEATURES[other]: "1"},
                    remove=(OWNED_FEATURES[owned_name],),
                )
            pure_argument = "--pure-owned:" + owned_name
            run("owned-rejected-by-pure-reader-" + owned_name, pure_argument, False)
            misplaced = native / (owned_name + ".link")
            if misplaced.exists():
                raise AssertionError("owned module unexpectedly has a pure receipt")
            try:
                misplaced.write_bytes(inputs[owned_receipt])
                run(
                    "owned-receipt-cannot-enter-pure-port-" + owned_name,
                    pure_argument,
                    False,
                )
            finally:
                misplaced.unlink()
            original_owned = inputs[owned_receipt]
            for key, value in [
                ("allocator_profile", "unknown"),
                ("mode", "native-selfhost-source-bundle-v1"),
                ("module", modules[0]),
                ("object", "../other.o"),
                ("archive", "../other.a"),
            ]:
                try:
                    update_field(owned_receipt, key, value)
                    run(
                        "owned-wrong-receipt-" + key + "-" + owned_name,
                        owned_name,
                        False,
                    )
                finally:
                    owned_receipt.write_bytes(original_owned)
            try:
                owned_receipt.write_bytes(
                    inputs[native / receipt_name(modules[0], owned)]
                )
                run("owned-refuses-pure-receipt-" + owned_name, owned_name, False)
            finally:
                owned_receipt.write_bytes(original_owned)
            for other in owned:
                if other == owned_name:
                    continue
                try:
                    owned_receipt.write_bytes(
                        inputs[native / receipt_name(other, owned)]
                    )
                    run(
                        "owned-refuses-crossed-receipt-" + owned_name, owned_name, False
                    )
                finally:
                    owned_receipt.write_bytes(original_owned)

            for name in (
                owned_name + ".namespaced.o",
                "libcodex_hia_" + owned_name + ".a",
            ):
                path = native / name
                try:
                    path.write_bytes(inputs[path] + b"\n")
                    run("owned-changed-bytes-" + name, owned_name, False)
                finally:
                    path.write_bytes(inputs[path])
        # Bazel's build-script manifest lives in a synthetic runfiles directory.
        # The declared lock input locates the same checked source tree directly.
        relocated = base / "build-script.crf" / "m"
        relocated.mkdir(parents=True)
        declared = {
            "CODEX_HIA_TOOLCHAIN_JSON": str(fixture_hia / "toolchain.json"),
            "CARGO_MANIFEST_DIR": str(relocated),
            "OUT_DIR": str(base / "declared-out"),
        }
        run(
            "declared-source-outside-manifest-ancestors",
            mutation_module,
            True,
            declared,
        )
        staged = base / "declared-out" / f"libcodex_hia_{mutation_module}.a"
        if staged.read_bytes() != inputs[native / staged.name]:
            raise AssertionError("Declared source input changed captured archive bytes")
        run(
            "declared-source-without-cargo-manifest",
            mutation_module,
            True,
            declared,
            ("CARGO_MANIFEST_DIR",),
        )
        run(
            "unrelated-manifest-without-declared-source",
            mutation_module,
            False,
            declared,
            ("CODEX_HIA_TOOLCHAIN_JSON",),
        )
        directory_lock = base / "directory-input" / "toolchain.json"
        directory_lock.mkdir(parents=True)
        for label, lock_path in [
            ("relative", "hia/toolchain.json"),
            ("missing", str(base / "missing" / "toolchain.json")),
            ("directory", str(directory_lock)),
            ("wrong-basename", str(helper)),
        ]:
            output = base / ("rejected-declared-" + label)
            run(
                "declared-source-" + label,
                mutation_module,
                False,
                {"CODEX_HIA_TOOLCHAIN_JSON": lock_path, "OUT_DIR": str(output)},
            )
            if output.exists():
                raise AssertionError("Rejected declared source staged an archive")
        wrong_hia = base / "wrong-source" / "hia"
        wrong_hia.mkdir(parents=True)
        (wrong_hia / "toolchain.json").write_bytes(
            inputs[fixture_hia / "toolchain.json"] + b"\n"
        )
        output = base / "rejected-wrong-source"
        run(
            "declared-source-does-not-fall-back-to-valid-manifest",
            mutation_module,
            False,
            {
                "CODEX_HIA_TOOLCHAIN_JSON": str(wrong_hia / "toolchain.json"),
                "OUT_DIR": str(output),
            },
        )
        if output.exists():
            raise AssertionError("Wrong declared source staged an archive")
        source_path = fixture_hia / f"{mutation_module}.hepta"
        output = base / "rejected-declared-module"
        try:
            source_path.write_bytes(inputs[source_path] + b"\n")
            run(
                "declared-source-still-checks-current-module",
                mutation_module,
                False,
                {**declared, "OUT_DIR": str(output)},
            )
            if output.exists():
                raise AssertionError("Changed declared module staged an archive")
        finally:
            source_path.write_bytes(inputs[source_path])
        module = mutation_module
        receipt = native / receipt_name(module, owned)
        primary_paths = [
            fixture_hia / "build.py",
            helper,
            fixture_hia / "toolchain.json",
            *(fixture_hia / f"{m}.hepta" for m in modules),
            *(fixture_hia / name for name in OWNED_INPUTS if owned),
            native / "build.json",
            native / f"{module}.namespaced.o",
            native / f"libcodex_hia_{module}.a",
            *(native / "bootstrap" / f"B{i}.image.bin" for i in (1, 2, 3)),
        ]
        mutations = [("primary", path) for path in primary_paths]
        mutations += [("producer", path) for path in mutation_paths(extra, module)]
        names = Counter(path.name for _, path in mutations)
        for scope, path in mutations:
            original = path.read_bytes()
            path.write_bytes(original + b"\n")
            selected = (
                path.stem
                if path.suffix == ".hepta" and path.stem in modules
                else module
            )
            selected_modules = (selected,)
            if owned and path.parent == fixture_hia and path.name in OWNED_INPUTS:
                selected_modules = owned
            case = (
                path.name
                if names[path.name] == 1
                else f"{scope}-{path.relative_to(base).as_posix()}"
            )
            for selected in selected_modules:
                run(f"changed-bytes-{case}-{selected}", selected, False)
            path.write_bytes(original)
        for key, value in [
            ("mode", "seed-only"),
            ("symbol", "f0"),
            ("object", "../other.o"),
            ("archive", "../other.a"),
            ("revision", "0" * 40),
        ]:
            update_field(receipt, key, value)
            run(f"wrong-receipt-{key}", module, False)
            receipt.write_bytes(inputs[receipt])
        for key, value in [
            ("status", "failed"),
            ("build_mode", "seed-only"),
            ("compiler_fixed_point", False),
        ]:
            report_path = native / "build.json"
            report = json.loads(inputs[report_path])
            report[key] = value
            report_path.write_text(json.dumps(report, indent=2) + "\n")
            update_field(
                receipt, "build_report_sha256", digest(report_path.read_bytes())
            )
            run(f"invalid-build-state-{key}", module, False)
            report_path.write_bytes(inputs[report_path])
            receipt.write_bytes(inputs[receipt])
        if native_mode(json.loads(inputs[native / "build.json"])):
            producer_path = native / "native-producer/producer-receipt.json"
            report_path = native / "build.json"
            for key, value in [
                ("schema", "codex.hia.native-source-producer.v1"),
                ("status", "failed"),
                ("returncode", 18),
                ("seals", 0),
                ("budget_cpu_seconds", 11),
                ("runtime_python", True),
                ("compiler_sha256", "0" * 64),
            ]:
                producer = json.loads(inputs[producer_path])
                producer[key] = value
                producer_path.write_text(json.dumps(producer, indent=2) + "\n")
                build = json.loads(inputs[report_path])
                build["native_producer_receipt_sha256"] = digest(
                    producer_path.read_bytes()
                )
                report_path.write_text(json.dumps(build, indent=2) + "\n")
                update_field(
                    receipt, "build_report_sha256", digest(report_path.read_bytes())
                )
                run("rehashed-producer-" + key, module, False)
                for path in (producer_path, report_path, receipt):
                    path.write_bytes(inputs[path])
        if archive_selected(json.loads(inputs[native / "build.json"])):
            rejected_archive_cases(
                native, module, lambda label: run(label, module, False)
            )
        if naming_selected(json.loads(inputs[native / "build.json"])):
            rejected_naming_cases(
                native, module, lambda label: run(label, module, False)
            )
        if shared_selected(json.loads(inputs[native / "build.json"])):
            rejected_shared_cases(
                native, module, lambda label: run(label, module, False)
            )
        if layout_selected(json.loads(inputs[native / "build.json"])):
            run("source-layout-unchanged", module, True)
            rejected_layout_cases(
                native, module, lambda label: run(label, module, False)
            )
        if receipt_selected(json.loads(inputs[native / "build.json"])):
            run("native-receipt-unchanged", module, True)
            rejected_receipt_cases(
                native, module, lambda label: run(label, module, False)
            )
        for raw in [
            inputs[receipt] + b"extra=value\n",
            inputs[receipt].replace(b"\n", b"\r\n"),
            inputs[receipt].replace(
                b"module=" + module.encode(), b"other=" + module.encode()
            ),
        ]:
            receipt.write_bytes(raw)
            run(f"noncanonical-receipt-{len(observed)}", module, False)
        receipt.write_bytes(inputs[receipt])
        run("missing-libdir", module, False, remove=("CODEX_HIA_NATIVE_LIB_DIR",))
        for key, value in [
            ("CARGO_CFG_TARGET_OS", "windows"),
            ("CARGO_CFG_TARGET_ARCH", "aarch64"),
            ("CARGO_CFG_TARGET_ENV", "musl"),
            ("CARGO_CFG_TARGET_POINTER_WIDTH", "32"),
        ]:
            run(f"unsupported-{key}", module, False, {key: value})
        obj_path = native / f"{module}.namespaced.o"
        archive_path = native / f"libcodex_hia_{module}.a"
        original_object = inputs[obj_path]
        shoff = struct.unpack_from("<Q", original_object, 40)[0]
        shnum = struct.unpack_from("<H", original_object, 60)[0]
        entries = []
        for index in range(shnum):
            section = struct.unpack_from(
                "<IIQQQQIIQQ", original_object, shoff + index * 64
            )
            if section[1] == 2:
                entries.extend(range(section[4], section[4] + section[5], 24))
        public = next(
            at
            for at in entries
            if original_object[at + 4] >> 4 == 1
            and (
                module not in owned
                or struct.unpack_from("<H", original_object, at + 6)[0] != 0
            )
        )
        for label, offset, changed in [
            ("weak-symbol", public + 4, b"\x22"),
            ("undefined-symbol", public + 6, b"\0\0"),
        ]:
            altered = bytearray(original_object)
            altered[offset : offset + len(changed)] = changed
            obj_path.write_bytes(altered)
            archive_path.write_bytes(
                inputs[archive_path].replace(original_object, altered)
            )
            update_field(receipt, "object_sha256", digest(altered))
            update_field(receipt, "archive_sha256", digest(archive_path.read_bytes()))
            run(f"reject-rehashed-{label}", module, False)
            obj_path.write_bytes(original_object)
            archive_path.write_bytes(inputs[archive_path])
            receipt.write_bytes(inputs[receipt])
        specification = importlib.util.spec_from_file_location(
            "codex_hia_builder", ROOT / "build.py"
        )
        builder = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(builder)
        if builder.archive_member(inputs[archive_path]) != original_object:
            raise AssertionError(
                "Python archive inspection disagrees with built member"
            )
        raw = inputs[archive_path]
        at = 8
        while raw[at : at + 16].rstrip() != b"hia.o/":
            length = int(raw[at + 48 : at + 58])
            at += 60 + length + length % 2
        duplicate = raw + raw[at:]
        archive_path.write_bytes(duplicate)
        update_field(receipt, "archive_sha256", digest(duplicate))
        run("duplicate-rehashed-archive-member", module, False)
        try:
            builder.archive_member(duplicate)
        except ValueError:
            observed.append("python-duplicate-archive-rejected")
        else:
            raise AssertionError("Python archive inspector accepted a duplicate member")
    result = {
        "schema": "codex.hia.build-receipt-test.v1",
        "status": "passed",
        "checks": len(observed),
        "cases": observed,
        "mutation_module": mutation_module,
        "helper_sha256": digest((ROOT / "cargo_build.rs").read_bytes()),
        "build_report_sha256": digest((artifacts / "build.json").read_bytes()),
        "owned_modules": list(owned),
        "owned_helper_sha256": {
            name: digest((ROOT / name).read_bytes()) for name in OWNED_INPUTS if owned
        },
        "whole_codex_rewritten": False,
    }
    if args.report:
        args.report.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
