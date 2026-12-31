"""Independent GNU ar oracle, borrowed-buffer guards and malformed ELF controls.

GNU ar/objcopy occur only in this validation program. The production bridge
archive_stage.py contains no subprocess call and never invokes either tool.
"""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile

from archive_stage import ArchiveEmitter, ARCHIVE_LIMIT, INVALID, SHORT, OBJECT_LIMIT, sha


def packet(objects, profile=None):
    profile = len(objects) if profile is None else profile
    first = objects[0] if objects else b""
    second = objects[1] if len(objects) > 1 else b""
    return struct.pack("<QQQQ", 1, profile, len(first), len(second)) + first + second


def replace(raw, offset, fmt, value):
    result = bytearray(raw)
    struct.pack_into(fmt, result, offset, value)
    return bytes(result)


def section_table(raw):
    offset = struct.unpack_from("<Q", raw, 40)[0]
    count = struct.unpack_from("<H", raw, 60)[0]
    return offset, [struct.unpack_from("<IIQQQQIIQQ", raw, offset + 64 * i) for i in range(count)]


class Validation:
    def __init__(self, emitter, output):
        self.emitter, self.output = emitter, output
        self.cases, self.commands = [], []
        self.oracle_index = 0

    def command(self, argv, cwd=None):
        result = subprocess.run(list(map(str, argv)), cwd=cwd, capture_output=True, timeout=60)
        self.commands.append({"argv": list(map(str, argv)), "returncode": result.returncode,
                              "stdout_sha256": sha(result.stdout), "stderr": result.stderr.decode(errors="replace")})
        if result.returncode:
            raise AssertionError(self.commands[-1])
        return result.stdout

    def call(self, label, wire, capacity, expected, workspace_length=0):
        guard = 32
        source_bytes = b"\x91" * guard + wire + b"\x92" * guard
        source = ctypes.create_string_buffer(source_bytes, len(source_bytes))
        output_bytes = b"\xD3" * guard + b"\xA5" * capacity + b"\xD4" * guard
        output = ctypes.create_string_buffer(output_bytes, len(output_bytes))
        work_bytes = b"\xE7" * (guard * 2 + workspace_length)
        workspace = ctypes.create_string_buffer(work_bytes, len(work_bytes))
        written = self.emitter.function(
            ctypes.byref(source, guard), len(wire), ctypes.byref(output, guard), capacity,
            ctypes.byref(workspace, guard), workspace_length)
        assert source.raw == source_bytes, (label, "source/canary changed")
        assert workspace.raw == work_bytes, (label, "workspace/canary changed")
        if isinstance(expected, bytes):
            assert written == len(expected), (label, "length", written, len(expected))
            assert output.raw == b"\xD3" * guard + expected + b"\xA5" * (capacity - written) + b"\xD4" * guard, (label, "output or guard differs")
        else:
            assert written == expected, (label, "status", hex(written), hex(expected))
            assert output.raw == output_bytes, (label, "failure modified output")
        self.cases.append({"case": label, "input_sha256": sha(wire), "input_bytes": len(wire),
                           "output_capacity": capacity, "returned": written,
                           "expectation": "exact oracle bytes" if isinstance(expected, bytes) else hex(expected),
                           "all_guards_unchanged": True})
        return written

    def oracle(self, objects, label):
        self.oracle_index += 1
        folder = self.output / "oracle" / (str(self.oracle_index).zfill(3) + "-" + label)
        folder.mkdir(parents=True)
        names = ["hia.o"] if len(objects) == 1 else ["adapter.o", "policy.o"]
        for i, (name, raw) in enumerate(zip(names, objects)):
            path = folder / name
            path.write_bytes(raw)
            os.chmod(path, 0o600 if i else 0o755)
            os.utime(path, (123456789 + i, 987654321 + i))
        archive = folder / "oracle.a"
        self.command(["/usr/bin/ar", "crsD", archive, *[folder / name for name in names]])
        return archive.read_bytes()

    def positive(self, label, objects):
        expected = self.oracle(objects, label)
        wire = packet(objects)
        self.call(label + "/exact", wire, len(expected), expected)
        self.call(label + "/slack", wire, len(expected) + 17, expected)
        self.call(label + "/one-short", wire, len(expected) - 1, SHORT)
        return expected

    def reject(self, label, objects=None, wire=None, workspace_length=0):
        self.call(label, packet(objects) if wire is None else wire, 257, INVALID, workspace_length)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-build", type=Path, required=True)
    parser.add_argument("--kernel-build-sha256", required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    emitter = ArchiveEmitter(args.kernel_build, args.kernel_build_sha256)
    v = Validation(emitter, args.output)
    reference = args.reference.resolve(strict=True)
    build_raw = (reference / "build.json").read_bytes()
    build = json.loads(build_raw)
    actual_archives = []
    try:
        emitted = args.output / "archives"
        emitted.mkdir()
        platforms = build["platform_components"]
        assert set(platforms) in ({"fd_transfer"}, {"fd_transfer", "fd_sync"})
        for name in [*build["modules"], *platforms]:
            objects = [(reference / (name + ".namespaced.o")).read_bytes()]
            if name in platforms:
                objects.insert(0, (reference / (name + ".adapter.o")).read_bytes())
            expected = v.positive("locked-" + name, objects)
            old = (reference / ("libcodex_hia_" + name + ".a")).read_bytes()
            assert expected == old, (name, "fresh GNU ar differs from frozen archive")
            actual = emitter.archive(objects, "fd" if len(objects) == 2 else "pure")
            assert actual == expected, (name, "production framing differs")
            (emitted / ("libcodex_hia_" + name + ".a")).write_bytes(actual)
            actual_archives.append({"module": name, "sha256": sha(actual), "bytes": len(actual)})
        print("locked inventory byte equality", len(actual_archives), flush=True)

        pure = (reference / "token_budget.namespaced.o").read_bytes()
        adapter = (reference / "fd_transfer.adapter.o").read_bytes()
        policy = (reference / "fd_transfer.namespaced.o").read_bytes()

        # Independent objcopy fixtures exercise only the two closed archive shapes.
        # Their machine code is opaque; actual sync syscall behavior has its own gate.
        pair_dir = args.output / "paired-symbols"
        pair_dir.mkdir()
        def renamed(label, original, replacements):
            source = pair_dir / (label + ".in.o")
            target = pair_dir / (label + ".o")
            source.write_bytes(original)
            v.command(["/usr/bin/objcopy", *["--redefine-sym=" + a + "=" + b
                      for a, b in replacements], source, target])
            return target.read_bytes()
        transfer = "codex_hia_fd_transfer"
        sync = "codex_hia_fd_sync"
        suffix = "_policy_v1"
        sync_adapter = renamed("sync-adapter", adapter, [(transfer, sync),
                               (transfer + suffix, sync + suffix)])
        sync_policy = renamed("sync-policy", policy, [(transfer + suffix, sync + suffix)])
        v.positive("fd-sync/closed-pair", [sync_adapter, sync_policy])
        v.reject("fd-sync/cross-members-transfer-sync", [adapter, sync_policy])
        v.reject("fd-sync/cross-members-sync-transfer", [sync_adapter, policy])
        wrong_export = renamed("mixed-adapter-export", adapter, [(transfer, sync)])
        wrong_import = renamed("mixed-adapter-import", adapter,
                               [(transfer + suffix, sync + suffix)])
        v.reject("fd-sync/cross-import-transfer", [wrong_export, sync_policy])
        v.reject("fd-sync/cross-import-sync", [wrong_import, policy])
        for label, original, name, index in [
            ("adapter", sync_adapter, sync, 0),
            ("import", sync_adapter, sync + suffix, 0),
            ("policy", sync_policy, sync + suffix, 1),
        ]:
            _, rows = section_table(original)
            strings = rows[7 if index == 0 else 4]
            start = original.index(name.encode() + b"\0", strings[4],
                                   strings[4] + strings[5])
            for offset, char in enumerate(name.encode()):
                changed = replace(original, start + offset, "<B", ord("z") if char != ord("z") else ord("y"))
                objects = [sync_adapter, sync_policy]
                objects[index] = changed
                v.reject("fd-sync/" + label + "-byte-" + str(offset), objects)
        v.call("pure/zero-output", packet([pure]), 0, SHORT)
        v.call("fd/zero-output", packet([adapter, policy]), 0, SHORT)
        v.reject("nonempty-workspace", [pure], workspace_length=1)
        for i in range(32):
            v.reject("packet/header-cut-" + str(i), wire=packet([pure])[:i])
        for field, values in [(0, [0, 2, (1 << 64) - 1]), (8, [0, 3, (1 << 64) - 1]),
                              (16, [0, 63, len(pure) - 1, len(pure) + 1, OBJECT_LIMIT + 1, (1 << 64) - 1]),
                              (24, [1, (1 << 64) - 1])]:
            for value in values:
                v.reject("packet/word-" + str(field) + "-" + str(value),
                         wire=replace(packet([pure]), field, "<Q", value))
        v.reject("packet/trailing-byte", wire=packet([pure]) + b"\0")
        v.reject("packet/over-maximum", wire=b"\0" * (2 * OBJECT_LIMIT + 33))
        v.reject("object/under-header", [pure[:63]])
        v.reject("object/over-member-limit", [pure + b"\0" * (OBJECT_LIMIT + 1 - len(pure))])
        v.reject("fd/reversed-members", [policy, adapter])
        v.reject("fd/pure-as-adapter", [pure, policy])
        v.reject("fd/wrong-policy-name", [adapter, pure])

        for n in range(64, len(pure)):
            v.reject("pure/truncation-" + str(n), [pure[:n]])
        for n in range(64, len(adapter)):
            v.reject("fd/adapter-truncation-" + str(n), [adapter[:n], policy])
        policy_sh, policy_sections = section_table(policy)
        policy_cuts = {64, 65, len(policy) - 1, policy_sh - 1, policy_sh}
        for row in policy_sections:
            for position in [row[4] - 1, row[4], row[4] + row[5] - 1, row[4] + row[5]]:
                if 64 <= position < len(policy):
                    policy_cuts.add(position)
        for n in sorted(policy_cuts):
            v.reject("fd/policy-truncation-" + str(n), [adapter, policy[:n]])
        print("bounded truncation controls", len(v.cases), flush=True)

        def mutate(label, original, slot, offset, fmt, values):
            for value in values:
                objects = [original] if slot == "pure" else [adapter, policy]
                objects[0 if slot in ("pure", "adapter") else 1] = replace(original, offset, fmt, value)
                v.reject(label + "-" + str(value), objects)

        for label, original, slot in [("pure", pure, "pure"), ("adapter", adapter, "adapter"), ("policy", policy, "policy")]:
            for offset, fmt, values in [
                (0, "<I", [0, 0x464C4500]), (4, "<B", [0, 1]), (5, "<B", [0, 2]),
                (6, "<B", [0, 2]), (8, "<Q", [1]), (16, "<H", [0, 2, 3]),
                (18, "<H", [0, 183]), (20, "<I", [0, 2]), (24, "<Q", [1]),
                (32, "<Q", [64]), (40, "<Q", [0, 63, len(original), (1 << 64) - 1]),
                (48, "<I", [1]), (52, "<H", [0, 63, 65]), (54, "<H", [56]),
                (56, "<H", [1]), (58, "<H", [0, 63, 65]), (60, "<H", [0, 5, 7, 65535]),
                (62, "<H", [0, 65535]),
            ]:
                mutate(label + "/elf-" + str(offset), original, slot, offset, fmt, values)
            sh, rows = section_table(original)
            for i, row in enumerate(rows):
                for offset in [24, 32]:
                    mutate(label + "/section-" + str(i) + "-extent-" + str(offset),
                           original, slot, sh + i * 64 + offset, "<Q", [len(original) + 1, (1 << 64) - 1])
                mutate(label + "/section-" + str(i) + "-type", original, slot,
                       sh + i * 64 + 4, "<I", [2 if row[1] != 2 else 11])
                mutate(label + "/section-" + str(i) + "-name", original, slot,
                       sh + i * 64, "<I", [0xFFFFFFFF])
            for offset in [8, 16, 40, 48, 56]:
                mutate(label + "/null-section-" + str(offset), original, slot, sh + offset, "<Q", [1])
            symidx, stridx, defidx = (6, 7, 1) if slot == "adapter" else (3, 4, 2)
            sym, strings = rows[symidx], rows[stridx]
            for offset, fmt, values in [
                (32, "<Q", [48, 96]), (40, "<I", [0, symidx]), (44, "<I", [0, 3]),
                (56, "<Q", [0, 8, 23, 25]),
            ]:
                mutate(label + "/symtab-" + str(offset), original, slot, sh + symidx * 64 + offset, fmt, values)
            for offset in [0, 8, 16]:
                mutate(label + "/null-symbol-" + str(offset), original, slot, sym[4] + offset, "<Q", [1])
            defined = sym[4] + defidx * 24
            for offset, fmt, values in [
                (0, "<I", [0, strings[5], 0xFFFFFFFF]), (4, "<B", [0, 16, 17, 34]),
                (5, "<B", [1, 2, 3]), (6, "<H", [0, 2, 0xFFFF]),
                (8, "<Q", [rows[1][5] + 1, (1 << 64) - 1]),
                (16, "<Q", [rows[1][5] + 1, (1 << 64) - 1]),
            ]:
                mutate(label + "/defined-" + str(offset), original, slot, defined + offset, fmt, values)
            nameoff = struct.unpack_from("<I", original, defined)[0]
            absolute = strings[4] + nameoff
            mutate(label + "/bad-name-prefix", original, slot, absolute, "<B", [ord("C"), 0])
            tail = bytearray(original)
            tail[absolute:strings[4] + strings[5]] = b"x" * (strings[4] + strings[5] - absolute)
            objects = [bytes(tail)] if slot == "pure" else [bytes(tail), policy] if slot == "adapter" else [adapter, bytes(tail)]
            v.reject(label + "/unterminated-name", objects)
            mutate(label + "/string-zero", original, slot, strings[4], "<B", [1])
            mutate(label + "/section-names-size", original, slot, sh + (len(rows) - 1) * 64 + 32, "<Q", [0, rows[-1][5] - 1])
            mutate(label + "/section-names-content", original, slot, rows[-1][4] + 1, "<B", [ord("X")])
            if slot == "adapter":
                for offset, fmt, values in [(0, "<I", [0, strings[5]]), (4, "<B", [0, 18]), (5, "<B", [0, 3]),
                                            (6, "<H", [1]), (8, "<Q", [1]), (16, "<Q", [1])]:
                    mutate(label + "/import-" + str(offset), original, slot, sym[4] + 48 + offset, fmt, values)
            else:
                for offset in [0, 8, 16]:
                    mutate(label + "/local-symbol-" + str(offset), original, slot, sym[4] + 24 + offset, "<Q", [1])

        for i in [1, 2, 3, 7, 8, 15]:
            v.positive("opaque-tail-" + str(i), [pure + bytes(range(i))])
        v.positive("fd-odd-members", [adapter + b"A", policy + b"B"])
        v.positive("pure-maximum", [pure + b"\x7B" * (OBJECT_LIMIT - len(pure))])
        v.positive("fd-maximum", [adapter + b"\x7D" * (OBJECT_LIMIT - len(adapter)),
                                  policy + b"\x7E" * (OBJECT_LIMIT - len(policy))])
        rename_dir = args.output / "symbol-boundaries"
        rename_dir.mkdir()
        for name, accepted in [
            ("codex_hia_a", True), ("codex_hia_" + "a" * 117, True),
            ("codex_hia_" + "a" * 118, False), ("codex_hia_", False),
            ("codex_hia_Upper", False), ("codex_hia_a.b", False),
        ]:
            target = rename_dir / (str(len(name)) + ("-yes" if accepted else "-no") + "-" + sha(name.encode())[:8] + ".o")
            v.command(["/usr/bin/objcopy", "--redefine-sym=codex_hia_token_budget=" + name,
                       reference / "token_budget.namespaced.o", target])
            if accepted:
                v.positive("symbol-length-" + str(len(name)), [target.read_bytes()])
            else:
                v.reject("symbol-rejected-" + name, [target.read_bytes()])
        print("structural, name and maximum-size controls", len(v.cases), flush=True)
        report = {
            "schema": "codex.hia.experimental-archive-validation.v1", "status": "passed",
            "kernel_build_sha256": args.kernel_build_sha256,
            "kernel_library_sha256": emitter.library_sha256,
            "kernel_source_sha256": emitter.source_sha256,
            "reference_build_sha256": sha(build_raw),
            "test_source_sha256": sha(Path(__file__).read_bytes()),
            "reference_scope": "existing qualified object bytes; no new full bootstrap claimed",
            "ar_version": v.command(["/usr/bin/ar", "--version"]).decode(),
            "ar_sha256": sha(Path("/usr/bin/ar").read_bytes()),
            "objcopy_sha256": sha(Path("/usr/bin/objcopy").read_bytes()),
            "locked_archives": actual_archives, "ffi_calls": len(v.cases),
            "fresh_gnu_ar_comparisons": v.oracle_index,
            "cases": v.cases, "oracle_commands": v.commands,
            "claim": "bounded HIA archive emission; Python framing/loader/receipts and GNU ld remain",
        }
        (args.output / "validation.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        print(json.dumps({"status": "passed", "locked_archives": len(actual_archives),
                          "ffi_calls": len(v.cases), "gnu_ar_comparisons": v.oracle_index}), flush=True)
    finally:
        emitter.close()


if __name__ == "__main__":
    main()
