"""Frame-aligned, variable-width two-of-three retrieval for a pinned HRS1 archive."""
import hashlib
import json
from pathlib import Path
import struct
import sys

ARCHIVE_SHA256 = "56462b74c26ca0c743c659c6f23aa8470e81aa5fdcce102b83d701d8e936e826"
SIZE, ENDS = 2899, (1383, 1772, 2090, 2899)
LAYOUTS = {"compact": ENDS, "parallel": (462, 924) + ENDS}
ROLES = "ABC"
INDEX = struct.Struct(">4sHBB32s")
BUNDLE = struct.Struct(">4s32scBB")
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
    check(len(a) == len(b) > 0, "share width")
    return bytes(x ^ y for x, y in zip(a, b))


def slots(mask, count):
    check(type(mask) is int and 0 < mask < (1 << count), "stripe mask")
    return [i for i in range(count) if mask & (1 << i)]


def lengths(ends):
    return tuple((end-start+1)//2 for start, end in zip((0,)+ends, ends))


def geometry(ends):
    flags = sum(1 << i for i, pos in enumerate(ends) if pos in ENDS)
    return len(ends), flags, struct.pack(">%dH" % len(ends), *ends)


def parse_cuts(raw, start, count, flags):
    cuts = struct.unpack_from(">%dH" % count, raw, start)
    check(cuts in LAYOUTS.values() and geometry(cuts)[1] == flags, "supported frame layout")
    return cuts, start + 2*count


def pack(archive, layout="compact"):
    check(len(archive) == SIZE and digest(archive).hex() == ARCHIVE_SHA256, "archive pin")
    fmt, frames, rates = struct.unpack_from(">4sIH", archive)
    offsets = struct.unpack_from(">4I", archive, 10+rates)
    check((fmt, frames, rates) == (b"HRS1",4,896) and offsets[0] == 0 and
          tuple(922+x for x in offsets[1:]) == ENDS[:-1], "HRS1 frame index")
    cuts = LAYOUTS[layout]
    count, flags, table = geometry(cuts)
    rows = []
    start = 0
    for end, width in zip(cuts, lengths(cuts)):
        data = archive[start:end]
        data += bytes(len(data) % 2)
        a, b = data[:width], data[width:]
        rows.append((a, b, xor(a, b)))
        start = end
    directory = INDEX.pack(b"HSD2", SIZE, count, flags, digest(archive)) + table
    directory += b"".join(digest(part) for row in rows for part in row)
    root = digest(directory)
    packages = {r: BUNDLE.pack(b"HSP2", root, r.encode(), count, flags) + table +
                b"".join(row[j] for row in rows) for j, r in enumerate(ROLES)}
    return directory, packages


def request(root, role, mask, count):
    slots(mask, count)
    check(role in tuple(ROLES) and len(root) == 32, "request role or directory")
    return FRAME.pack(b"HSQ2", root, role.encode(), mask)


def package_header(package):
    tag, root, key, count, flags = BUNDLE.unpack_from(package)
    check(tag == b"HSP2" and key in b"ABC", "package header")
    ends, start = parse_cuts(package, BUNDLE.size, count, flags)
    sizes = lengths(ends)
    check(len(package) == start+sum(sizes), "package length")
    return root, key.decode("ascii"), sizes, start


def serve(package, query):
    """A provider needs no directory, peer bundle or original archive."""
    root, role, sizes, pos = package_header(package)
    tag, expected, key, mask = FRAME.unpack(query)
    check(tag == b"HSQ2" and expected == root and key == role.encode(), "request identity")
    wanted = slots(mask, len(sizes))
    selected = []
    for i, width in enumerate(sizes):
        if i in wanted:
            selected.append(package[pos:pos+width])
        pos += width
    return FRAME.pack(b"HSR2", root, key, mask) + b"".join(selected)


class Need(Exception):
    def __init__(self, offset, size):
        super().__init__(offset, size)
        self.offset, self.size = offset, size


class Receiver:
    """One approved directory, mergeable replies and an in-memory share cache."""
    def __init__(self, index_bytes, index_sha256_hex):
        self.root = digest(index_bytes)
        check(self.root.hex() == index_sha256_hex, "directory pin")
        tag, self.size, count, flags, archive = INDEX.unpack_from(index_bytes)
        self.total_sha256 = self.sha256 = archive.hex()
        check((tag, self.size, self.total_sha256) == (b"HSD2", SIZE, ARCHIVE_SHA256),
              "archive identity")
        self.cuts, start = parse_cuts(index_bytes, INDEX.size, count, flags)
        self.layout = next(name for name, ends in LAYOUTS.items() if ends == self.cuts)
        self.widths = lengths(self.cuts)
        self.starts = (0,) + self.cuts[:-1]
        data = bytes(index_bytes[start:])
        check(len(data) == 96*count, "directory length")
        self.hashes = [[data[k:k+32] for k in range(i, i+96, 32)]
                       for i in range(0, len(data), 96)]
        self._held = [{} for _ in self.cuts]
        self.ledger = {"batches": 0, "request_B": 0, "response_B": 0,
                       "payload_B": 0, "new_share_B": 0, "wire_B": 0}

    def request(self, role, mask):
        return request(self.root, role, mask, len(self.cuts))

    def accept(self, response, expected_request=None):
        tag, root, key, mask = FRAME.unpack_from(response)
        check(tag == b"HSR2" and root == self.root and key in b"ABC", "response identity")
        role = key.decode("ascii")
        query = self.request(role, mask)
        if expected_request is not None:
            check(query == expected_request, "matching request")
        indices = slots(mask, len(self.cuts))
        payload = sum(self.widths[i] for i in indices)
        check(len(response) == FRAME.size + payload, "response length")
        j = ROLES.index(role)
        pending = []
        pos = FRAME.size
        for i in indices:
            width = self.widths[i]
            blob = bytes(response[pos:pos+width])
            pos += width
            check(digest(blob) == self.hashes[i][j], "received share")
            if j not in self._held[i]:
                pending.append((i, blob))
        for i, blob in pending:
            self._held[i][j] = blob
        costs = dict(batches=1, request_B=len(query), response_B=len(response),
                     payload_B=payload, new_share_B=sum(len(v) for _, v in pending),
                     wire_B=len(query)+len(response))
        for name, value in costs.items():
            self.ledger[name] += value
        return dict(role=role, mask=mask, **costs)

    def _range(self, offset, size):
        check(type(offset) is int and type(size) is int and
              0 <= offset <= self.size and 0 <= size <= self.size-offset, "range")
        return [i for i, (lo, hi) in enumerate(zip(self.starts, self.cuts))
                if size and lo < offset+size and offset < hi]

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
        used = self.cuts[i] - self.starts[i]
        data = a + b
        check(data[used:] == bytes(used % 2), "alignment")
        return data[:used]

    def read(self, offset, size):
        if self.missing(offset, size):
            raise Need(offset, size)
        out = b"".join(self._stripe(i)[max(0,offset-self.starts[i]):offset+size-self.starts[i]]
                       for i in self._range(offset, size))
        check(len(out) == size, "read size")
        if size == self.size:
            check(digest(out).hex() == self.total_sha256, "whole archive")
        return out

    def full(self):
        return self.read(0, self.size)


def cli(args):
    mode, *argv = args
    if mode == "pack":
        path, directory, *layout = argv
        index, packages = pack(Path(path).read_bytes(), *layout)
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
        root, role, sizes, _ = package_header(package)
        if query.startswith(("0x", "0X")) or query.isdecimal():
            query = request(root, role, int(query, 0), len(sizes))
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
