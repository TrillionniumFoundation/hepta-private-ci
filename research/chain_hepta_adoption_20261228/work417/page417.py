"""Append-only directory reader for one approved HSD2 parallel layout, Python 3.9+."""
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

ENDS = (462, 924, 1383, 1772, 2090, 2899)
SIZES = (231, 231, 230, 195, 159, 405)
GROUP_END = (3, 4, 5, 6)
OFF = (0, 340, 436, 532, 628)
HEAD = struct.Struct(">4s32sBB")
BODY = struct.Struct(">4s32scI")
ROLES = "ABC"


def check(test, what):
    if not test:
        raise ValueError(what)


def digest(data):
    return sha256(data).digest()


def identity(prefix):
    tag, size, n, flags, whole, *ends = struct.unpack_from(">4sHBB32s6H", prefix)
    check((tag, size, n, flags, tuple(ends)) == (b"HSD2", 2899, 6, 60, ENDS), "parallel layout")
    return whole.hex()


def seal(flat, i, page, successor):
    check(len(flat) == 32 and len(successor) == (32 if i < 3 else 0), "digest widths")
    check(len(page) == OFF[i+1]-OFF[i], "page width")
    return digest(b"HMC1" + flat + bytes([i]) + page + successor)


def prepare(index, flat_hex):
    """Publisher pins the original directory and one additional commitment separately."""
    check(len(index) == OFF[-1] and digest(index).hex() == flat_hex, "flat directory")
    identity(index)
    chain = [b""] * 5
    for i in reversed(range(4)):
        chain[i] = seal(bytes.fromhex(flat_hex), i, index[OFF[i]:OFF[i+1]], chain[i+1])
    # Server catalogue contains no shares. It can seek to the end proof directly.
    return chain[0] + index + b"".join(chain[1:4]), chain[0].hex()


def query(root_hex, start, end):
    check(0 <= start < end <= 4 and len(bytes.fromhex(root_hex)) == 32, "directory range")
    return HEAD.pack(b"HMQ1", bytes.fromhex(root_hex), start, end)


def reply(stream, req):
    """Read only a contiguous group of pages and, if needed, one suffix digest."""
    tag, approved, a, b = HEAD.unpack(req)
    check(tag == b"HMQ1" and 0 <= a < b <= 4, "directory request")
    stream.seek(0)
    check(stream.read(32) == approved, "directory root")
    stream.seek(32 + OFF[a])
    data = stream.read(OFF[b]-OFF[a])
    check(len(data) == OFF[b]-OFF[a], "directory extent")
    if b < 4:
        stream.seek(32 + OFF[-1] + 32*(b-1))
        proof = stream.read(32)
        check(len(proof) == 32, "suffix seal")
        data += proof
    return HEAD.pack(b"HMR1", approved, a, b) + data


class Directory:
    def __init__(self, flat_hex, root_hex):
        self.flat = bytes.fromhex(flat_hex)
        self.root = bytes.fromhex(root_hex)
        check(len(self.flat) == len(self.root) == 32, "approved pins")
        self.expected = self.root
        self.prefix = b""
        self.count = 0
        self.receipts = []

    def request_through(self, frame):
        check(1 <= frame <= 4, "frame")
        return query(self.root.hex(), self.count, frame) if frame > self.count else None

    def accept(self, req, res):
        _, root, a, b = HEAD.unpack(req)
        check(a == self.count and req == query(self.root.hex(), a, b), "next directory interval")
        check(res[:HEAD.size] == HEAD.pack(b"HMR1", root, a, b), "reply for request")
        width = OFF[b] - OFF[a]
        proof = bytes(res[HEAD.size+width:])
        data = bytes(res[HEAD.size:HEAD.size+width])
        tip = proof
        for i in reversed(range(a,b)):
            tip = seal(self.flat, i, data[OFF[i]-OFF[a]:OFF[i+1]-OFF[a]], tip)
        check(tip == self.expected, "approved page sequence")
        updated = self.prefix + data
        identity(updated)
        if b == 4:
            check(digest(updated) == self.flat, "rebuilt HSD2 identity")
        self.prefix, self.expected, self.count = updated, proof, b
        row = dict(first=a+1, last=b, request_B=len(req), response_B=len(res), page_B=width,
                   proof_B=len(proof), wire_B=len(req)+len(res), source_read_B=32+width+len(proof))
        self.receipts.append(row)
        return row

    def part_hash(self, stripe, role):
        check(self.count > 0 and 0 <= stripe < GROUP_END[self.count-1] and 0 <= role < 3,
              "approved page needed")
        p = 52+32*(3*stripe+role)
        return self.prefix[p:p+32]


