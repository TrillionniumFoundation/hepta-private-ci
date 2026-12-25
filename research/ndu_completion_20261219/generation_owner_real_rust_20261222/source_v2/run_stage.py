"""Two fixed stages. No model, Cargo, or candidate import occurs at source creation."""
import time
START = time.monotonic()
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import sys
import types

SOURCE = Path("/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2/source_v1")
OWNED = Path("/home/qian-qi/.cache/ndu-hia-evaluate-abi-output-repair-282018167c22-v3/preparation_v1/owned_command.py")
BOOT = {"read_calls": 0, "returned_bytes": 0}
OWNED_PIN = {"bytes": 7723, "sha256": "205aab0a1bb7bc97a74d7fbe0b697b44dfa362ccdd93753c34758139ab609391"}


def boot_stamp(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def boot_read(path, limit):
    if path.resolve(strict=True) != path:
        raise RuntimeError("bootstrap_canonical_path")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > limit:
        raise RuntimeError("bootstrap_regular_size")
    stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")
    primary = None
    try:
        opened = os.fstat(stream.fileno())
        if boot_stamp(opened) != boot_stamp(before):
            raise RuntimeError("bootstrap_opened_identity")
        if before.st_size + 1 > 4194304 - BOOT["returned_bytes"] or BOOT["read_calls"] >= 64:
            raise RuntimeError("bootstrap_read_budget")
        BOOT["read_calls"] += 1
        data = stream.read(before.st_size + 1)
        BOOT["returned_bytes"] += len(data)
        if len(data) != before.st_size or boot_stamp(os.fstat(stream.fileno())) != boot_stamp(before):
            raise RuntimeError("bootstrap_complete_identity")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            stream.close()
        except BaseException:
            if primary is None:
                raise
    if boot_stamp(path.lstat()) != boot_stamp(before):
        raise RuntimeError("bootstrap_final_identity")
    return data


def load_exact(name, path, raw):
    mod = types.ModuleType(name)
    mod.__file__ = str(path)
    sys.modules[name] = mod
    exec(compile(raw, str(path), "exec"), mod.__dict__)
    return mod


def main():
    if len(sys.argv) != 4 or sys.argv[2] not in ("materialize", "build"):
        raise RuntimeError("expected freeze_sha stage auth_sha_or_dash")
    raw = boot_read(SOURCE / "SOURCE_FREEZE.json", 1048576)
    if sha256(raw).hexdigest() != sys.argv[1]:
        raise RuntimeError("execution_source_freeze")
    binding = json.loads(raw)
    binding["_freeze_pin"] = {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
    content = {}
    for name, pin in binding["files"].items():
        path = SOURCE / name
        if path.parent != SOURCE or not name or "/" in name:
            raise RuntimeError("flat_fixed_source_name")
        data = boot_read(path, 1048576)
        if {"bytes": len(data), "sha256": sha256(data).hexdigest()} != pin:
            raise RuntimeError("preimport_source_identity:" + name)
        content[name] = data
    helper = boot_read(OWNED, 65536)
    if {"bytes": len(helper), "sha256": sha256(helper).hexdigest()} != OWNED_PIN:
        raise RuntimeError("original_owned_command_pin")
    load_exact("byte_inputs", SOURCE / "byte_inputs.py", content["byte_inputs.py"])
    load_exact("owned_command", OWNED, helper)
    for name in ("blob_sink", "prepare_cache", "build_profile", "materialize", "build"):
        load_exact(name, SOURCE / (name + ".py"), content[name + ".py"])
    if sys.argv[2] == "materialize" and sys.argv[3] != "-":
        raise RuntimeError("no_unnecessary_materialization_authority")
    binding["_bootstrap_IO"] = dict(BOOT)
    return sys.modules[sys.argv[2]].main(binding, START, sys.argv[1], sys.argv[3])


if __name__ == "__main__":
    raise SystemExit(main())
