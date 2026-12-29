"""Bounded full roundtrip of the one new evidence archive, with no science."""
import gzip
import io
import tarfile
import time

from archive import read_known
from inputs import relative
from protocol import decode, pin, FINAL_SECONDS, OUTPUT_ARCHIVE_LIMIT

EXPANDED_LIMIT = 40 * 1024 * 1024


def check_archive(archive_record, started, evidence):
    def check():
        if time.monotonic() > started + FINAL_SECONDS:
            raise TimeoutError("archive roundtrip deadline")

    raw, physical = read_known(archive_record["path"], OUTPUT_ARCHIVE_LIMIT,
                               evidence.record_error)
    if pin(raw) != {k: archive_record[k] for k in ("bytes", "sha256")}:
        raise ValueError("new compressed archive whole-byte identity")
    compressor, archive, primary = None, None, None
    expanded, chunks, length, cleanup = None, [], 0, []
    try:
        compressor = gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb")
        while True:
            check()
            chunk = compressor.read(65536)
            if not chunk:
                break
            length += len(chunk)
            if length > EXPANDED_LIMIT:
                raise ValueError("new archive expanded-byte cap")
            chunks.append(chunk)
        expanded = b"".join(chunks)
        archive = tarfile.open(fileobj=io.BytesIO(expanded), mode="r:")
        actual, index_bytes, last_end, total = {}, None, 0, 0
        for member in archive:
            check()
            name = relative(member.name)
            if (name in actual or len(actual) >= 600 or not member.isfile()
                    or member.issparse() or member.pax_headers
                    or not 0 <= member.size <= OUTPUT_ARCHIVE_LIMIT):
                raise ValueError("unique ordinary new archive member")
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError("new archive regular stream")
            member_primary, data = None, None
            try:
                data = stream.read(member.size + 1)
                if len(data) != member.size:
                    raise EOFError("new archive member size")
            except BaseException as error:
                evidence.record_error(error, "roundtrip-member:" + name)
                member_primary = error, error.__traceback__
            finally:
                try:
                    stream.close()
                except BaseException as error:
                    evidence.record_error(error, "roundtrip-member-close:" + name)
                    if member_primary is None:
                        member_primary = error, error.__traceback__
            if member_primary is not None:
                error, tb = member_primary
                raise error.with_traceback(tb)
            actual[name] = pin(data)
            total += len(data)
            if total > EXPANDED_LIMIT:
                raise ValueError("new archive member sum cap")
            if name == "ARCHIVE_INDEX.json":
                index_bytes = data
            last_end = max(last_end, member.offset_data + ((member.size + 511) // 512) * 512)
        if any(expanded[last_end:]) or index_bytes is None:
            raise ValueError("new archive complete tar termination/index")
        if pin(index_bytes) != archive_record["index"]:
            raise ValueError("new archive independent index pin")
        index = decode(index_bytes)
        expected = {row["name"]: {k: row[k] for k in ("bytes", "sha256")}
                    for row in index["files"]}
        if len(expected) != len(index["files"]) or "ARCHIVE_INDEX.json" in expected:
            raise ValueError("unique index without self")
        expected["ARCHIVE_INDEX.json"] = pin(index_bytes)
        if actual != expected or len(actual) != archive_record["members"]:
            raise ValueError("full evidence member set/whole-byte equality")
        result = {"complete": True, "physical": physical, "members": len(actual),
                  "expanded_stream_bytes": length, "original_bytes": total,
                  "all_member_pins": True, "gzip_crc_to_eof": True}
    except BaseException as error:
        evidence.record_error(error, "archive-roundtrip")
        primary = error, error.__traceback__
    finally:
        for label, obj in (("tar", archive), ("gzip", compressor)):
            if obj is not None:
                confirmed = False
                try:
                    obj.close()
                    confirmed = True
                except BaseException as error:
                    evidence.record_error(error, "roundtrip-close:" + label)
                    if primary is None:
                        primary = error, error.__traceback__
                try:
                    cleanup.append({"object": label, "closed": confirmed})
                except BaseException as error:
                    evidence.record_error(error, "roundtrip-cleanup-record:" + label)
                    if primary is None:
                        primary = error, error.__traceback__
    if primary is not None:
        error, tb = primary
        raise error.with_traceback(tb)
    result["cleanup"] = cleanup
    return result
