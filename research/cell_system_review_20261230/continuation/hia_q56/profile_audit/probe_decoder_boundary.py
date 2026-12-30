"""Observe the pinned installed decoder; never load the candidate ELF as code."""

from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import struct
import subprocess
import sys


DECODER_SHA = "dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9"
ELF_SHAS = {
    "mul": "26af682c2eb48bf77f183dece26dc5e5e2408ba244ae55d0077cae443d4c2dbd",
    "ready": "30191cb35f0fcfb24d32abdbf9f1a1eb2df21a0ac37752c7f7b7782cc057867f",
    "boundary": "1ba7f7cfbd791112104fdb32dba8741fe328ef97cd111eb30d8afade2e6e78ea",
}


def text_section(data: bytes) -> tuple[int, bytes]:
    if data[:6] != b"\x7fELF\x02\x01":
        raise ValueError("expected little-endian ELF64")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    offset, width, count, strings_index = header[6], header[11], header[12], header[13]
    if width != 64 or not 0 < strings_index < count:
        raise ValueError("unexpected ELF section table")
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, offset + i * width) for i in range(count)]
    strings = sections[strings_index]
    names = data[strings[4]:strings[4] + strings[5]]
    for section in sections:
        name = names[section[0]:].split(b"\0", 1)[0]
        if name == b".text":
            body = data[section[4]:section[4] + section[5]]
            if len(body) != section[5]:
                raise ValueError("truncated text")
            return section[3], body
    raise ValueError("missing text")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    source = here / "installed_hia_safe_core_x64.py"
    if sha256(source.read_bytes()).hexdigest() != DECODER_SHA:
        raise ValueError("installed decoder snapshot identity changed")
    args.output.mkdir(parents=True, exist_ok=False)
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("observed_installed_decoder", source)
    decoder = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = decoder
    spec.loader.exec_module(decoder)
    checks = []

    def observe(name: str, data: bytes, expected: str) -> dict:
        try:
            result = decoder.decode(data)
            row = {"name": name, "status": "accepted", "instructions": {
                str(offset): asdict(instruction) for offset, instruction in result.items()}}
        except decoder.SafeCoreMachineRejected as error:
            row = {"name": name, "status": "rejected", "reason": str(error)}
        if row["status"] != expected:
            raise AssertionError(row)
        row["expected_status"] = expected
        row["bytes_sha256"] = sha256(data).hexdigest()
        checks.append(row)
        return row

    immediate = observe("existing_immediate_shr_rax_28", bytes.fromhex("48 c1 e8 1c"), "accepted")
    if immediate["instructions"]["0"] != {"op": "shr", "args": (0, 28), "size": 4}:
        raise AssertionError(immediate)
    observe("immediate_count_64_outside_current_profile", bytes.fromhex("48 c1 e8 40"), "rejected")
    found = {}
    images = {}
    for module, expected_sha in ELF_SHAS.items():
        path = here.parent / module / "native.so"
        data = path.read_bytes()
        if sha256(data).hexdigest() != expected_sha:
            raise ValueError("frozen ELF identity changed: " + module)
        address, code = text_section(data)
        row = observe(module + "_complete_text", code, "rejected")
        match = re.fullmatch(r"unsupported machine opcode at byte (\d+)", row["reason"])
        if match is None:
            raise AssertionError(row)
        first = int(match.group(1))
        if code[first:first + 3] != bytes.fromhex("48 d3 e8"):
            raise AssertionError("first rejected bytes differ from SHR RAX,CL")
        disassembly = subprocess.run(["objdump", "-d", "-Mintel", "--wide", str(path)],
                                    check=True, capture_output=True, timeout=10).stdout
        (args.output / (module + ".objdump.txt")).write_bytes(disassembly)
        instructions = []
        for line in disassembly.decode().splitlines():
            instruction = re.match(r"\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )+)\s+(.+)$", line)
            if instruction is None:
                continue
            native_bytes = bytes.fromhex(instruction.group(2))
            if native_bytes not in (bytes.fromhex("48 d3 e8"), bytes.fromhex("48 f7 f1")):
                continue
            pc = int(instruction.group(1), 16)
            offset = pc - address
            if code[offset:offset + len(native_bytes)] != native_bytes:
                raise AssertionError("disassembly address does not bind exact text bytes")
            instructions.append({"virtual_address": pc, "bytes": native_bytes.hex(),
                                 "disassembly": instruction.group(3)})
            found.setdefault(native_bytes.hex(), native_bytes)
        images[module] = {"elf_sha256": expected_sha, "text_sha256": sha256(code).hexdigest(),
                          "text_virtual_address": address, "first_rejected_offset": first,
                          "actual_instructions": instructions,
                          "objdump_sha256": sha256(disassembly).hexdigest()}
    for opcode in ("48d3e8", "48f7f1"):
        if opcode not in found:
            raise AssertionError("required actual instruction not observed: " + opcode)
        observe("actual_instruction_" + opcode, found[opcode], "rejected")
    result = {"schema": "hepta.hcsn-renewal.hia-q56-decoder-boundary.v1",
              "decoder_sha256": DECODER_SHA, "probe_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
              "checks": checks, "images": images, "all_expected": True,
              "native_candidate_calls": 0, "changed_installed_source": False,
              "changed_validator_gates": False, "native_refinement_qualified": False}
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"checks": len(checks), "all_expected": True,
                      "native_candidate_calls": 0, "output": str(args.output)}))


if __name__ == "__main__":
    main()
