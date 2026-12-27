#!/usr/bin/env python3
"""One regression: replace weights and ELF after snapshots, before consumption."""
import argparse
import errno
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

if __package__:
    from . import native_selector as adapter
else:
    import native_selector as adapter


def qualify(bundle, output):
    bundle = Path(bundle).resolve()
    expected_elf = (bundle / "artifacts/selector.so").read_bytes()
    reads, checks = [], {}
    with tempfile.TemporaryDirectory(prefix="hcsn-h3-snapshot-") as temporary:
        root = Path(temporary)
        (root / "artifacts").mkdir()
        for name in ("binding.json", "selector.hiaasm", "weights.json", "artifacts/selector.so"):
            shutil.copyfile(bundle / name, root / name)
        original_read, original_load = adapter.read_snapshot, adapter.ctypes.CDLL

        def read_then_replace(path, limit):
            content = original_read(path, limit)
            reads.append({"name": str(Path(path).relative_to(root)), "limit": limit})
            if len(reads) == 4:
                weights = json.loads((root / "weights.json").read_bytes())
                weights["actions"] = ["REPLACED_HOLD", "REPLACED_EMIT"]
                (root / "weights.json").write_text(json.dumps(weights))
                (root / "artifacts/selector.so").write_bytes(b"replaced; not an ELF")
            return content

        def inspect_sealed_load(path):
            assert path.startswith("/proc/self/fd/")
            descriptor = int(path.rsplit("/", 1)[1])
            actual = adapter.fcntl.fcntl(descriptor, adapter.F_GET_SEALS)
            assert actual & adapter.MEMFD_SEALS == adapter.MEMFD_SEALS
            assert os.pread(descriptor, len(expected_elf) + 1, 0) == expected_elf
            try:
                os.pwrite(descriptor, b"X", 0)
            except OSError as error:
                assert error.errno == errno.EPERM
                checks["sealed_fd_write_rejected_errno"] = error.errno
            else:
                raise AssertionError("verified ELF fd accepted a write")
            checks["verified_snapshot_loaded"] = True
            checks["required_seals_present"] = True
            return original_load(path)

        with patch.object(adapter, "read_snapshot", read_then_replace), \
                patch.object(adapter.ctypes, "CDLL", inspect_sealed_load):
            selector = adapter.NativeH3Selector(root)
            result = selector.select_quantized(899875193)
        assert len(reads) == 4 and len({row["name"] for row in reads}) == 4
        assert result["packed_native_result"] == 1246628767629
        assert result["policy_index"] == 13 and result["action"] == "hold"
        assert json.loads((root / "weights.json").read_bytes())["actions"][0] == "REPLACED_HOLD"
        assert (root / "artifacts/selector.so").read_bytes() == b"replaced; not an ELF"
    report = {"schema": "hcsn.hia.native-loader-snapshot-regression.v1",
        "passed": True, "cases": 1, "native_calls": 1,
        "mutation_point": "after final file snapshot and before weights parse / native ELF load",
        "each_artifact_read_once": True, "reads": reads, **checks,
        "mutable_path_replacement_ignored": True,
        "native_result": result,
        "adapter_sha256": hashlib.sha256(Path(adapter.__file__).read_bytes()).hexdigest(),
        "native_elf_sha256": hashlib.sha256(expected_elf).hexdigest(),
        "scope": "integrity and read/use consistency; not an authorization or sandbox claim"}
    Path(output).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    qualify(arguments.bundle, arguments.output)
