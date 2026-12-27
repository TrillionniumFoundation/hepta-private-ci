"""Fixed bounded zlib6 records. Application transport; no scientific kernel calls."""
import hashlib
import json
import struct
import zlib

MAGIC = b"HEPTA_Z6_FRAMES_V1\n"
PHYSICAL_CAP = 4 << 20
HEADER_CAP = 2048
MAX_MEMBERS = 512


def need(condition, rule):
    if not condition:
        raise ValueError(rule)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate frame header key")
        result[key] = value
    return result


def hex64(value):
    return type(value) is str and len(value) == 64 and set(value) <= set("0123456789abcdef")


def logical_name(value):
    return (type(value) is str and 1 <= len(value) <= 256
            and not value.startswith("/") and "\\" not in value and "\x00" not in value
            and all(part not in ("", ".", "..") for part in value.split("/")))


def decode_record(header_raw, compressed, expected, member_cap, remaining, work):
    need(type(header_raw) is bytes and 0 < len(header_raw) <= HEADER_CAP,
         "bounded exact frame header")
    header = json.loads(header_raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite header")))
    need(type(header) is dict and set(header) == {"name","bytes","sha256","zbytes","zsha256"},
         "exact zlib6 frame fields")
    name, size = header["name"], header["bytes"]
    need(logical_name(name) and name in expected, "declared original logical member")
    need(type(size) is int and 0 < size < member_cap and size < remaining
         and type(header["zbytes"]) is int and 0 < header["zbytes"] <= PHYSICAL_CAP
         and len(compressed) == header["zbytes"]
         and hex64(header["sha256"]) and hex64(header["zsha256"]),
         "bounded decompression plus one-byte rejection sentinel")
    need({"bytes":size,"sha256":header["sha256"]} == expected[name]
         and pin(compressed)["sha256"] == header["zsha256"],
         "original logical pin and complete compressed pin")
    work["decompression_attempts"] = work.get("decompression_attempts",0) + 1
    decoder = zlib.decompressobj()
    raw = decoder.decompress(compressed, size + 1)
    work["decompressed_returned_bytes"] = work.get("decompressed_returned_bytes",0) + len(raw)
    need(len(raw) == size and decoder.eof and not decoder.unused_data
         and not decoder.unconsumed_tail, "exact bounded single-stream decompression")
    need(pin(raw) == expected[name], "complete original uncompressed byte identity")
    work["decompression_returns"] = work.get("decompression_returns",0) + 1
    return name, raw, header


def decode_archive(raw, expected, member_cap, total_cap, tick, work):
    need(type(raw) is bytes and len(MAGIC) < len(raw) <= PHYSICAL_CAP
         and raw.startswith(MAGIC), "whole bounded application container")
    need(type(expected) is dict and 0 < len(expected) <= MAX_MEMBERS,
         "fixed logical inventory")
    result, position, total = {}, len(MAGIC), 0
    while position < len(raw):
        tick()
        need(len(result) < len(expected) and position + 4 <= len(raw),
             "bounded frame count and complete header length")
        header_size = struct.unpack(">I",raw[position:position+4])[0]
        position += 4
        need(0 < header_size <= HEADER_CAP and position + header_size <= len(raw),
             "complete bounded header")
        header_raw = raw[position:position+header_size]
        position += header_size
        head = json.loads(header_raw, object_pairs_hook=unique,
            parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite header")))
        need(type(head) is dict and type(head.get("zbytes")) is int
             and 0 < head["zbytes"] <= PHYSICAL_CAP
             and position + head["zbytes"] <= len(raw), "complete bounded compressed payload")
        compressed = raw[position:position+head["zbytes"]]
        position += head["zbytes"]
        name, member, _ = decode_record(header_raw, compressed, expected,
                                        member_cap, total_cap-total, work)
        need(name not in result, "unique logical member")
        result[name] = member
        total += len(member)
    need(position == len(raw) and set(result) == set(expected) and total < total_cap,
         "complete exact logical inventory, no trailing data")
    work["complete_archives"] = work.get("complete_archives",0) + 1
    work["verified_logical_members"] = work.get("verified_logical_members",0) + len(result)
    return result


def encode_frame(name, raw, member_cap, work):
    """One fixed codec; callers reserve physical space before appending this result."""
    need(logical_name(name) and type(raw) is bytes and 0 < len(raw) < member_cap,
         "bounded exact logical output")
    work["compression_attempts"] = work.get("compression_attempts",0) + 1
    compressed = zlib.compress(raw, level=6)
    work["compression_input_bytes"] = work.get("compression_input_bytes",0) + len(raw)
    work["compression_output_bytes"] = work.get("compression_output_bytes",0) + len(compressed)
    need(0 < len(compressed) <= PHYSICAL_CAP, "fixed codec output fits physical ceiling")
    original, stored = pin(raw), pin(compressed)
    header = {"name":name,**original,"zbytes":len(compressed),"zsha256":stored["sha256"]}
    header_raw = canonical(header)
    need(len(header_raw) <= HEADER_CAP, "bounded canonical frame header")
    work["compression_returns"] = work.get("compression_returns",0) + 1
    return struct.pack(">I",len(header_raw)) + header_raw + compressed, header


class IndexedArchive:
    """Index a fresh physical read; expand each declared member at most once."""
    def __init__(self, raw, expected, member_cap, total_cap, tick, work):
        need(type(raw) is bytes and len(MAGIC) < len(raw) <= PHYSICAL_CAP
             and raw.startswith(MAGIC), "bounded indexed application container")
        need(type(expected) is dict and 0 < len(expected) <= MAX_MEMBERS,
             "fixed indexed inventory")
        self.raw, self.expected, self.member_cap = raw, expected, member_cap
        self.total_cap, self.tick, self.work = total_cap, tick, work
        self.index, self.reads = {}, {}
        position, total = len(MAGIC), 0
        while position < len(raw):
            tick()
            need(len(self.index) < len(expected) and position+4 <= len(raw),
                 "bounded complete index entry")
            size = struct.unpack(">I",raw[position:position+4])[0]
            position += 4
            need(0 < size <= HEADER_CAP and position+size <= len(raw), "bounded index header")
            header_start, header_end = position, position+size
            header = json.loads(raw[header_start:header_end],object_pairs_hook=unique,
                parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite header")))
            position = header_end
            need(type(header) is dict and set(header) ==
                 {"name","bytes","sha256","zbytes","zsha256"}, "exact indexed header")
            name, count, zcount = header["name"],header["bytes"],header["zbytes"]
            need(logical_name(name) and name in expected and name not in self.index
                 and type(count) is int and 0 < count < member_cap
                 and type(zcount) is int and 0 < zcount <= PHYSICAL_CAP
                 and position+zcount <= len(raw)
                 and {"bytes":count,"sha256":header["sha256"]} == expected[name]
                 and hex64(header["zsha256"]), "bounded original indexed member")
            total += count
            need(total < total_cap, "indexed aggregate decoded limit")
            self.index[name] = (header_start,header_end,position,position+zcount)
            position += zcount
        need(position == len(raw) and set(self.index) == set(expected),
             "exact indexed namespace with no trailing bytes")
        self.total_bytes = total

    def read(self, name):
        self.tick()
        need(name in self.index and name not in self.reads, "one fresh logical read per phase")
        a,b,c,d = self.index[name]
        returned_name, value, _ = decode_record(
            self.raw[a:b],self.raw[c:d],self.expected,self.member_cap,
            self.total_cap,self.work)
        need(returned_name == name, "indexed name identity")
        self.reads[name] = pin(value)
        return value

    def complete(self):
        need(self.reads == self.expected, "all indexed original bytes actually expanded and verified")
        return {"members":len(self.reads),"bytes":self.total_bytes,"complete":True}
