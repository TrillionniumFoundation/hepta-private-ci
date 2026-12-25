"""Source only: bounded whole-file identity, strict NPY and a closed NPZ member inventory."""
import ast
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import struct
import zipfile
from diagnosis_math import need

HEADER_LIMIT, ARCHIVE_LIMIT, PAYLOAD_LIMIT = 2048, 1 << 27, 1 << 26
STAT_FIELDS = ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def read_pinned(path, pin, work, checkpoint, limit=ARCHIVE_LIMIT):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path
         and type(pin) is dict and set(pin) == {"bytes","sha256"}
         and type(pin["bytes"]) is int and 0 <= pin["bytes"] <= limit
         and type(pin["sha256"]) is str and len(pin["sha256"]) == 64,
         "bounded_canonical_input_pin")
    checkpoint()
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == pin["bytes"],
         "ordinary_single_link_pinned_input")
    work.bump("input_file_read_attempts",1)
    chunks, size = [], 0
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as stream:
        opened = os.fstat(stream.fileno())
        need(all(getattr(before,k)==getattr(opened,k) for k in STAT_FIELDS), "opened_same_pinned_inode")
        while True:
            checkpoint()
            block = stream.read(min(1 << 20,limit+1-size))
            if not block:
                break
            size += len(block)
            work.bump("input_bytes_read",len(block))
            need(size <= limit, "input_read_cap")
            chunks.append(block)
        after_fd = os.fstat(stream.fileno())
    after = path.lstat()
    need(all(getattr(before,k)==getattr(after,k)==getattr(after_fd,k) for k in STAT_FIELDS),
         "input_unchanged_during_complete_read")
    raw = b"".join(chunks)
    need(identity(raw)==pin, "complete_input_byte_identity")
    work.bump("input_file_read_returned",1)
    return raw


def read_json(path, pin, work, checkpoint, limit=1 << 24):
    raw = read_pinned(path,pin,work,checkpoint,limit)
    def pairs(items):
        answer = {}
        for key,value in items:
            need(type(key) is str and key not in answer, "unique_JSON_keys")
            answer[key] = value
        return answer
    def bad_number(value):
        raise ValueError("nonfinite_JSON_number:"+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad_number)


def npy(raw, descr, shape):
    need(type(raw) is bytes and raw[:6]==b"\x93NUMPY"
         and raw[6:8] in (b"\x01\x00",b"\x02\x00"), "NPY_magic_version")
    width = 2 if raw[6]==1 else 4
    need(len(raw)>=8+width, "NPY_length_prefix")
    length = int.from_bytes(raw[8:8+width],"little")
    end = 8+width+length
    need(descr in ("<f8","<i8","<u8") and type(shape) is tuple
         and all(type(v) is int and v>=0 for v in shape), "fixed_NPY_contract")
    extent = 8*math.prod(shape)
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
    if descr=="<f8":
        need(all(word & 0x7ff0000000000000 != 0x7ff0000000000000
                 for (word,) in struct.iter_unpack("<Q",payload)), "all_saved_F64_finite")
    return payload


def selected(raw, inventory, layouts, work, checkpoint, allow_dotted=False):
    need(type(raw) is bytes and len(raw)<=ARCHIVE_LIMIT and type(inventory) is set
         and 1<=len(inventory)<=256 and set(layouts)<=inventory and type(allow_dotted) is bool,
         "bounded_NPZ_contract")
    work.bump("NPZ_open_attempts",1)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = [item.filename for item in infos]
        need(len(infos)==len(inventory) and len(set(names))==len(names) and set(names)==inventory,
             "exact_NPZ_inventory_no_duplicates")
        need(sum(i.file_size for i in infos)<=PAYLOAD_LIMIT+256*(HEADER_LIMIT+12),
             "NPZ_declared_payload_cap")
        for info in infos:
            name = info.filename
            mode = stat.S_IFMT(info.external_attr>>16)
            need(name.endswith(".npy") and name[:-4] and name[:-4].isascii()
                 and all(c.isalnum() or c=="_" or (allow_dotted and c==".") for c in name[:-4])
                 and all(name_part for name_part in name[:-4].split("."))
                 and not info.is_dir() and mode in (0,stat.S_IFREG)
                 and not (info.flag_bits&1)
                 and info.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
                 and 0<=info.compress_size<=ARCHIVE_LIMIT
                 and 0<=info.file_size<=PAYLOAD_LIMIT+HEADER_LIMIT+12, "ordinary_NPZ_member")
        by_name = dict(zip(names,infos))
        outputs, evidence = {}, {}
        for name in sorted(layouts):
            checkpoint()
            descr,shape = layouts[name]
            info,extent = by_name[name],8*math.prod(shape)
            need(extent<=info.file_size<=extent+HEADER_LIMIT+12, "declared_selected_NPY_extent")
            work.bump("NPY_member_read_attempts",1)
            with archive.open(info) as stream:
                member = stream.read(extent+HEADER_LIMIT+13)
                work.bump("NPY_uncompressed_bytes_read",len(member))
                need(stream.read(1)==b"", "selected_NPY_stream_EOF")
            need(len(member)==info.file_size, "actual_selected_NPY_extent")
            payload = npy(member,descr,shape)
            outputs[name] = payload
            evidence[name] = dict(npy=identity(member),payload=identity(payload),
                dtype=descr,shape=list(shape),crc32=info.CRC,compression=info.compress_type)
            work.bump("NPY_member_read_returned",1)
    work.bump("NPZ_open_returned",1)
    return outputs,evidence


def integers(payload):
    return [value for (value,) in struct.iter_unpack("<q",payload)]


def hexwords(payload):
    return [value.hex() for (value,) in struct.iter_unpack("<d",payload)]
