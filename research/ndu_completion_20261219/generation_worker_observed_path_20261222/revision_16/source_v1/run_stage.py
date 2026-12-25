"""One shared build: original17 and audio23; fixed offline cache and original Owner."""
import time
START = time.monotonic()
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import sys
import types

SOURCE = Path("/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v16/source_v1")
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
        if before.st_size + 1 > 4194304 - BOOT["returned_bytes"] or BOOT["read_calls"] >= 65:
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
    if len(sys.argv) != 4 or sys.argv[2] != "build":
        raise RuntimeError("expected freeze_sha build actual_auth_sha; no dependency GET stage")
    raw = boot_read(SOURCE / "SOURCE_FREEZE.json", 1048576)
    if sha256(raw).hexdigest() != sys.argv[1]:
        raise RuntimeError("execution_source_freeze")
    binding = json.loads(raw)
    if len(binding["files"]) != 63 or len(binding["external_files"]) != 94:
        raise RuntimeError("fixed_v16_63_payloads_and_94_external_inputs")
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
    if BOOT["read_calls"] != 65:
        raise RuntimeError("fixed_v16_freeze_payloads_original_owner_65_reads")
    load_exact("byte_inputs", SOURCE / "byte_inputs.py", content["byte_inputs.py"])
    load_exact("owned_command", SOURCE / "owned_command.py", content["owned_command.py"])
    for name in ("prepare_cache", "build_profile", "cargo_disk", "owned_cache", "worker_inputs", "compiler_epoch",
                 "worker_disk", "worker_checks", "audio_qualification", "worker_cache_reuse",
                 "worker_proc_observation", "cache_repair_epoch", "compile_resources", "warm_state", "worker_build"):
        load_exact(name, SOURCE / (name + ".py"), content[name + ".py"])
    binding["_bootstrap_IO"] = dict(BOOT)
    return sys.modules["worker_build"].main(binding, START, sys.argv[1], sys.argv[3])


if __name__ == "__main__":
    raise SystemExit(main())
