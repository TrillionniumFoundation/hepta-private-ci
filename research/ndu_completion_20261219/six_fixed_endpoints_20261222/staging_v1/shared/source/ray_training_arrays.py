"""Fixed original training NPZ; exact widening only, with inherited reserved-byte accounting."""
import ast
import hashlib
import io
import math
import stat
import struct
import zipfile
from baseline_io import Reads, close_preserving
from bounded_npz import identity, HEADER_LIMIT, ARCHIVE_LIMIT, PAYLOAD_LIMIT
from exact_cost import need

LAYOUTS = {"x.npy": ("<f4", (512,128)), "target.npy": ("<f4", (512,64)),
           "label.npy": ("<i8", (512,)), "id.npy": ("<i8", (512,))}


def training_npy(raw, descr, shape):
    need(type(raw) is bytes and raw[:6] == b"\x93NUMPY"
         and raw[6:8] in (b"\x01\x00", b"\x02\x00"), "training_NPY_magic")
    width = 2 if raw[6] == 1 else 4
    need(len(raw) >= 8+width and (descr,shape) in LAYOUTS.values(), "training_NPY_contract")
    length = int.from_bytes(raw[8:8+width], "little")
    end = 8+width+length
    extent = (4 if descr == "<f4" else 8)*math.prod(shape)
    need(0 < length <= HEADER_LIMIT and end+extent == len(raw)
         and raw[end-1:end] == b"\n", "training_NPY_exact_extent")
    tree = ast.parse(raw[8+width:end].decode("ascii").strip(), mode="eval")
    need(isinstance(tree.body, ast.Dict) and len(tree.body.keys) == 3
         and all(isinstance(k, ast.Constant) and type(k.value) is str for k in tree.body.keys)
         and {k.value for k in tree.body.keys} == {"descr", "fortran_order", "shape"},
         "training_NPY_unique_literal_keys")
    value = ast.literal_eval(tree)
    need(value["descr"] == descr and value["fortran_order"] is False
         and type(value["shape"]) is tuple and value["shape"] == shape
         and all(type(v) is int for v in value["shape"]), "training_NPY_exact_layout")
    return raw[end:]


class TrainingReads(Reads):
    def __init__(self, checkpoint, caps):
        super().__init__(checkpoint, caps)
        self.training = dict(header_parse_attempts=0, header_parse_returns=0,
            widen_attempts=0, widen_returns=0, float32_roundtrip_checks=0,
            row_checks_attempted=0, row_checks_returned=0, raw_members={}, converted_arrays={})

    def selected(self, raw, inventory, layouts, checkpoint):
        need(type(raw) is bytes and len(raw) <= ARCHIVE_LIMIT
             and inventory == set(LAYOUTS) and layouts == LAYOUTS,
             "only_the_original_four_training_members")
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
                    self.training["header_parse_attempts"] += 1
                    payload = training_npy(member, descr, shape)
                    self.training["header_parse_returns"] += 1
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

    def training_arrays(self, raw):
        payloads, members = self.selected(raw, set(LAYOUTS), LAYOUTS, self.checkpoint)
        self.training["raw_members"] = members
        values = {"labels.npy": payloads["label.npy"], "ids.npy": payloads["id.npy"]}
        for name in ("x.npy", "target.npy"):
            source, destination = payloads[name], bytearray()
            for offset in range(0, len(source), 4):
                if offset % 4096 == 0:
                    self.checkpoint()
                self.training["widen_attempts"] += 1
                word = source[offset:offset+4]
                value = struct.unpack("<f", word)[0]
                need(math.isfinite(value), "finite_original_F32")
                encoded = struct.pack("<d", value)
                need(struct.pack("<f", struct.unpack("<d", encoded)[0]) == word,
                     "exact_F32_to_F64_including_signed_zero")
                self.training["float32_roundtrip_checks"] += 1
                destination.extend(encoded)
                self.training["widen_returns"] += 1
            values[name] = bytes(destination)
        ids = list(struct.unpack("<512q", values["ids.npy"]))
        labels = list(struct.unpack("<512q", values["labels.npy"]))
        need(len(set(ids)) == 512 and all(0 <= v < 10 for v in labels), "training_ids_and_labels")
        row_hashes = []
        for row in range(512):
            self.checkpoint()
            self.training["row_checks_attempted"] += 1
            xraw = values["x.npy"][1024*row:1024*(row+1)]
            public = struct.unpack("<128d", xraw)
            target = struct.unpack_from("<64d", values["target.npy"], 512*row)
            need(all(0 <= v <= 1 for v in public+target)
                 and all(v in (0.0,1.0) for v in public[64:])
                 and all(mask != 0.0 or pixel == 0.0
                         for pixel,mask in zip(public[:64],public[64:],strict=True)),
                 "original_training_observation_and_target_range_no_new_normalization")
            row_hashes.append(hashlib.sha256(xraw).hexdigest())
            self.training["row_checks_returned"] += 1
        self.training["converted_arrays"] = {n: identity(v) for n,v in values.items()}
        need(self.training["header_parse_returns"] == 4
             and self.training["widen_attempts"] == self.training["widen_returns"] ==
                 self.training["float32_roundtrip_checks"] == 98304
             and self.training["row_checks_returned"] == 512, "exact_training_conversion_cost")
        return values, ids, row_hashes

    def report(self):
        return dict(super().report(), training_conversion=dict(self.training))
