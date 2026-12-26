"""Fixed, source-bound startup adapter for the pinned native source CLI."""
from pathlib import Path
import struct
import subprocess

PROFILE = "linux-x86_64-selfhost-disposable-v1"
LIMITS = {"cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
          "file_bytes": 16 << 20, "descriptors": 32, "core_bytes": 0,
          "core_dumpable": False, "wall_seconds": 20,
          "member_output_capacity": 1 << 20, "compiler_workspace_bytes": 1 << 20}


def wrap(image, output, *, text_builder=None, entry_packer=None):
    """Accept only the qualified source builder's closed static ELF layout."""
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", image)
    expected = (b"\x7fELF\x02\x01\x01\0" + b"\0" * 8, 2, 62, 1,
                0x4000b0, 64, 0, 0, 64, 56, 2, 0, 0, 0)
    load = struct.unpack_from("<IIQQQQQQ", image, 64)
    stack = struct.unpack_from("<IIQQQQQQ", image, 120)
    if (header != expected or load != (1, 5, 0, 0x400000, 0x400000, len(image), len(image), 4096)
            or stack != (0x6474e551, 6, 0, 0, 0, 0, 0, 16)):
        raise ValueError("producer is outside the closed qualified ELF profile")
    source = Path(__file__).with_suffix(".S")
    captured = source.read_bytes()
    obj, binary = output / "budget.o", output / "budget.bin"
    commands = []
    if text_builder is None:
        commands.append(["as", "--64", "-o", str(obj), str(source)])
        subprocess.run(commands[0], check=True, capture_output=True, timeout=60)
        command = ["objcopy", "-O", "binary", "-j", ".text", str(obj), str(binary)]
        subprocess.run(command, check=True, capture_output=True, timeout=60)
        commands.append(command)
    else:
        text_builder.emit_launcher_object(obj)
        text_builder.emit_launcher_text(obj, binary)
    stub = bytearray(binary.read_bytes())
    if not 0 < len(stub) <= 1024 or stub[-8:] != b"\0" * 8:
        raise ValueError("fixed budget adapter shape differs")
    if entry_packer is None:
        struct.pack_into("<Q", stub, len(stub) - 8, header[4])
        raw = bytearray(image)
        raw += b"\0" * (-len(raw) % 16)
        entry = 0x400000 + len(raw)
        raw += stub
        struct.pack_into("<Q", raw, 24, entry)
        struct.pack_into("<QQ", raw, 96, len(raw), len(raw))
    else:
        raw = entry_packer.pack(image, bytes(stub), output)
    if source.read_bytes() != captured:
        raise ValueError("budget adapter changed during assembly")
    return bytes(raw), commands
