"""Create a private exact-source copy for the fixed carry lemma and full proof."""
import argparse, hashlib, json, os, sys, time
from pathlib import Path

ROOT = Path("/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4")
OLD = ROOT / "source_v1"
NEW = ROOT / "source_carry_v1"
RUNS = (ROOT / "carry_lemma_run_v1", ROOT / "artifact_carry_run_v1")
PARENT = (9472, "e167bb90f787efe88a9d762aab406f63c6357a704651191d7646e1735ef5d9ce")
PRIOR = {
    "artifact_run_v1/ARTIFACT_RESULT.json": (19096, "eee318aa8d976d4bf7615125802dabf0ae4010797943b49b3457539371901a11"),
    "artifact_run_v1/queries/04-core_to_final_image_return_abort_and_caller_bytes.smt2": (30831, "af3b25c5ed18360a0b56f173a216a229d3c3587f83edda8304e75c83adb1c2e9"),
    "artifact_run_v1/queries/04-core_to_final_image_return_abort_and_caller_bytes.smt2.result.json": (376, "38d2a1597adcebf74abd7a3730f54d2b350a0be5693b33cbd997ecd64ec4d347"),
    "artifact_partition_run_v1/queries/04-terminal_pair_04_09.smt2": (8185, "06d27ccdb1ae22c71840515fb2076f3bb861ae56033f63e597c43a987c96d41a"),
    "artifact_partition_run_v1/queries/04-terminal_pair_04_09.smt2.result.json": (431, "9021c6c20cdcc683c6bc9dee7702aeeb8ea93b0d6c8d6e3995df6221afb917eb"),
    "transport_v1/ORIGINAL_CORE.json": (12706, "030bae1685ddd0bc51ae90938cea47f417d1fba797d632bf50ec90f7495dd5c3"),
    "transport_v1/ORIGINAL_OBJECT.o": (2040, "051dd27c3f86ace5781fd8f27e9ef114f557ff37fea80a628cf8603fab323c13"),
    "transport_v1/ORIGINAL_FINAL.elf": (13712, "907ac8c2e1d7fbd1faf169814cf6e87ffcab82344374e8b8ef14a7285727a2dc"),
}
KEYS = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
UPDATES = {"hepta/hia_safe_core.py", "run_isolated_hia.py", "CARRY_NORMALIZATION_LEMMA_TEST.py"}
IO = {"read_bytes_reserved": 0, "write_bytes_reserved": 0, "reads": 0, "writes": 0}
DEADLINE = time.monotonic() + 50


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def clock():
    need(time.monotonic() < DEADLINE, "materialization work deadline")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def pairs(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def charge(kind, count):
    clock()
    cap = 4 << 20 if kind == "read" else 1 << 20
    key = kind + "_bytes_reserved"
    need(count >= 0 and count <= cap - IO[key], kind + " byte cap")
    IO[key] += count
    IO["reads" if kind == "read" else "writes"] += 1


def read(path, wanted):
    charge("read", wanted[0] + 1)
    need(path.resolve(strict=True) == path and path.is_file() and not path.is_symlink(), "real file")
    a = path.stat()
    need(a.st_size == wanted[0], "fixed input size")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        b = os.fstat(stream.fileno())
        raw = stream.read(wanted[0] + 1)
        c = os.fstat(stream.fileno())
    d = path.stat()
    need(all(getattr(a, k) == getattr(b, k) == getattr(c, k) == getattr(d, k) for k in KEYS), "input identity")
    need((len(raw), pin(raw)["sha256"]) == wanted, "whole input pin")
    clock()
    return raw, {"path": str(path), **pin(raw), "metadata": [str(getattr(a, k)) for k in KEYS]}


def write(path, raw):
    charge("write", len(raw))
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        need(stream.write(raw) == len(raw), "complete write")
        stream.flush()
        os.fsync(stream.fileno())
    clock()


def exact_set(files):
    tops = {name.split("/")[0] for name in files}
    need({p.name for p in NEW.iterdir()} == tops, "exact new top-level set")
    need({p.name for p in (NEW / "hepta").iterdir()} ==
         {name.split("/")[1] for name in files if name.startswith("hepta/")}, "exact private package set")
    for directory in (NEW, NEW / "hepta"):
        st = directory.stat()
        need(not directory.is_symlink() and directory.is_dir() and st.st_mode & 0o777 == 0o700
             and st.st_uid == os.getuid(), "private directory")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle-sha", required=True)
    args = parser.parse_args()
    charge("read", 262145)
    raw = sys.stdin.buffer.read(262145)
    need(len(raw) <= 262144 and pin(raw)["sha256"] == args.bundle_sha, "bounded whole bundle")
    bundle = json.loads(raw, object_pairs_hook=pairs)
    need(set(bundle) == {"schema", "files"} and bundle["schema"] == "hepta.hia.carry-bootstrap-material.v1"
         and len(bundle["files"]) == 4, "four exact update files")
    supplied = {}
    for item in bundle["files"]:
        name = item["path"]
        need(set(item) == {"path", "bytes", "sha256", "content"} and
             name in UPDATES | {"SOURCE_FREEZE.json"} and name not in supplied, "fixed update name")
        data = item["content"].encode("utf-8")
        need(pin(data) == {"bytes": item["bytes"], "sha256": item["sha256"]}, "supplied full pin")
        supplied[name] = data
    need(set(supplied) == UPDATES | {"SOURCE_FREEZE.json"}, "all updates")
    parent_raw, parent_before = read(OLD / "SOURCE_FREEZE.json", PARENT)
    parent = json.loads(parent_raw, object_pairs_hook=pairs)
    need(set(parent) == {"schema", "files"} and parent["schema"] == "hepta.hia.isolated-v4.source-freeze.v1"
         and len(parent["files"]) == 56, "exact original parent")
    parent_files = {x["path"]: (x["bytes"], x["sha256"]) for x in parent["files"]}
    need(len(parent_files) == 56 and all(name in {"run_isolated_hia.py", "CHECKED_ARITHMETIC_V4_TARGETED_TESTS.py"}
         or (name.startswith("hepta/") and name.count("/") == 1 and name.endswith(".py")) for name in parent_files),
         "closed parent source paths")
    expected = [{"path": name, **(pin(supplied[name]) if name in UPDATES else
                  {"bytes": wanted[0], "sha256": wanted[1]})} for name, wanted in parent_files.items()]
    expected.append({"path": "CARRY_NORMALIZATION_LEMMA_TEST.py", **pin(supplied["CARRY_NORMALIZATION_LEMMA_TEST.py"])})
    expected.sort(key=lambda x: x["path"])
    freeze = json.loads(supplied["SOURCE_FREEZE.json"], object_pairs_hook=pairs)
    need(freeze == {"schema": "hepta.hia.isolated-v4.carry-source-freeze.v1",
         "parent_source_root": str(OLD), "source_root": str(NEW),
         "parent_source_freeze": {"bytes": PARENT[0], "sha256": PARENT[1]}, "files": expected}, "exact successor freeze")
    old_inputs = {str(OLD / name): wanted for name, wanted in parent_files.items()}
    old_inputs.update({str(ROOT / name): wanted for name, wanted in PRIOR.items()})
    old_before, old_bytes = {}, {}
    for path, wanted in sorted(old_inputs.items()):
        old_bytes[path], old_before[path] = read(Path(path), wanted)
    files = {name: old_bytes[str(OLD / name)] for name in parent_files if name not in UPDATES}
    files.update(supplied)
    need(len(files) == 58 and sum(name.endswith(".py") for name in files) == 57, "58 files and 57 Python sources")
    for name in sorted(UPDATES):
        code = compile(files[name], str(NEW / name), "exec", dont_inherit=True, optimize=0)
        del code
        clock()
    need(ROOT.resolve(strict=True) == ROOT and ROOT.is_dir() and not NEW.exists() and not NEW.is_symlink()
         and all(not path.exists() and not path.is_symlink() for path in RUNS), "fresh private namespaces")
    root_before = sorted(p.name for p in ROOT.iterdir())
    need(len(root_before) <= 128, "bounded root inventory")
    os.mkdir(NEW, 0o700)
    os.mkdir(NEW / "hepta", 0o700)
    for name, data in sorted(files.items()):
        write(NEW / name, data)
    passes = []
    for _ in range(2):
        exact_set(files)
        seen = {}
        for name, data in sorted(files.items()):
            _, seen[name] = read(NEW / name, (len(data), pin(data)["sha256"]))
            meta = seen[name]["metadata"]
            need(int(meta[2]) & 0o777 == 0o600 and int(meta[3]) == os.getuid()
                 and int(meta[5]) == 1, "private file mode, ownership, link count")
        passes.append(seen)
    need(passes[0] == passes[1], "two complete readbacks")
    parent_again, parent_after = read(OLD / "SOURCE_FREEZE.json", PARENT)
    old_after = {path: read(Path(path), wanted)[1] for path, wanted in sorted(old_inputs.items())}
    need(parent_again == parent_raw and parent_before == parent_after and old_before == old_after,
         "all parent sources, original bytes and failure records unchanged")
    need(sorted(p.name for p in ROOT.iterdir()) == sorted(root_before + [NEW.name])
         and all(not path.exists() and not path.is_symlink() for path in RUNS), "only new source namespace")
    receipt = {"schema": "hepta.hia.carry-bootstrap-materialization.v1", "complete_before_receipt": True,
               "bundle": pin(raw), "compile_only": 3, "copied_unchanged": 54, "new_source_files": 58,
               "solver_queries": 0, "target_ELF_executions": 0, "root_before": root_before,
               "parent_before": parent_before, "parent_after": parent_after,
               "inherited_and_prior_before": old_before, "inherited_and_prior_after": old_after,
               "first": passes[0], "second": passes[1], "io_before_receipt": dict(IO)}
    receipt_raw = (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode()
    need(len(receipt_raw) <= 262144, "receipt cap")
    dest = NEW / "MATERIALIZATION_RECEIPT.json"
    write(dest, receipt_raw)
    _, receipt_pin = read(dest, (len(receipt_raw), pin(receipt_raw)["sha256"]))
    for directory in (NEW / "hepta", NEW, ROOT):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        clock()
    print(json.dumps({"passed": True, "receipt": receipt_pin, "solver_queries": 0,
                      "io": IO}, sort_keys=True))


if __name__ == "__main__":
    main()
