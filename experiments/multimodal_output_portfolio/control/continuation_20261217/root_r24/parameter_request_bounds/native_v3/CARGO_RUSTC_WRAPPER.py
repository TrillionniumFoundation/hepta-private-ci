#!/usr/bin/python3 -I
"""Forward Cargo compilation to the fixed rustc with the existing one-thread linker."""
import os, resource, stat, sys
sys.dont_write_bytecode = True
import json
RUSTC = "/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin/rustc"
TRACE_LIMIT = 1024 * 1024

def require(ok, message):
    if not ok:
        raise ValueError(message)

require(len(sys.argv) >= 2 and sys.argv[1] == RUSTC, "only the fixed actual rustc")
arguments = sys.argv[2:]
require(len(arguments) <= 256 and sum(len(x.encode()) for x in arguments) <= 65536,
        "bounded actual compiler arguments")
compile_call = "--crate-name" in arguments or any(x.startswith("--crate-name=") for x in arguments)
if compile_call:
    options = []
    for index, argument in enumerate(arguments):
        if argument == "-C":
            require(index + 1 < len(arguments), "complete codegen argument")
            options.append(arguments[index + 1])
        elif argument.startswith("-C") and len(argument) > 2:
            options.append(argument[2:])
    require(all(not x.startswith("linker=") or x == "linker=/usr/bin/cc" for x in options),
            "only the pinned linker")
    require(all("--threads=" not in x or x == "link-arg=-Wl,--threads=1" for x in options),
            "no conflicting linker thread setting")
    for option in ("linker=/usr/bin/cc", "link-arg=-Wl,--threads=1"):
        if option not in options:
            arguments.extend(["-C", option])
    record = {"schema": "hepta.parameter-bounds.cargo-rustc-forward.v2",
              "compiler": RUSTC, "cwd": os.getcwd(), "arguments": arguments,
              "rlimit_as_bytes": list(resource.getrlimit(resource.RLIMIT_AS)),
              "host": not any(x == "--target" or x.startswith("--target=") for x in arguments)}
    raw = (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode()
    require(len(raw) <= 131072, "bounded whole forwarding record")
    trace = os.path.join(os.path.dirname(os.path.abspath(__file__)), "CARGO_RUSTC_EXEC.jsonl")
    fd = os.open(trace, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o600 and
                info.st_uid == os.getuid() and info.st_nlink == 1 and
                info.st_size + len(raw) <= TRACE_LIMIT, "private bounded forwarding trace")
        position = 0
        while position < len(raw):
            count = os.write(fd, raw[position:])
            require(count > 0, "whole forwarding record")
            position += count
        os.fsync(fd)
    finally:
        os.close(fd)
os.execv(RUSTC, [RUSTC, *arguments])
