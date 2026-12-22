"""Portable read-only verifier and create-only logical materializer.
Requires the exact original completed Fixed-C bundle; never imports science.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

ARCHIVE_SHA = "17aa64b3f81b454387a77355cd9d6771c4fa4557273d7f2cab074a062a4a241b"
MANIFEST_SHA = "19ab9364d21f23f05646c310ece8e290ef4e446087fd195903e9d2d4b16b6522"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(body):
    return {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}


def safe(name):
    p = PurePosixPath(name)
    need(name and not p.is_absolute() and str(p) == name and
         all(x not in ("", ".", "..") for x in p.parts) and "\\" not in name,
         "unsafe or noncanonical logical name")
    return p


def load_bundle(path):
    path = Path(path)
    need(not path.is_symlink(), "archive must be a regular non-symlink file")
    with path.open("rb") as f:
        a = os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_size == 12318004, "archive file type / size")
        raw = f.read(12318005)
        b = os.fstat(f.fileno())
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(fields(a) == fields(b), "archive changed during read")
    need(pin(raw) == {"bytes": 12318004, "sha256": ARCHIVE_SHA}, "archive identity")
    import io
    z = zipfile.ZipFile(io.BytesIO(raw))
    names = z.namelist()
    need(len(names) == len(set(names)) == 657, "unique exact outer ZIP member count")
    manifest_raw = z.read("BUNDLE_MANIFEST.json")
    need(pin(manifest_raw) == {"bytes": 302254, "sha256": MANIFEST_SHA}, "manifest identity")
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate metadata key")
            result[key] = value
        return result
    m = json.loads(manifest_raw, object_pairs_hook=pairs)
    need(m["schema"] == "fixed-c-completed-evidence-object-bundle-v1", "manifest schema")
    rows = m["files"]
    need(len(rows) == len({row["logical_path"] for row in rows}) == 861, "unique logical namespace")
    objects = {}
    for row in rows:
        safe(row["logical_path"])
        need(row["object"] == "objects/" + row["sha256"], "CAS path")
        need(type(row["bytes"]) is int and 0 <= row["bytes"] <= 16 << 20, "object bound")
        pp = {"bytes": row["bytes"], "sha256": row["sha256"]}
        need(row["object"] not in objects or objects[row["object"]] == pp, "shared object pin")
        objects[row["object"]] = pp
    need(len(objects) == 656 and set(names) == {"BUNDLE_MANIFEST.json", *objects}, "exact CAS namespace")
    for name, pp in objects.items():
        need(z.getinfo(name).file_size == pp["bytes"], "saved object expanded size")
        need(pin(z.read(name)) == pp, "saved object full hash")
    need(sum(row["bytes"] for row in rows) == m["logical_bytes"], "logical byte total")
    return z, m, manifest_raw


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive")
    p.add_argument("--materialize", help="create a new directory containing all 861 original logical files")
    p.add_argument("--manifest-out", help="create a file containing the unmodified original manifest")
    a = p.parse_args()
    z, m, manifest_raw = load_bundle(a.archive)
    result = {"passed": True, "archive_sha256": ARCHIVE_SHA,
              "manifest_sha256": MANIFEST_SHA, "logical_files": 861, "unique_objects": 656,
              "logical_bytes": m["logical_bytes"], "scientific_imports": 0,
              "graph_decodes": 0, "scientific_events_repeated": 0}
    if a.manifest_out:
        with Path(a.manifest_out).open("xb") as f:
            f.write(manifest_raw); f.flush(); os.fsync(f.fileno())
    if a.materialize:
        root = Path(a.materialize)
        need(root.is_absolute() and not root.exists(), "fresh absolute materialization directory")
        for parent in root.parents:
            need(not parent.is_symlink(), "no materialization parent symlink")
        root.mkdir(mode=0o700)
        done = []
        for row in m["files"]:
            relative = safe(row["logical_path"])
            dest = root.joinpath(*relative.parts)
            dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            body = z.read(row["object"])
            with dest.open("xb") as f:
                f.write(body); f.flush(); os.fsync(f.fileno())
            need(pin(dest.read_bytes()) == {"bytes": row["bytes"], "sha256": row["sha256"]},
                 "materialized file readback")
            done.append(row["logical_path"])
        result["materialized_directory"] = str(root)
        result["materialized_files"] = len(done)
        with (root / "MATERIALIZATION_RECEIPT.json").open("x") as f:
            json.dump(result, f, sort_keys=True, indent=2); f.write("\n")
            f.flush(); os.fsync(f.fileno())
    z.close()
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
