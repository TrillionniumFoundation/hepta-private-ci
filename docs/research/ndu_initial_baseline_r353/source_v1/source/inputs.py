"""Read-only admission of the two fixed original archives; no source execution."""
import gzip
import io
import os
from pathlib import Path
import stat
import tarfile
import time

from evidence import metadata
from protocol import pin, decode, ARCHIVE_SPECS


def relative(name):
    if (type(name) is not str or not name or len(name) > 160 or "\\" in name
            or name.startswith("/") or any(p in ("", ".", "..") for p in name.split("/"))):
        raise ValueError("fixed safe member name required")
    return name


class SavedInputs:
    def __init__(self, path, expected_index, evidence, science_deadline, final_deadline, *, kind="saved"):
        if kind not in ARCHIVE_SPECS:
            raise ValueError("fixed archive kind")
        self.spec = dict(ARCHIVE_SPECS[kind])
        self.path = Path(path)
        self.expected_index = expected_index
        self.evidence = evidence
        self.science_deadline = science_deadline
        self.final_deadline = final_deadline
        self.members = {}
        self.expected = {}
        self.complete = False
        self.report = {"complete": False, "archive_before": None, "archive_after": None,
                       "member_before": [], "member_after": [], "read_attempts": [],
                       "logical_bytes": 0, "logical_by_kind": {}, "cleanup": [],
                       "immutable_in_memory_members": True,
                       "old_input_files_copied_to_output_archive": False}

    def check(self, final=False):
        limit = self.final_deadline if final else self.science_deadline
        if time.monotonic() > limit:
            raise TimeoutError("saved-input deadline")

    def charge(self, count, kind, final=False):
        self.check(final)
        if type(count) is not int or count < 0:
            raise ValueError("input read count")
        if self.report["logical_bytes"] + count > self.spec["read_cap"]:
            raise ValueError("input logical-read cap")
        self.report["logical_bytes"] += count
        kinds = self.report["logical_by_kind"]
        kinds[kind] = kinds.get(kind, 0) + count

    def close(self, obj, label, primary):
        confirmed = False
        try:
            obj.close()
            confirmed = True
        except BaseException as error:
            self.evidence.record_error(error, label)
            if primary is None:
                primary = error, error.__traceback__
        try:
            self.report["cleanup"].append({"where": label, "closed": confirmed})
        except BaseException as error:
            self.evidence.record_error(error, label + ":record")
            if primary is None:
                primary = error, error.__traceback__
        return primary

    def physical(self, final=False):
        self.check(final)
        row = {"phase": "after" if final else "before", "read_bytes": 0,
               "complete": False, "before": None, "after": None, "closed": False}
        self.report["read_attempts"].append(row)
        fd, primary = None, None
        data = None
        try:
            fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW)
            before = os.fstat(fd)
            row["before"] = metadata(before)
            if not stat.S_ISREG(before.st_mode) or before.st_size != self.spec["archive"]["bytes"]:
                raise ValueError("fixed archive file type/size")
            chunks, remaining = [], before.st_size
            while remaining:
                self.check(final)
                block = os.read(fd, min(65536, remaining))
                if not block:
                    raise EOFError("old archive short read")
                row["read_bytes"] += len(block)
                self.charge(len(block), "physical_archive", final)
                chunks.append(block)
                remaining -= len(block)
            data = b"".join(chunks)
            row["after"] = metadata(os.fstat(fd))
            if row["before"] != row["after"] or pin(data) != self.spec["archive"]:
                raise ValueError("fixed archive version/whole hash")
        except BaseException as error:
            self.evidence.record_error(error, "input-archive-read")
            primary = error, error.__traceback__
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                    row["closed"] = True
                except BaseException as error:
                    self.evidence.record_error(error, "input-archive-close")
                    if primary is None:
                        primary = error, error.__traceback__
        if primary is not None:
            error, tb = primary
            raise error.with_traceback(tb)
        row["complete"] = True
        return data, {"path": str(self.path), **pin(data),
                      "metadata": {"before": row["before"], "after": row["after"]}}

    def admit(self):
        if pin(self.expected_index) != self.spec["index"]:
            raise ValueError("frozen input index identity")
        index = decode(self.expected_index)
        if (index.get("raw_members") != self.spec["data_members"]
                or index.get("raw_bytes") != self.spec["data_bytes"]
                or index.get("index_excludes_itself") is not True):
            raise ValueError("input index count/schema")
        rows = index["members"]
        if len(rows) != self.spec["data_members"]:
            raise ValueError("input member count")
        for row in rows:
            name = relative(row["name"])
            if name in self.expected or set(row) != {"name", "bytes", "sha256"}:
                raise ValueError("unique exact input row")
            if type(row["bytes"]) is not int or not 0 <= row["bytes"] <= 16 * 1024 * 1024:
                raise ValueError("input member byte bound")
            self.expected[name] = {"bytes": row["bytes"], "sha256": row["sha256"]}
        internal_index = self.spec["internal_index"]
        if internal_index is not None:
            self.expected[internal_index] = dict(self.spec["index"])
        raw, before = self.physical()
        self.report["archive_before"] = before
        compressor, primary, chunks, size = None, None, [], 0
        try:
            compressor = gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb")
            while True:
                self.check()
                block = compressor.read(65536)
                if not block:
                    break
                size += len(block)
                if size > self.spec["stream_cap"]:
                    raise ValueError("expanded tar stream cap")
                self.charge(len(block), "gzip_expanded_stream")
                chunks.append(block)
        except BaseException as error:
            self.evidence.record_error(error, "input-gzip")
            primary = error, error.__traceback__
        finally:
            if compressor is not None:
                primary = self.close(compressor, "input-gzip-close", primary)
        if primary is not None:
            error, tb = primary
            raise error.with_traceback(tb)
        expanded = b"".join(chunks)
        archive, primary, last_end, member_bytes = None, None, 0, 0
        try:
            archive = tarfile.open(fileobj=io.BytesIO(expanded), mode="r:")
            for info in archive:
                self.check()
                name = relative(info.name)
                if (len(self.members) >= self.spec["members"] or name in self.members
                        or name not in self.expected or not info.isfile()
                        or info.issparse() or info.pax_headers
                        or info.size != self.expected[name]["bytes"]):
                    raise ValueError("exact regular-only archive allowlist")
                stream, member_primary, data = None, None, None
                try:
                    stream = archive.extractfile(info)
                    if stream is None:
                        raise ValueError("regular member stream")
                    data = stream.read(info.size + 1)
                    self.charge(len(data), "member_admission")
                    if pin(data) != self.expected[name]:
                        raise ValueError("original member hash/size")
                except BaseException as error:
                    self.evidence.record_error(error, "input-member:" + name)
                    member_primary = error, error.__traceback__
                finally:
                    if stream is not None:
                        member_primary = self.close(stream, "input-member-close:" + name,
                                                    member_primary)
                if member_primary is not None:
                    error, tb = member_primary
                    raise error.with_traceback(tb)
                self.members[name] = data
                member_bytes += len(data)
                last_end = max(last_end, info.offset_data + ((info.size + 511) // 512) * 512)
                self.report["member_before"].append({"name": name, **pin(data)})
            if (set(self.members) != set(self.expected)
                    or member_bytes != self.spec["expanded_bytes"]
                    or any(expanded[last_end:])
                    or (internal_index is not None
                        and self.members[internal_index] != self.expected_index)):
                raise ValueError("complete input set/index/tar termination")
        except BaseException as error:
            self.evidence.record_error(error, "input-tar")
            primary = error, error.__traceback__
        finally:
            if archive is not None:
                primary = self.close(archive, "input-tar-close", primary)
        if primary is not None:
            error, tb = primary
            raise error.with_traceback(tb)
        self.complete = True
        self.report.update({"complete": True, "expanded_stream_bytes": size,
                            "member_bytes": member_bytes, "member_count": len(self.members)})

    def read(self, name):
        if not self.complete:
            raise RuntimeError("full old archive admission required")
        name = relative(name)
        data = self.members[name]
        self.charge(len(data), "consumed_original")
        if pin(data) != self.expected[name]:
            raise ValueError("saved memory original changed")
        return data

    def postcheck(self):
        for name, data in self.members.items():
            self.charge(len(data), "post_member_identity", final=True)
            actual = pin(data)
            self.report["member_after"].append({"name": name, **actual})
            if actual != self.expected[name]:
                raise ValueError("post saved member identity")
        raw, after = self.physical(final=True)
        self.report["archive_after"] = after
        del raw
        self.report["archive_unchanged"] = self.report["archive_before"] == after
        self.report["members_unchanged"] = (
            self.report["member_before"] == self.report["member_after"])
        if not self.report["archive_unchanged"] or not self.report["members_unchanged"]:
            raise ValueError("input before/after mismatch or incomplete admission")
