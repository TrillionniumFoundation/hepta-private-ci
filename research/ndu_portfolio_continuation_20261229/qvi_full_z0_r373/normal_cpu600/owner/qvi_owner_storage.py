"""Bounded private input and lossless ZIP-slot storage for the QVI owner."""
import io
import json
import stat
import zipfile

MIB = 1 << 20
SLOT_BYTES = 4 * MIB
ZIP_BYTES = 7 * SLOT_BYTES


def unpack_input(raw, root, expected, new, need, errors):
    buffer, archive = io.BytesIO(raw), None
    bodies = {}
    try:
        archive = zipfile.ZipFile(buffer, "r")
        infos = archive.infolist()
        need(len(infos) == len(expected) and set(archive.namelist()) == set(expected),
             "exact four private members")
        for info in infos:
            need(not info.is_dir() and not stat.S_ISLNK(info.external_attr >> 16)
                 and not info.flag_bits & 1 and info.file_size == expected[info.filename]["bytes"],
                 "private member metadata")
            stream = None
            try:
                stream = archive.open(info, "r")
                data = stream.read(info.file_size + 1)
                need(len(data) == info.file_size and stream.read(1) == b"", "private member complete")
                path = root / info.filename
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                mode = 0o700 if info.filename == "qvi_full_z0_qualify" else 0o600
                actual = new(path, data, mode=mode)
                need(actual == expected[info.filename], "private member original identity")
                bodies[info.filename] = data
            finally:
                if stream is not None:
                    errors.safe("private_member_close", stream.close)
        return bodies
    finally:
        if archive is not None:
            errors.safe("private_zip_close", archive.close)
        errors.safe("private_buffer_close", buffer.close)


class Capped(io.BytesIO):
    def write(self, data):
        if self.tell() + len(data) > ZIP_BYTES:
            raise ValueError("seven-slot ZIP cap before write")
        return super().write(data)


def pack_slots(work, entries, slots, pin, encode, new, read, need, errors, clock):
    need(len(slots) == 7 and len({name for name, _ in entries}) == len(entries),
         "seven slots/unique archive members")
    index = encode({"schema": "hepta.qvi.full-z0.private-archive-index.v1",
                    "members": [{"name": name, **pin(raw)} for name, raw in entries],
                    "original_bytes_without_index": sum(len(raw) for _, raw in entries)})
    need(len(index) <= 65536, "fixed archive index cap")
    entries = entries + [("ARCHIVE_INDEX.json", index)]
    need(sum(len(raw) for _, raw in entries) <= ZIP_BYTES, "original archive byte cap")
    buffer, writer, reader, restored = Capped(), None, None, None
    complete, raw_zip = False, b""
    try:
        try:
            writer = zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED, allowZip64=False)
            for name, raw in entries:
                clock()
                need(len(name.encode()) <= 512 and not name.startswith("/")
                     and all(p not in ("", ".", "..") for p in name.split("/")), "fixed archive path")
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_STORED
                info.external_attr = 0o100600 << 16
                writer.writestr(info, raw)
            closing, writer = writer, None
            closing.close()
            raw_zip = buffer.getvalue()
            restored = io.BytesIO(raw_zip)
            reader = zipfile.ZipFile(restored, "r")
            need(reader.namelist() == [name for name, _ in entries], "complete archive member order")
            for name, raw in entries:
                clock()
                need(reader.read(name) == raw, "complete archive byte roundtrip")
            complete = True
        except BaseException as exc:
            errors.record("private_archive", exc)
        finally:
            if reader is not None:
                errors.safe("archive_reader_close", reader.close)
            if restored is not None:
                errors.safe("archive_reader_buffer_close", restored.close)
            if writer is not None:
                errors.safe("archive_writer_close", writer.close)
        # Even an incomplete archive preserves its actual produced prefix.
        raw_zip = buffer.getvalue()
    finally:
        errors.safe("archive_buffer_close", buffer.close)
    rows, received = [], []
    for index, name in enumerate(slots):
        piece = raw_zip[index * SLOT_BYTES:(index + 1) * SLOT_BYTES]
        row = {"name": name, "expected": pin(piece), "observed": None}
        try:
            row["observed"] = new(work / name, piece)
        except BaseException as exc:
            errors.record("slot_write:" + name, exc)
        try:
            actual = read(work / name, SLOT_BYTES)
            row["actual_after_write"] = pin(actual)
            need(actual == piece, "slot exact byte reconstruction")
            received.append(actual)
        except BaseException as exc:
            errors.record("slot_readback:" + name, exc)
        rows.append(row)
    need(len(received) == 7 and b"".join(received) == raw_zip, "seven-slot whole reconstruction")
    return {"schema": "hepta.qvi.full-z0.private-archive.v1", "complete": complete,
            "zip": pin(raw_zip), "members": len(entries),
            "original_bytes": sum(len(raw) for _, raw in entries),
            "slots": rows, "compression": "ZIP_STORED", "all_word_bytes_private": True}
