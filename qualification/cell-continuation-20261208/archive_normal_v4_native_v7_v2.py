"""Read completed original runs once; export public evidence, never signer seeds."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tarfile
import time

ROOTS = {
    "native-v7": Path("/home/qian-qi/hepta-cell-closure-ca1a-native-integrated-preflight-20261208-v7"),
    "normal-v4": Path("/home/qian-qi/hepta-cell-normal-fresh-readout-ca1a-20261208-v4-cli-execution"),
}
OUT = Path("/home/qian-qi/hepta-cell-normal-native-originals-ca1a-20261208-v4-v7")
PINS = {
    "native-v7/POSTFIX-RESULT.json": (6858, "fcbfb40431473e22e6e351e4afb8ce84410fd27c2cdf812ccded21772604923f"),
    "native-v7/SOURCE-AFTER.json": (1459813, "1c507992f9e3349c0fb042ef2f103fd00746a334ed1a4538520327a3d6a83858"),
    "normal-v4/RESULT.json": (19259, "6256cb9719889b6dea8c41b87d1e603aac8121feb3bed21ef6bff79941b05263"),
}


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def identity(value):
    return [value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns]


def save(path, raw):
    with path.open("xb") as stream:
        assert stream.write(raw) == len(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    assert not os.path.lexists(OUT)
    originals, rows, private = {}, {}, []
    for label, root in ROOTS.items():
        assert root.is_dir() and not root.is_symlink()
        for parent, directories, filenames in os.walk(root, followlinks=False):
            for name in directories:
                assert not (Path(parent) / name).is_symlink()
            for name in sorted(filenames):
                path = Path(parent) / name
                relative = label + "/" + path.relative_to(root).as_posix()
                metadata = path.lstat()
                assert stat.S_ISREG(metadata.st_mode), relative
                if path.suffix == ".seed":
                    assert label == "normal-v4" and "owners-custody" in path.parts and metadata.st_size == 32
                    private.append({"path": relative, "bytes": metadata.st_size,
                        "retained_only_on_original_owner": True, "content_or_digest_read": False})
                    continue
                assert metadata.st_size <= 64 * 1024 * 1024, relative
                fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
                with os.fdopen(fd, "rb") as stream:
                    before = identity(os.fstat(stream.fileno()))
                    raw = stream.read(64 * 1024 * 1024 + 1)
                    after = identity(os.fstat(stream.fileno()))
                assert before == after == identity(metadata) and len(raw) == metadata.st_size
                originals[relative] = raw
                rows[relative] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                    "original_identity": before, "original_mode": stat.S_IMODE(metadata.st_mode)}
                assert sum(row["bytes"] for row in rows.values()) <= 256 * 1024 * 1024
    expected_private = ['normal-v4/owners-custody/evaluator.seed', 'normal-v4/owners-custody/fresh-readout-artifact-owner/head.seed', 'normal-v4/owners-custody/fresh-readout-artifact-owner/writer.seed', 'normal-v4/owners-custody/generator.seed', 'normal-v4/owners-custody/observer.seed', 'normal-v4/owners-custody/program-effect-41fec2c3e1e538aa401c45c2b17f60a631ab968d3eb8c3c5dfa2e41ad9c9108d/issuer.seed', 'normal-v4/owners-custody/program-effect-4c3062061f464417f514ada1bcbc1bee4cedc77bd91236b5bf3ecff8cc741dd1/issuer.seed', 'normal-v4/owners-custody/root.seed']
    assert sorted(row["path"] for row in private) == expected_private
    for name, (size, digest) in PINS.items():
        assert rows[name]["bytes"] == size and rows[name]["sha256"] == digest
    v4 = json.loads(originals["normal-v4/RESULT.json"])
    v7 = json.loads(originals["native-v7/POSTFIX-RESULT.json"])
    assert v4["status"] == "NATIVE_READOUT_CURRENT_SHADOW_MECHANISM_PASS" and len(v4["commands"]) == 5
    assert v7["build"]["returncode"] == v7["fix"]["returncode"] == v7["fmt"]["returncode"] == 0
    OUT.mkdir(mode=0o700)
    index = encode({"schema": "hepta.actual-v7-v4-public-original-index.v1", "files": rows,
        "private_signing_material_excluded_without_reading": private, "source_roots_modified": False,
        "ordinary_tasks_executed_by_archive": 0, "new_training_calls": 0,
        "wall_before_archive_ns": time.perf_counter_ns() - began, "cpu_before_archive_ns": time.process_time_ns() - cpu})
    save(OUT / "INDEX.json", index)
    members = {**originals, "INDEX.json": index}
    with (OUT / "FULL_PUBLIC_ORIGINALS.tar.gz").open("xb") as stream:
        with gzip.GzipFile(fileobj=stream, mode="wb", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for name, raw in sorted(members.items()):
                    info = tarfile.TarInfo(name)
                    info.size, info.mode, info.mtime = len(raw), 0o600, 0
                    archive.addfile(info, io.BytesIO(raw))
        stream.flush()
        os.fsync(stream.fileno())
    packed = (OUT / "FULL_PUBLIC_ORIGINALS.tar.gz").read_bytes()
    with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as archive:
        actual = archive.getmembers()
        assert len(actual) == len(members) and {m.name for m in actual} == set(members)
        for member in actual:
            assert member.isfile() and archive.extractfile(member).read() == members[member.name]
    report = {"schema": "hepta.actual-v7-v4-public-original-archive.v1", "directory": str(OUT),
        "archive_bytes": len(packed), "archive_sha256": hashlib.sha256(packed).hexdigest(),
        "index_bytes": len(index), "index_sha256": hashlib.sha256(index).hexdigest(),
        "public_originals": len(rows), "public_original_bytes": sum(row["bytes"] for row in rows.values()),
        "archive_members": len(members), "private_signer_seeds_retained_only_on_original_owner": len(private),
        "whole_archive_member_byte_readback": True, "source_roots_modified": False,
        "archive_wall_ns": time.perf_counter_ns() - began, "archive_cpu_ns": time.process_time_ns() - cpu,
        "new_tasks": 0, "new_training_calls": 0, "independent_science_n": 0, "automatic_retry": False}
    save(OUT / "ARCHIVE-RETURN.json", encode(report))
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
