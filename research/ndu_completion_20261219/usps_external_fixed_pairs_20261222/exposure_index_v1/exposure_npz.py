"""Fixed exposure arrays only: original reserved IO, adding exact little-endian F32."""
import ast
import io
import math
import stat
import struct
import zipfile
from baseline_io import Reads, close_preserving
from bounded_npz import identity, HEADER_LIMIT, ARCHIVE_LIMIT, PAYLOAD_LIMIT
from exact_cost import need


def npy(raw, descr, shape):
    need(type(raw) is bytes and raw[:6]==b"\x93NUMPY"
         and raw[6:8] in (b"\x01\x00",b"\x02\x00"), "NPY_magic_version")
    width = 2 if raw[6]==1 else 4
    need(len(raw)>=8+width, "NPY_length_prefix")
    length = int.from_bytes(raw[8:8+width],"little")
    end = 8+width+length
    need(descr in ("<f4","<f8","<i8","<u8") and type(shape) is tuple
         and all(type(v) is int and v>=0 for v in shape), "fixed_NPY_contract")
    extent = (4 if descr == "<f4" else 8)*math.prod(shape)
    need(0<length<=HEADER_LIMIT and extent<=PAYLOAD_LIMIT and end+extent==len(raw)
         and raw[end-1:end]==b"\n", "NPY_exact_extent_EOF")
    tree = ast.parse(raw[8+width:end].decode("ascii").strip(),mode="eval")
    need(isinstance(tree.body,ast.Dict) and len(tree.body.keys)==3
         and all(isinstance(key,ast.Constant) and type(key.value) is str for key in tree.body.keys)
         and {key.value for key in tree.body.keys}=={"descr","fortran_order","shape"},
         "NPY_unique_three_literal_keys")
    header = ast.literal_eval(tree)
    need(type(header) is dict and header["descr"]==descr and header["fortran_order"] is False
         and type(header["shape"]) is tuple and header["shape"]==shape
         and all(type(v) is int for v in header["shape"]), "NPY_exact_layout")
    payload = raw[end:]
    if descr=="<f4":
        need(all(word & 0x7f800000 != 0x7f800000
                 for (word,) in struct.iter_unpack("<I",payload)), "all_saved_F32_finite")
    if descr=="<f8":
        need(all(word & 0x7ff0000000000000 != 0x7ff0000000000000
                 for (word,) in struct.iter_unpack("<Q",payload)), "all_saved_F64_finite")
    return payload


class ExposureReads(Reads):
    def selected(self, raw, inventory, layouts, checkpoint):
        need(type(raw) is bytes and len(raw) <= ARCHIVE_LIMIT and type(inventory) is set
             and 1 <= len(inventory) <= 256 and set(layouts) <= inventory, "bounded_NPZ_contract")
        self.bump("NPZ_open_attempts", 1)
        archive = primary = None
        try:
            archive = zipfile.ZipFile(io.BytesIO(raw))
            infos = archive.infolist()
            names = [item.filename for item in infos]
            need(len(infos) == len(inventory) and len(set(names)) == len(names) and set(names) == inventory,
                 "exact_NPZ_inventory_no_duplicates")
            need(sum(i.file_size for i in infos) <= PAYLOAD_LIMIT + 256*(HEADER_LIMIT+12),
                 "NPZ_declared_payload_cap")
            for info in infos:
                name, mode = info.filename, stat.S_IFMT(info.external_attr >> 16)
                need(name.endswith(".npy") and name[:-4] and name[:-4].isascii()
                     and all(c.isalnum() or c == "_" for c in name[:-4])
                     and not info.is_dir() and mode in (0, stat.S_IFREG) and not (info.flag_bits & 1)
                     and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                     and 0 <= info.compress_size <= ARCHIVE_LIMIT
                     and 0 <= info.file_size <= PAYLOAD_LIMIT + HEADER_LIMIT + 12, "ordinary_NPZ_member")
            by_name = dict(zip(names, infos))
            outputs, evidence = {}, {}
            for name in sorted(layouts):
                checkpoint()
                descr, shape = layouts[name]
                info, extent = by_name[name], (4 if descr == "<f4" else 8)*math.prod(shape)
                need(extent <= info.file_size <= extent + HEADER_LIMIT + 12, "declared_selected_NPY_extent")
                self.bump("NPY_member_read_attempts", 1)
                ticket = self.admit("NPY_uncompressed_bytes_read", info.file_size + 1, name)
                stream = member_primary = None
                complete = False
                try:
                    pieces = []
                    stream = archive.open(info)
                    while True:
                        checkpoint()
                        block = stream.read(min(1 << 20, ticket["reserved"] - ticket["returned"]))
                        self.consume(ticket, len(block))
                        if not block:
                            break
                        need(ticket["returned"] <= info.file_size, "selected_NPY_stream_extent")
                        pieces.append(block)
                    member = b"".join(pieces)
                    need(len(member) == info.file_size, "actual_selected_NPY_extent")
                    payload = npy(member, descr, shape)
                    outputs[name] = payload
                    evidence[name] = dict(npy=identity(member), payload=identity(payload),
                        dtype=descr, shape=list(shape), crc32=info.CRC, compression=info.compress_type)
                    self.bump("NPY_member_read_returned", 1)
                    complete = True
                except BaseException as error:
                    member_primary = error
                    raise
                finally:
                    error = close_preserving(stream, self.cleanup_failures, "NPY:" + name)
                    self.release(ticket, complete and error is None)
                    if member_primary is None and error is not None:
                        raise error
            self.bump("NPZ_open_returned", 1)
            return outputs, evidence
        except BaseException as error:
            primary = error
            raise
        finally:
            error = close_preserving(archive, self.cleanup_failures, "NPZ")
            if primary is None and error is not None:
                raise error