class Need(Exception):
    def __init__(self, offset, size):
        super().__init__(offset,size)
        self.offset, self.size = offset, size


class Receiver:
    """Fresh receiver, preserving the existing HSQ2/HSR2 identities and P408 read API."""
    size = 2899
    layout = "parallel"

    def __init__(self, directory):
        check(directory.count > 0, "first page required")
        self.catalog = directory
        self.total_sha256 = identity(directory.prefix)
        self.parts = [{} for _ in ENDS]
        self.ledger = dict(batches=0,request_B=0,response_B=0,payload_B=0,new_share_B=0,wire_B=0)

    def missing(self, offset, size, live=7):
        check(0 <= offset <= offset+size <= self.size and 0 <= live < 8, "logical interval")
        rows = []
        for i, (p,q) in enumerate(zip((0,)+ENDS,ENDS)):
            if size and p < offset+size and offset < q and len(self.parts[i]) < 2:
                have = sum(1 << j for j in self.parts[i])
                rows.append((i,live & ~have,2-len(self.parts[i])))
        return rows

    def request(self, role, mask):
        check(role in tuple(ROLES) and 0 < mask < 1 << GROUP_END[self.catalog.count-1],
              "request only approved rows")
        return BODY.pack(b"HSQ2",self.catalog.flat,role.encode(),mask)

    def accept(self, response, expected_request):
        tag, flat, key, mask = BODY.unpack_from(response)
        check(tag == b"HSR2" and flat == self.catalog.flat, "data response")
        check(self.request(key.decode("ascii"),mask) == expected_request, "exact request")
        j = b"ABC".index(key)
        pos = BODY.size
        pending = []
        for i, width in enumerate(SIZES):
            if mask & (1 << i):
                part = bytes(response[pos:pos+width])
                check(len(part) == width and digest(part) == self.catalog.part_hash(i,j), "received share")
                if j not in self.parts[i]:
                    pending.append((i,part))
                pos += width
        check(pos == len(response), "response width")
        for i, part in pending:
            self.parts[i][j] = part
        counts = dict(batches=1,request_B=len(expected_request),response_B=len(response),
                      payload_B=pos-BODY.size,new_share_B=sum(len(part) for _,part in pending),
                      wire_B=len(expected_request)+len(response))
        for k,v in counts.items():
            self.ledger[k] += v
        return counts

    def stripe(self,i):
        # Work on a local copy. Restore the missing share, then check every role.
        row = self.parts[i].copy()
        if len(row) == 2:
            j, = set(range(3)) - set(row)
            left, right = row.values()
            row[j] = bytes(x ^ y for x,y in zip(left,right))
        check(all(digest(row[j]) == self.catalog.part_hash(i,j) for j in range(3)), "three shares")
        raw = row[0]+row[1]
        length = ENDS[i]-(ENDS[i-1] if i else 0)
        check(raw[length:] == bytes(length % 2), "per-stripe alignment")
        return raw[:length]

    def read(self,offset,size):
        if self.missing(offset,size):
            raise Need(offset,size)
        out = bytearray()
        for i, (a,b) in enumerate(zip((0,)+ENDS,ENDS)):
            left, right = max(a,offset), min(b,offset+size)
            if left < right:
                out.extend(self.stripe(i)[left-a:right-a])
        check(len(out) == size, "range size")
        if size == self.size:
            check(self.catalog.count == 4 and digest(out).hex() == self.total_sha256, "whole archive")
        return bytes(out)

    def full(self):
        return self.read(0,self.size)


def cli(args):
    mode, *argv = args
    if mode == "pack":
        source, flat, dest = argv
        out, root = prepare(Path(source).read_bytes(), flat)
    elif mode == "request":
        root, a, b, dest = argv
        out = query(root,int(a)-1,int(b))
    elif mode == "serve":
        source, request, dest = argv
        with Path(source).open("rb", buffering=0) as stream:
            out = reply(stream,Path(request).read_bytes())
        root = out[4:36].hex()
    else:
        raise ValueError("use pack, request, serve")
    with Path(dest).open("xb") as f:
        f.write(out)
    return dict(root=root, bytes=len(out),sha256=digest(out).hex())


if __name__ == "__main__":
    print(json.dumps(cli(sys.argv[1:]),sort_keys=True))
