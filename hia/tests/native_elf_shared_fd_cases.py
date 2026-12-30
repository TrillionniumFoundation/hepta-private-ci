"""Exercise selected FD linkage with real GNU oracles and unsupported-input refusals."""
import struct
import subprocess

from native_elf_shared_admission import require, sha
from native_elf_shared_backend import CAPACITY


def run_fd_cases(artifacts, output, runtime, image, selected, ld_path, fixtures, report):
    directory = output / "fd-profile"
    directory.mkdir()
    image_sha = selected["kernel_image_sha256"]
    flags = ["-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
             "-z", "relro", "-z", "now", "--build-id=none", "--hash-style=both"]

    def positive(label, profile, policy, adapter=None, expected_product=None, windows=None):
        expected = directory / (label + "-expected.so")
        command = [str(ld_path), *flags, *(["-Bsymbolic", str(adapter)] if adapter else []),
                   str(policy), "-o", str(expected)]
        result = subprocess.run(command, capture_output=True, timeout=60)
        require(result.returncode == 0, "FD independent GNU reference failed")
        driver, data = runtime.invoke(image, image_sha, policy, directory / (label + "-call"),
                                      fd_profile=profile, fd_adapter=adapter)
        require(data == expected.read_bytes(), "FD complete native ELF differs from GNU reference")
        if expected_product is not None:
            require(data == expected_product.read_bytes(), "FD selected production output differs from replay")
        if windows is not None:
            require(driver["chunks"] == windows, "FD bounded operation window count differs")
        report["positive_operations"] += 1
        report["native_calls"] += driver["chunks"]
        report["cases"].append({"name": label, "profile": profile, "output_bytes": len(data),
                                "output_sha256": sha(data), "chunks": driver["chunks"],
                                "invocation_sha256": driver["invocation_sha256"],
                                "oracle_command": command, "whole_file_equal": True})

    def refused(label, profile, policy, adapter=None):
        call = directory / (label + "-call")
        try:
            runtime.invoke(image, image_sha, policy, call, fd_profile=profile, fd_adapter=adapter)
        except RuntimeError as error:
            require("native stream refused or returned invalid status" in str(error), "wrong FD refusal")
        else:
            raise RuntimeError("FD HIA linker accepted unsupported input: " + label)
        require((call / "output.partial.bin").read_bytes() == b"" and
                not (call / "invocation.json").exists(), "FD refusal published complete or partial ELF")
        report["refused_operations"] += 1
        report["native_calls"] += 1
        report["cases"].append({"name": label, "profile": profile, "complete_output_returned": False,
                                "failed_driver_sha256": sha((call / "driver.json").read_bytes())})

    for profile, name in ((1, "fd_transfer"), (2, "fd_sync")):
        original = artifacts / (name + ".o")
        policy = artifacts / (name + ".namespaced.o")
        adapter = artifacts / (name + ".adapter.o")
        positive(name + "-raw", profile, original, expected_product=artifacts / (name + ".so"))
        positive(name + "-named", profile, policy, adapter,
                 expected_product=artifacts / ("libcodex_hia_" + name + ".so"))
        data = adapter.read_bytes()
        table = struct.unpack_from("<Q", data, 40)[0]
        rows = [struct.unpack_from("<IIQQQQIIQQ", data, table + 64 * i) for i in range(9)]
        relocation, symbols, strings = rows[2][4], rows[6][4], rows[7][4]
        call = struct.unpack_from("<Q", data, relocation)[0]
        controls = [
            ("relocation-outside", relocation, "<Q", rows[1][5]),
            ("relocation-overflow", relocation, "<Q", (1 << 64) - 1),
            ("unsupported-relocation", relocation + 8, "<Q", (2 << 32) | 1),
            ("unknown-symbol", relocation + 8, "<Q", (3 << 32) | 4),
            ("wrong-addend", relocation + 16, "<Q", 0),
            ("visible-import", symbols + 53, "<B", 0),
            ("duplicate-export", symbols + 48, "<Q", 1 + (18 << 32) + (1 << 48)),
            ("duplicate-symbol-name", symbols + 48, "<I", 1),
            ("extra-export", table + 6 * 64 + 32, "<Q", 96),
            ("unresolved-import-name", strings + rows[7][5] - 2, "<B", ord("x")),
            ("nonempty-data", table + 3 * 64 + 32, "<Q", 1),
            ("unsupported-section", table + 3 * 64 + 4, "<I", 7),
            ("text-extent-overflow", table + 64 + 32, "<Q", (1 << 64) - 1),
            ("text-offset-overflow", table + 64 + 24, "<Q", (1 << 64) - 32),
            ("wrong-call-opcode", rows[1][4] + call - 1, "<B", 0x90),
        ]
        for label, offset, fmt, value in controls:
            changed = bytearray(data)
            struct.pack_into(fmt, changed, offset, value)
            source = directory / (name + "-" + label + ".o")
            source.write_bytes(changed)
            refused(name + "-" + label, profile, policy, source)
        refused(name + "-missing-adapter", profile, policy)
        changed = bytearray(policy.read_bytes())
        at = changed.index(b"codex_hia_") + 10
        changed[at] = ord("x")
        source = directory / (name + "-mismatched-policy.o")
        source.write_bytes(changed)
        refused(name + "-mismatched-policy", profile, source, adapter)
        table = struct.unpack_from("<Q", changed, 40)[0]
        symbol_table = struct.unpack_from("<Q", changed, table + 3 * 64 + 24)[0]
        changed = bytearray(policy.read_bytes())
        struct.pack_into("<H", changed, symbol_table + 54, 0)
        source = directory / (name + "-undefined-policy.o")
        source.write_bytes(changed)
        refused(name + "-undefined-policy", profile, source, adapter)

    # Real maximum object and packet extents exercise the immutable input tail
    # and both output windows in one original-budget process. Only input ET_REL
    # fixtures are authored here; all expected ET_DYN bytes come from GNU ld.
    raw = directory / "maximum-raw.o"
    raw.write_bytes(fixtures.source_object(b"\x31\xc0" + b"\x90" * (CAPACITY - 579) + b"\xc3", 1))
    require(raw.stat().st_size == CAPACITY, "FD maximum raw fixture extent differs")
    positive("fd-maximum-raw", 1, raw, windows=2)
    adapter = artifacts / "fd_transfer.adapter.o"
    text_size = CAPACITY + 1024 - 32 - adapter.stat().st_size - 608
    raw_named = directory / "maximum-to-name.o"
    raw_named.write_bytes(fixtures.source_object(b"\x31\xc0" + b"\x90" * (text_size - 3) + b"\xc3", 1))
    named = directory / "maximum-named.o"
    command = ["/usr/bin/objcopy", "--redefine-sym=f0=codex_hia_fd_transfer_policy_v1", str(raw_named), str(named)]
    result = subprocess.run(command, capture_output=True, timeout=60)
    require(result.returncode == 0 and 32 + adapter.stat().st_size + named.stat().st_size == CAPACITY + 1024,
            "FD maximum named packet fixture extent differs")
    positive("fd-maximum-named", 1, named, adapter, windows=2)
