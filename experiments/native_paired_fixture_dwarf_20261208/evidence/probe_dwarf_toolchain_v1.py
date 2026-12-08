"""Read actual compiler/linker capabilities; compile and execute no fixture."""

import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import traceback


BASE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-audit-20261208-456586")
WORK = BASE / "native-paired-minimal-fixture-v1"
REPO = WORK / "repo"
OUTPUT = WORK / "dwarf-linker-capabilities-v1"
FIXTURE = WORK / "response-serialize-v2-format/prior-v1-binaries/hepta-supervisor-paired-fixture"


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def run(name, argv):
    process = subprocess.run(argv, cwd=REPO / "codex-rs", capture_output=True, timeout=20)
    (OUTPUT / f"{name}.stdout.log").write_bytes(process.stdout)
    (OUTPUT / f"{name}.stderr.log").write_bytes(process.stderr)
    return {"argv": argv, "exit_code": process.returncode,
            "stdout_sha256": sha(OUTPUT / f"{name}.stdout.log"),
            "stderr_sha256": sha(OUTPUT / f"{name}.stderr.log")}, process.stdout.decode()


def main():
    OUTPUT.mkdir(exist_ok=False)
    result = {"schema": "hepta.actual-fixture-linker-capabilities.v1", "commands": [],
              "native_compiles": 0, "native_test_bodies": 0, "neural_requests": 0,
              "compression_execution_not_yet_qualified": True}
    try:
        result["original_fixture_sha256"] = sha(FIXTURE)
        assert result["original_fixture_sha256"] == "eef4af224b92cac59ac38cb128b532eb333f1ce5035dd175a8e108bf1f270931"
        with FIXTURE.open("rb") as stream:
            header = stream.read(64)
            assert header[:6] == b"\x7fELF\x02\x01"
            values = struct.unpack("<16sHHIQQQIHHHHHH", header)
            offset, stride, count, string_index = values[6], values[11], values[12], values[13]
            assert stride == 64
            stream.seek(offset)
            sections = [struct.unpack("<IIQQQQIIQQ", stream.read(64)) for _ in range(count)]
            names_section = sections[string_index]
            stream.seek(names_section[4])
            names = stream.read(names_section[5])
            rows = []
            for section in sections:
                start = section[0]
                name = names[start:names.find(b"\0", start)].decode()
                rows.append({"name": name, "flags": section[2], "bytes": section[5]})
                if name == ".comment":
                    stream.seek(section[4])
                    comment = stream.read(section[5])
                    (OUTPUT / "ORIGINAL_COMMENT.bin").write_bytes(comment)
                    result["original_comment"] = comment.decode().split("\0")
            result["original_sections"] = rows
        row, version = run("RUSTC_VERSION", ["/home/qian-qi/.cargo/bin/rustc", "-vV"])
        result["commands"].append(row)
        assert row["exit_code"] == 0
        host = next(line.partition(": ")[2] for line in version.splitlines() if line.startswith("host: "))
        row, sysroot = run("RUSTC_SYSROOT", ["/home/qian-qi/.cargo/bin/rustc", "--print", "sysroot"])
        result["commands"].append(row)
        assert row["exit_code"] == 0
        linker = Path(sysroot.strip()) / "lib/rustlib" / host / "bin/rust-lld"
        assert linker.is_file()
        result["rust_lld_path"] = str(linker)
        result["rust_lld_sha256"] = sha(linker)
        row, linker_version = run("LLD_VERSION", [str(linker), "-flavor", "gnu", "--version"])
        result["commands"].append(row)
        assert row["exit_code"] == 0
        result["linker_version"] = linker_version.strip()
        row, help_text = run("LLD_HELP", [str(linker), "-flavor", "gnu", "--help"])
        result["commands"].append(row)
        assert row["exit_code"] == 0
        result["compression_option_lines"] = [line for line in help_text.splitlines() if "compress-debug-sections" in line or "zlib" in line]
        assert result["compression_option_lines"]
        result["same_linker_version_as_original_ELF"] = any(result["linker_version"] in line for line in result["original_comment"])
        assert result["same_linker_version_as_original_ELF"]
        result["status"] = "actual_linker_advertises_compression_option_execution_pending"
    except BaseException as error:
        result.update(status="failed", error=repr(error), traceback=traceback.format_exc())
    result["files"] = {path.name: {"bytes": path.stat().st_size, "sha256": sha(path)} for path in OUTPUT.iterdir() if path.is_file()}
    destination = OUTPUT / "RESULTS.json"
    destination.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"receipt": str(destination), "sha256": sha(destination), "status": result["status"], "linker": result.get("linker_version"), "options": result.get("compression_option_lines"), "error": result.get("error")}), flush=True)
    return 0 if result["status"] != "failed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
