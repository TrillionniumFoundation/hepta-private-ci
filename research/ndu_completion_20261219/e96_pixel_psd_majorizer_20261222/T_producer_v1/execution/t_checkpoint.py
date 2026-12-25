"""Selected fixed checkpoint W; the whole archive is pinned before this adapter."""
import io
import stat
import zipfile
from baseline_io import close_preserving
from bounded_npz import npy, identity, HEADER_LIMIT, ARCHIVE_LIMIT, PAYLOAD_LIMIT
from pixel_exact import need

MEMBER = "parameter::model.theta.image_refiner__2__weight.npy"


def weight(raw, reads, checkpoint):
    need(type(raw) is bytes and len(raw) <= ARCHIVE_LIMIT, "bounded_whole_pinned_checkpoint")
    reads.bump("NPZ_open_attempts", 1)
    archive = stream = primary = ticket = None
    complete = False
    evidence = payload = None
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
        infos = archive.infolist()
        names = [v.filename for v in infos]
        need(1 <= len(names) <= 256 and len(names) == len(set(names)) and MEMBER in names,
             "unique_bounded_checkpoint_inventory")
        need(sum(v.file_size for v in infos) <= PAYLOAD_LIMIT + 256 * (HEADER_LIMIT + 12),
             "checkpoint_declared_uncompressed_total")
        for v in infos:
            name = v.filename
            need(4 < len(name) <= 256 and name.endswith(".npy") and name.isascii()
                 and all(c.isalnum() or c in "_:." for c in name[:-4])
                 and not v.is_dir() and stat.S_IFMT(v.external_attr >> 16) in (0, stat.S_IFREG)
                 and not v.flag_bits & 1 and v.compress_type in (0, 8)
                 and 0 <= v.compress_size <= ARCHIVE_LIMIT
                 and 0 <= v.file_size <= PAYLOAD_LIMIT + HEADER_LIMIT + 12,
                 "ordinary_top_level_checkpoint_NPY_member")
        info = archive.getinfo(MEMBER)
        extent = 64 * 32 * 8
        need(extent <= info.file_size <= extent + HEADER_LIMIT + 12, "fixed_W_NPY_extent")
        reads.bump("NPY_member_read_attempts", 1)
        ticket = reads.admit("NPY_uncompressed_bytes_read", info.file_size + 1, MEMBER)
        stream = archive.open(info)
        parts = []
        while True:
            checkpoint()
            block = stream.read(min(1 << 20, ticket["reserved"] - ticket["returned"]))
            reads.consume(ticket, len(block))
            if not block:
                break
            need(ticket["returned"] <= info.file_size, "W_extent_and_reserved_EOF_probe")
            parts.append(block)
        member = b"".join(parts)
        need(len(member) == info.file_size, "complete_W_member")
        payload = npy(member, "<f8", (64, 32))
        evidence = dict(member=MEMBER, npy=identity(member), payload=identity(payload),
            dtype="<f8", shape=[64, 32], crc32=info.CRC, compression=info.compress_type,
            full_directory_names=names, nonselected_payloads_decoded=False)
        reads.bump("NPY_member_read_returned", 1)
        complete = True
    except BaseException as error:
        primary = error
    finally:
        error = close_preserving(stream, reads.cleanup_failures, "STEP600_W")
        if error is not None and primary is None:
            primary = error
        if ticket is not None:
            reads.release(ticket, complete and error is None)
        error = close_preserving(archive, reads.cleanup_failures, "STEP600_archive")
        if error is not None and primary is None:
            primary = error
        if primary is None:
            reads.bump("NPZ_open_returned", 1)
    if primary is not None:
        raise primary
    need(complete and payload is not None, "complete_closed_selected_W")
    return payload, evidence
