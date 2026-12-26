"""Streaming tar bytes and per-member verification; no extraction or all-member list."""
import gzip
import hashlib
import os
from pathlib import Path
import stat
import tarfile
from collection_index_v2 import CHUNK, Lines, canonical, metadata, pack, read_bytes, require, tick

MAX_ARCHIVE = 96 * 1024**3


class Output:
    def __init__(self, stream, cap):
        self.stream, self.cap = stream, cap
        self.used, self.sha = 0, hashlib.sha256()

    def write(self, raw):
        tick()
        require(self.used + len(raw) <= self.cap, "fixed actual archive byte cap")
        n = self.stream.write(raw)
        require(n == len(raw), "archive short write")
        self.sha.update(raw)
        self.used += n
        return n

    def flush(self):
        self.stream.flush()

    def tell(self):
        return self.used


class Input:
    def __init__(self, stream):
        self.stream, self.sha, self.used = stream, hashlib.sha256(), 0

    def read(self, n=-1):
        tick()
        require(0 <= n <= CHUNK, "bounded tar member read")
        raw = self.stream.read(n)
        self.sha.update(raw)
        self.used += len(raw)
        return raw


def add(tar, name, path, before):
    require(metadata(path) == before, "same original immediately before archive read")
    info = tarfile.TarInfo(name)
    info.mode, info.uid, info.gid = stat.S_IMODE(before["mode"]), before["uid"], before["gid"]
    info.mtime, info.size = before["mtime_ns"] // 1_000_000_000, before["bytes"]
    # Nanosecond source identity is retained in the frontier; tar mtime is seconds.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        require((opened.st_dev, opened.st_ino) == (before["device"], before["inode"]),
                "same opened archive original")
        hashed = Input(stream)
        tar.addfile(info, hashed)
        # CPython 3.14 addfile appends even with stream=True. Explicitly discard
        # this non-authoritative cache after each member; SQLite owns the index.
        tar.members.clear()
    require(hashed.used == before["bytes"] and metadata(path) == before,
            "same complete original after archive read")
    return {"member": name, "bytes": hashed.used, "sha256": hashed.sha.hexdigest()}


def add_extra(tar, index, name, path):
    before = metadata(path)
    require(stat.S_ISREG(before["mode"]) and before["links"] == 1, "independent collection sidecar")
    value = add(tar, name, path, before)
    index.db.execute("INSERT INTO extra(k,n,sha) VALUES(?,?,?)",
                     (name, value["bytes"], value["sha256"]))
    index.flush()
    return value


def verify(path, index, expected_count):
    count = 0
    with tarfile.open(path, "r|gz", stream=True) as tar:
        for member in tar:
            tick()
            require(member.isfile() and member.size >= 0, "regular archive member only")
            row = index.db.execute("SELECT m,sha,verified FROM entries WHERE k=? AND kind='regular'",
                                   (member.name,)).fetchone()
            table = "entries"
            if row is None:
                other = index.db.execute("SELECT n,sha,verified FROM extra WHERE k=?",
                                         (member.name,)).fetchone()
                require(other is not None, "unexpected archive member")
                size, sha, seen = other
                table = "extra"
            else:
                from collection_index_v2 import unpack
                size, sha, seen = unpack(row[0])["bytes"], row[1], row[2]
            require(seen == 0 and size == member.size, "unique original member and exact size")
            hashed = hashlib.sha256()
            used = 0
            with tar.extractfile(member) as stream:
                for raw in iter(lambda: stream.read(CHUNK), b""):
                    tick()
                    used += len(raw)
                    hashed.update(raw)
            require(used == size and hashed.hexdigest() == sha, "full member hash readback")
            index.db.execute("UPDATE " + table + " SET verified=1 WHERE k=?", (member.name,))
            count += 1
            if count % 128 == 0:
                index.flush()
            require(not tar.members, "stream reader must not cache every TarInfo")
    index.flush()
    require(count == expected_count and not index.db.execute(
        "SELECT 1 FROM entries WHERE kind='regular' AND verified!=1 LIMIT 1").fetchone()
        and not index.db.execute("SELECT 1 FROM extra WHERE verified!=1 LIMIT 1").fetchone(),
        "complete per-member archive readback")
    return {"member_count": count, "all_hashes_equal": True, "extracted": False,
            "reader_member_cache_disabled": True, "writer_cache_cleared_each_member": True}


def make(out, index, planned, archive_cap, original_frontier, fixed_sidecars, manifest, observe):
    partial = out / "RAW_ORIGINALS.tar.gz.partial"
    members = Lines(out / "ORIGINAL_MEMBERS.jsonl", planned["member_jsonl_bytes_upper"] + 4096)
    count = 0
    with open(partial, "xb") as raw_stream:
        bounded = Output(raw_stream, archive_cap)
        with gzip.GzipFile(fileobj=bounded, mode="wb", filename="", mtime=0, compresslevel=6) as zipped:
            with tarfile.open(fileobj=zipped, mode="w|", format=tarfile.PAX_FORMAT,
                              copybufsize=CHUNK, stream=True) as tar:
                for key, before, path in index.regular():
                    member = add(tar, key, path, before)
                    members.append(member)
                    index.db.execute("UPDATE entries SET sha=? WHERE k=?", (member["sha256"], key))
                    count += 1
                    if count % 128 == 0:
                        index.flush()
                index.flush()
                member_pin = members.finish()
                for row in manifest["files"]:
                    actual = index.db.execute("SELECT m,sha FROM entries WHERE k=? AND kind='regular'",
                                              ("source/" + row["path"],)).fetchone()
                    require(actual is not None, "all frozen source members exist")
                    from collection_index_v2 import unpack
                    require(unpack(actual[0])["bytes"] == row["bytes"] and actual[1] == row["sha256"],
                            "actual frozen source matches manifest")
                observation, observed_files = observe()
                after = index.frontier(1, original_frontier)
                from collection_index_v2 import put
                after_pin = put(out / "FRONTIER_AFTER_ARCHIVE.json", after)
                sidecars = {**fixed_sidecars, **observed_files,
                            "ORIGINAL_MEMBERS.jsonl": Path(member_pin["path"]),
                            "ORIGINAL_FRONTIER.jsonl": Path(original_frontier["path"]),
                            "FRONTIER_AFTER_ARCHIVE.json": Path(after_pin["path"])}
                # Sidecar count is fixed/small; no original member map is created.
                extras = []
                for name, path in sidecars.items():
                    extras.append(add_extra(tar, index, "collection/" + name, path))
                    count += 1
                package = put(out / "PACKAGE_INDEX.json", {
                    "schema": "hepta.research.b2-v4-streaming-package-index.v2",
                    "frontier": original_frontier, "original_members": member_pin,
                    "collection_sidecars_before_index": extras,
                    "sqlite_is_rebuildable_engineering_cache_not_an_original": True,
                    "metadata_only_sockets_and_empty_directories_are_in_frontier": True})
                add_extra(tar, index, "collection/PACKAGE_INDEX.json", Path(package["path"]))
                count += 1
        raw_stream.flush()
        os.fsync(raw_stream.fileno())
        archive_pin = {"path": str(partial), "bytes": bounded.used, "sha256": bounded.sha.hexdigest()}
    verified = verify(partial, index, count)
    final_frontier = index.frontier(2, original_frontier)
    final_frontier_pin = put(out / "FRONTIER_AFTER_READBACK.json", final_frontier)
    return archive_pin, verified, final_frontier_pin, observation
