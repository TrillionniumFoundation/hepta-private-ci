"""Offline two-of-three range reads for one pinned 2,899-byte HRS1 archive."""
import hashlib
import json
from pathlib import Path
import struct
import sys

ARCHIVE_SHA256 = "56462b74c26ca0c743c659c6f23aa8470e81aa5fdcce102b83d701d8e936e826"
SIZE, WIDTH, COUNT, SHARE = 2899, 116, 25, 58
ROLES = "ABC"
ALL = (1 << COUNT) - 1
INDEX = struct.Struct(">4sHH32s")
BUNDLE = struct.Struct(">4s32sc")
FRAME = struct.Struct(">4s32scI")


def check(condition, label):
    if not condition:
        raise ValueError(label)


def digest(raw):
    return hashlib.sha256(raw).digest()


def stats(raw):
    return {"bytes": len(raw), "sha256": digest(raw).hex()}


def save(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
    return stats(raw)


def xor(a, b):
    check(len(a) == len(b) == SHARE, "share width")
    return bytes(x ^ y for x, y in zip(a, b))


def slots(mask):
    check(type(mask) is int and 0 < mask <= ALL, "stripe mask")
    return [i for i in range(COUNT) if mask & (1 << i)]


def pack(archive):
    """Return directory bytes and {role: package bytes}; one zero after the tail."""
    check(len(archive) == SIZE and digest(archive).hex() == ARCHIVE_SHA256, "archive pin")
    full = archive + b"\0"
    rows = []
    for i in range(0, len(full), WIDTH):
        a, b = full[i:i+SHARE], full[i+SHARE:i+WIDTH]
        rows.append((a, b, xor(a, b)))
    directory = INDEX.pack(b"HSD1", SIZE, WIDTH, digest(archive))
    directory += b"".join(digest(part) for row in rows for part in row)
    root = digest(directory)
    packages = {r: BUNDLE.pack(b"HSP1", root, r.encode()) + b"".join(row[j] for row in rows)
                for j, r in enumerate(ROLES)}
    return directory, packages


def request(root, role, mask):
    slots(mask)
    check(role in tuple(ROLES) and len(root) == 32, "request role or directory")
    return FRAME.pack(b"HSQ1", root, role.encode(), mask)


def package_header(package):
    check(len(package) == BUNDLE.size + COUNT * SHARE, "package length")
    tag, root, key = BUNDLE.unpack_from(package)
    check(tag == b"HSP1" and key in b"ABC", "package header")
    return root, key.decode("ascii")


def serve(package, query):
    """The only provider inputs are one role package and a single request frame."""
    root, role = package_header(package)
    tag, expected, key, mask = FRAME.unpack(query)
    check(tag == b"HSQ1" and expected == root and key == role.encode(), "request identity")
    body = memoryview(package)[BUNDLE.size:]
    selected = b"".join(body[i*SHARE:(i+1)*SHARE] for i in slots(mask))
    return FRAME.pack(b"HSR1", root, key, mask) + selected


class Need(Exception):
    def __init__(self, offset, size):
        super().__init__(offset, size)
        self.offset, self.size = offset, size


class Receiver:
    """One approved directory, mergeable replies and an in-memory share cache."""
    def __init__(self, index_bytes, index_sha256_hex):
        self.root = digest(index_bytes)
        check(self.root.hex() == index_sha256_hex, "directory pin")
        check(len(index_bytes) == INDEX.size + 3 * COUNT * 32, "directory size")
        tag, self.size, width, archive = INDEX.unpack_from(index_bytes)
        self.total_sha256 = self.sha256 = archive.hex()
        check((tag, self.size, width, self.total_sha256) ==
              (b"HSD1", SIZE, WIDTH, ARCHIVE_SHA256), "layout and archive identity")
        data = bytes(index_bytes[INDEX.size:])
        self.hashes = [[data[k:k+32] for k in range(i, i+96, 32)]
                       for i in range(0, len(data), 96)]
        self._held = [{} for _ in range(COUNT)]
        self.ledger = {"batches": 0, "request_B": 0, "response_B": 0,
                       "payload_B": 0, "new_share_B": 0, "wire_B": 0}

    def request(self, role, mask):
        return request(self.root, role, mask)

    def accept(self, response, expected_request=None):
        tag, root, key, mask = FRAME.unpack_from(response)
        check(tag == b"HSR1" and root == self.root and key in b"ABC", "response identity")
        role = key.decode("ascii")
        query = self.request(role, mask)
        if expected_request is not None:
            check(query == expected_request, "matching request")
        indices = slots(mask)
        check(len(response) == FRAME.size + len(indices)*SHARE, "response length")
        j = ROLES.index(role)
        pending = []
        for k, i in enumerate(indices):
            pos = FRAME.size + k*SHARE
            blob = bytes(response[pos:pos+SHARE])
            check(digest(blob) == self.hashes[i][j], "received share")
            if j not in self._held[i]:
                pending.append((i, blob))
        for i, blob in pending:
            self._held[i][j] = blob
        costs = dict(batches=1, request_B=len(query), response_B=len(response),
                     payload_B=len(indices)*SHARE, new_share_B=len(pending)*SHARE,
                     wire_B=len(query)+len(response))
        for name, value in costs.items():
            self.ledger[name] += value
        return dict(role=role, mask=mask, **costs)

    def _range(self, offset, size):
        check(type(offset) is int and type(size) is int and
              0 <= offset <= self.size and 0 <= size <= self.size-offset, "range")
        if not size:
            return range(0)
        return range(offset//WIDTH, 1+(offset+size-1)//WIDTH)

    def missing(self, offset, size, live=7):
        """Return (stripe id, possible uncached live roles, additional roles needed)."""
        check(type(live) is int and 0 <= live <= 7, "live roles")
        work = []
        for i in self._range(offset, size):
            row = self._held[i]
            if len(row) < 2:
                have = sum(1 << j for j in row)
                work.append((i, live & ~have, 2-len(row)))
        return work

    def _stripe(self, i):
        data = self._held[i]
        a = data[0] if 0 in data else xor(data[1], data[2])
        b = data[1] if 1 in data else xor(data[0], data[2])
        check([digest(x) for x in (a, b, xor(a, b))] == self.hashes[i], "reconstructed shares")
        if i == COUNT-1:
            check(b[-1] == 0, "alignment")
        return a + b

    def read(self, offset, size):
        if self.missing(offset, size):
            raise Need(offset, size)
        parts = b"".join(self._stripe(i) for i in self._range(offset, size))
        start = offset % WIDTH
        out = parts[start:start+size]
        check(len(out) == size, "read size")
        if size == self.size:
            check(digest(out).hex() == self.total_sha256, "whole archive")
        return out

    def full(self):
        return self.read(0, self.size)


def cli(args):
    mode, *argv = args
    if mode == "pack":
        path, directory = argv
        index, packages = pack(Path(path).read_bytes())
        base = Path(directory)
        base.mkdir()
        return {"index": save(base/"index.bin", index),
                "packages": {r: save(base/(r+".pkg"), p) for r, p in packages.items()},
                "archive_sha256": ARCHIVE_SHA256}
    if mode == "request":
        index, pin, role, mask, output = argv
        receiver = Receiver(Path(index).read_bytes(), pin)
        return save(output, receiver.request(role, int(mask, 0)))
    if mode == "serve":
        path, query, output = argv
        package = Path(path).read_bytes()
        root, role = package_header(package)
        if query.startswith(("0x", "0X")) or query.isdecimal():
            query = request(root, role, int(query, 0))
        else:
            query = Path(query).read_bytes()
        response = serve(package, query)
        return {"request": stats(query), "response": save(output, response),
                "role": role, "mask": FRAME.unpack(query)[3],
                "payload_B": len(response)-FRAME.size, "wire_B": len(response)+len(query),
                "package": stats(package)}
    if mode == "receive":
        index, pin, offset, size, output, *files = argv
        check(len(files) % 2 == 0, "request/response file pairs")
        receiver = Receiver(Path(index).read_bytes(), pin)
        for query, reply in zip(files[::2], files[1::2]):
            receiver.accept(Path(reply).read_bytes(), Path(query).read_bytes())
        out = receiver.read(int(offset), int(size))
        return {"result": save(output, out), "ledger": receiver.ledger}
    raise ValueError("expected pack, request, serve or receive")


if __name__ == "__main__":
    print(json.dumps(cli(sys.argv[1:]), sort_keys=True))
