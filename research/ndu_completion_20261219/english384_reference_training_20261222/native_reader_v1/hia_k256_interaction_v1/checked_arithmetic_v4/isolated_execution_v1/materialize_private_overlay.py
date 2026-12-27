"""Create-only private source materialization; no candidate import or execution."""
import argparse, base64, hashlib, json, os, re, sys
from pathlib import Path

ROOT = Path("/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4")
SRC = ROOT / "source_v1"
ORIGINALS = {
    "ORIGINAL_CORE.json": (12706, "030bae1685ddd0bc51ae90938cea47f417d1fba797d632bf50ec90f7495dd5c3", "utf-8"),
    "ORIGINAL_OBJECT.o": (2040, "051dd27c3f86ace5781fd8f27e9ef114f557ff37fea80a628cf8603fab323c13", "base64"),
    "ORIGINAL_FINAL.elf": (13712, "907ac8c2e1d7fbd1faf169814cf6e87ffcab82344374e8b8ef14a7285727a2dc", "base64"),
}


def need(value, message):
    if not value:
        raise RuntimeError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def pairs(items):
    d = {}
    for k, v in items:
        need(k not in d, "duplicate JSON key")
        d[k] = v
    return d


def write(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        need(f.write(raw) == len(raw), "short output")
        f.flush()
        os.fsync(f.fileno())


def scan(wires, originals):
    found = {str(p.relative_to(SRC)) for p in SRC.rglob("*") if p.is_file() or p.is_symlink()}
    need(found == set(wires), "exact source set")
    seen = {}
    keys = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    both = {str(SRC / n): v for n, v in wires.items()}
    both.update({str(ROOT / "transport_v1" / n): v for n, v in originals.items()})
    for full, raw in sorted(both.items()):
        path = Path(full)
        name = str(path.relative_to(ROOT))
        need(path.resolve(strict=True) == path and not path.is_symlink(), "real source path")
        a = path.stat()
        need(a.st_uid == os.getuid() and a.st_nlink == 1 and a.st_mode & 0o777 == 0o600, "private source")
        need(path.read_bytes() == raw, "whole source readback")
        b = path.stat()
        need(all(getattr(a, k) == getattr(b, k) for k in keys), "readback identity")
        seen[name] = {**pin(raw), "metadata": [str(getattr(a, k)) for k in keys]}
    return seen


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--bundle-sha", required=True)
    args = p.parse_args()
    incoming = sys.stdin.buffer.read((1 << 20) + 1)
    need(len(incoming) <= 1 << 20, "bounded stdin")
    cfg = json.loads(incoming, object_pairs_hook=pairs)
    need(set(cfg) == {"bundle_utf8", "original_payloads"} and type(cfg["bundle_utf8"]) is str, "config")
    raw = cfg["bundle_utf8"].encode("utf-8")
    need(pin(raw)["sha256"] == args.bundle_sha, "whole source bundle")
    originals = {}
    if cfg["original_payloads"] is not None:
        need(type(cfg["original_payloads"]) is list and len(cfg["original_payloads"]) == 3, "three originals")
        for item in cfg["original_payloads"]:
            need(set(item) == {"name", "encoding", "content"} and item["name"] in ORIGINALS
                 and item["name"] not in originals and type(item["content"]) is str, "original payload")
            size, digest, encoding = ORIGINALS[item["name"]]
            need(item["encoding"] == encoding, "original encoding")
            value = (item["content"].encode("utf-8") if encoding == "utf-8"
                     else base64.b64decode(item["content"], validate=True))
            need((len(value), pin(value)["sha256"]) == (size, digest), "exact original bytes")
            originals[item["name"]] = value
    bundle = json.loads(raw, object_pairs_hook=pairs)
    need(set(bundle) == {"schema", "source_freeze_sha256", "files"} and
         bundle["schema"] == "hepta.hia.isolated-v4.native-source-bundle.v1"
         and len(bundle["files"]) == 57, "57-file bundle")
    wires = {}
    for row in bundle["files"]:
        name = row["path"]
        need(name not in wires and (name == "SOURCE_FREEZE.json" or
             re.fullmatch(r"(hepta/)?[A-Za-z_][A-Za-z_0-9]*\.py", name)), "unique source name")
        data = row["content"].encode("utf-8")
        need(pin(data) == {"bytes": row["bytes"], "sha256": row["sha256"]}, "source whole pin")
        wires[name] = data
    freeze = json.loads(wires["SOURCE_FREEZE.json"], object_pairs_hook=pairs)
    need(pin(wires["SOURCE_FREEZE.json"])["sha256"] == bundle["source_freeze_sha256"], "freeze pin")
    expected = [{"path": n, **pin(v)} for n, v in sorted(wires.items()) if n.endswith(".py")]
    need(freeze == {"schema": "hepta.hia.isolated-v4.source-freeze.v1", "files": expected}
         and len(expected) == 56, "exact 56-member Python freeze")
    for row in expected:
        code = compile(wires[row["path"]], str(SRC / row["path"]), "exec", dont_inherit=True, optimize=0)
        del code
    need(ROOT.parent.resolve(strict=True) == ROOT.parent and not ROOT.exists() and not ROOT.is_symlink(),
         "new private root under existing canonical parent")
    os.mkdir(ROOT, 0o700)
    for directory in (SRC, SRC / "hepta", ROOT / "transport_v1"):
        os.mkdir(directory, 0o700)
    for name, content in sorted(wires.items()):
        write(SRC / name, content)
    for name, content in sorted(originals.items()):
        write(ROOT / "transport_v1" / name, content)
    first, second = scan(wires, originals), scan(wires, originals)
    need(first == second, "two full passes")
    need(set(p.name for p in ROOT.iterdir()) == {"source_v1", "transport_v1"}
         and {p.name for p in (ROOT / "transport_v1").iterdir()} == set(originals), "only fixed source and inputs")
    receipt = {"schema": "hepta.hia.isolated-v4.materialization-receipt.v1",
               "complete_before_final_receipt": True, "bundle": pin(raw),
               "source_files": 57, "original_input_files": len(originals), "compile_only": 56, "first": first, "second": second,
               "candidate_imports": 0, "tests": 0, "solver_queries": 0, "target_ELF_executions": 0}
    receipt_raw = (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode()
    need(len(receipt_raw) <= 131072, "receipt cap")
    path = ROOT / "transport_v1/MATERIALIZATION_RECEIPT.json"
    write(path, receipt_raw)
    need(path.read_bytes() == receipt_raw, "receipt whole readback")
    for directory in (SRC / "hepta", SRC, ROOT / "transport_v1", ROOT):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    print(json.dumps({"passed": True, "receipt": {"path": str(path), **pin(receipt_raw)}}, sort_keys=True))


if __name__ == "__main__":
    main()
