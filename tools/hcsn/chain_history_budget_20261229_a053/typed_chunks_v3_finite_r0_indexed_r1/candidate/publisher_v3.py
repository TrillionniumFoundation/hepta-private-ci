"""Byte-preserving publisher for the explicitly supported stored-NPZ profile."""
import io
import struct
import zipfile

from .typed_format_v3 import (
    DTYPES, FORMAT, MAX_ARCHIVE_BYTES, MAX_ARRAYS, MAX_CHUNK_BYTES, MAX_CHUNKS,
    NAME, SCHEMA, TypedChunkError, canonical, check_payload, digest, integer,
    load_manifest, need, npy_header, sha,
)

def build_npz_chunks(raw, *, expected_npz_sha256, max_chunk_bytes=65536):
    """Return pinned manifest bytes and digest-addressed immutable raw bodies.

    No model is constructed, array converted, metadata JSON rewritten, or ZIP
    regenerated. The original ZIP envelope and every NPY header are retained.
    This publisher reads the complete supplied archive; reader slices need not.
    """
    need(type(raw) is bytes and 0 < len(raw) <= MAX_ARCHIVE_BYTES, "source NPZ bytes")
    digest(expected_npz_sha256)
    need(sha(raw) == expected_npz_sha256, "source NPZ identity mismatch")
    cap = integer(max_chunk_bytes, 8, MAX_CHUNK_BYTES, "chunk byte cap")
    records, blocks, seen, cursor, chunks_total = [], {}, set(), 0, 0
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos = archive.infolist()
            need(1 <= len(infos) <= MAX_ARRAYS and not archive.comment, "NPZ member count/comment")
            for info in infos:
                need(info.compress_type == zipfile.ZIP_STORED and info.flag_bits == 0,
                     "uncompressed unencrypted NPZ required")
                need(info.file_size == info.compress_size and
                     0 < info.file_size <= MAX_ARCHIVE_BYTES, "stored member extent")
                need(info.header_offset == cursor and info.filename.endswith(".npy"),
                     "contiguous ordered NPY members")
                name = info.filename[:-4]
                need(NAME.fullmatch(name) is not None and name not in seen, "NPZ member name")
                seen.add(name)
                need(cursor + 30 <= len(raw), "local ZIP header present")
                nlen, elen = struct.unpack_from("<HH", raw, cursor + 26)
                data_start = cursor + 30 + nlen + elen
                data_end = data_start + info.file_size
                need(data_start < data_end <= len(raw), "member lies inside original archive")
                npy = archive.read(info)
                need(raw[data_start:data_end] == npy, "stored member original bytes")
                dtype, shape, header_bytes = npy_header(npy)
                need((name == "metadata" and dtype == "|u1" and len(shape) == 1) or
                     (name != "metadata" and dtype in ("<f4", "<f8")), "parameter dtype role")
                payload = npy[header_bytes:]
                check_payload(payload, dtype)
                width = DTYPES[dtype][0]
                capacity = cap // width
                chunks = []
                for offset in range(0, len(payload) // width, capacity):
                    piece = payload[offset * width:(offset + capacity) * width]
                    identity = sha(piece)
                    need(identity not in blocks or blocks[identity] == piece,
                         "content address ambiguity")
                    blocks[identity] = piece
                    chunks.append(dict(offset=offset, count=len(piece) // width,
                                       bytes=len(piece), sha256=identity))
                    chunks_total += 1
                    need(chunks_total <= MAX_CHUNKS, "total chunk count")
                prefix = raw[cursor:data_start + header_bytes]
                records.append(dict(name=name, dtype=dtype, shape=list(shape),
                                    prefix_hex=prefix.hex(), payload_bytes=len(payload),
                                    payload_sha256=sha(payload), npy_sha256=sha(npy), chunks=chunks))
                cursor = data_end
    except (zipfile.BadZipFile, EOFError, OSError, UnicodeError, struct.error) as exc:
        raise TypedChunkError("invalid supported stored-NPZ archive") from exc
    manifest = canonical(dict(schema=SCHEMA, format=FORMAT,
                              source=dict(bytes=len(raw), sha256=expected_npz_sha256),
                              max_chunk_bytes=cap, arrays=records, tail_hex=raw[cursor:].hex()))
    load_manifest(manifest, expected_manifest_sha256=sha(manifest),
                  expected_npz_sha256=expected_npz_sha256)
    return manifest, blocks
