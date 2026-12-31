"""Recheck archive envelopes, keeping old-volume lookups out of new-object counts."""
import argparse, base64, hashlib, io, json, pathlib, struct, zipfile, zlib

ROOT = pathlib.Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError("verification")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def xz(data):
    n = len(data)
    widths = {0:0, 1:4, 4:8, 10:32}
    def u(i):
        return struct.unpack_from("<I", data, i)[0]
    def crc(i, j):
        check(zlib.crc32(data[i:j]) == u(j))
    check(n >= 32 and n % 4 == 0 and data[:7] == b"\xfd7zXZ\0\0")
    check(data[7] in widths and data[n-4:n] == data[6:8] + b"YZ")
    crc(6, 8)
    check(zlib.crc32(data[n-8:n-2]) == u(n-12))
    index = n - 12 - 4*(1 + u(n-8))
    check(12 <= index <= n-20 and data[index] == 0)
    crc(index, n-16)
    pos = index+1
    def varint():
        nonlocal pos
        x = 0
        for j in range(8):
            b = data[pos]
            pos += 1
            x += (b & 127) << (7*j)
            if b < 128:
                check((not j or b) and x < 2**53)
                return x
        raise ValueError("varint")
    count = varint()
    check(0 < count <= 16384)
    entries = [(varint(), varint()) for j in range(count)]
    check(0 <= n-16-pos < 4 and not any(data[pos:n-16]))
    offset = 12
    for size, plain in entries:
        h, flags = 4*(1+data[offset]), data[offset+1]
        k, padding = size - h - widths[data[7]], -size % 4
        check(8 <= h <= 1024 and k > 0 and not flags & 60)
        check(offset + size + padding <= index)
        crc(offset, offset+h-4)
        pos = offset+2
        if flags & 64:
            check(varint() == k)
        if flags & 128:
            check(varint() == plain)
        for _ in range((flags & 3)+1):
            varint()
            length = varint()
            pos += length
        check(pos <= offset+h-4 and not any(data[pos:offset+h-4]))
        check(not any(data[offset+h+k:offset+h+k+padding]))
        offset += size+padding
    check(offset == index)
    return dict(blocks=count, declared=sum(p for _,p in entries), check=data[7])


def tar(data):
    check(len(data) % 512 == 0)
    i = rows = regular = body = 0
    while i+512 <= len(data) and any(data[i:i+512]):
        b = data[i:i+512]
        def octal(j, k):
            token = b[j:j+k].split(b"\0",1)[0].strip()
            check(token and all(48 <= x <= 55 for x in token))
            return int(token, 8)
        n, checksum = octal(124, 12), octal(148, 8)
        check(sum(b[:148]) + 8*32 + sum(b[156:]) == checksum)
        check(i+512+n <= len(data) and b[156] in b"\x0001234567LKxg")
        rows += 1
        regular += b[156] in (0, 48)
        body += n
        i += 512 + ((n+511)//512)*512
    check(rows > 0 and i+1024 <= len(data) and not any(data[i:]))
    return dict(entries=rows, regular=regular, payload=body)


def phase(k):
    return json.loads((ROOT / ("history_receipts_%d.json" % k)).read_bytes())


def run(ordered, raw=None):
    ids = ordered.read_bytes()
    check(sha(ids) == "64e079da337797749bebae7d3b07489f200f3aeb0819cf8333217cb7910c4259")
    data = json.loads(pathlib.Path(__file__).with_suffix(".json").read_bytes())
    before = int(phase(48)["remaining_zero_based_ledger_hex"], 16)
    known = {}
    for r in data["older_parts"]:
        i = r["i"]
        check(not ((before>>i)&1) and i not in known and ids[20*i:20*i+20].hex() == r["oid"])
        known[i] = r["n"], r["sha"]
    g = data["split_origin"]
    measured = [i for i in g["indices"] if i in known]
    check(len(measured) == len(set(measured)) == g["measured_in_batch"] == 46)
    check(set(g["indices"]) - set(measured) == {g["gap_index"]})
    check(sum(known[i][0] for i in measured) + g["declared_missing"]["n"] == g["declared_total"])
    row = struct.Struct(">HI32s")
    seen, levels = set(), {}
    for tag, groups in data["batches"].items():
        batch = phase(int(tag))
        z = zlib.decompressobj()
        body = z.decompress(base64.b64decode(batch["witness_zlib_base64"], validate=True), 44762*row.size + 1)
        check(z.eof and not z.unconsumed_tail and not z.unused_data and sha(body) == batch["record_content_sha256"])
        for i,n,digest in row.iter_unpack(body):
            check(i not in known and (before>>i)&1)
            known[i] = n, digest.hex()
        for r in groups:
            ix = r["indices"]
            check(len(ix) == len(set(ix)) and not (seen & set(ix)))
            seen.update(ix)
            check(all(i in known for i in ix) and sum(known[i][0] for i in ix) == r["bytes"])
            status = r["status"]
            levels[status] = levels.get(status, 0) + 1
            if raw is None:
                continue
            oversize = r["bytes"] > 32*1024*1024
            check(r["bytes"] > 0 and oversize == (status == "limit"))
            content = bytearray()
            for i in ix:
                n, digest = known[i]
                oid = ids[20*i:20*i+20].hex()
                p = raw/oid
                check(p.is_file() and not p.is_symlink() and p.stat().st_size == n)
                buf = p.read_bytes()
                check(sha(buf) == digest and hashlib.sha1(("blob %d\0"%n).encode()+buf).hexdigest() == oid)
                if not oversize:
                    content.extend(buf)
            if oversize:
                continue
            check(sha(content) == r["sha256"])
            if status in ("xz_envelope", "tar_envelope"):
                meta = xz(content) if status == "xz_envelope" else tar(content)
                check(all(r[k] == v for k,v in meta.items()))
            elif status == "gzip_checked":
                z = zlib.decompressobj(31)
                out = z.decompress(content, 64*1024*1024+1)
                check(z.eof and not z.unused_data and not z.unconsumed_tail and len(out) == r["decoded"])
            elif status == "zip_checked":
                with zipfile.ZipFile(io.BytesIO(content)) as zf:
                    files = zf.infolist()
                    check(0 < len(files) <= 12000)
                    check(sum(not m.is_dir() for m in files) == r["members"])
                    check(sum(m.file_size for m in files) == r["decoded"] <= 64*1024*1024)
                    for m in files:
                        check(0 <= m.file_size <= 32*1024*1024 and m.compress_type in (0,8))
                        with zf.open(m) as stream:
                            b = stream.read(m.file_size+1)
                        check(len(b) == m.file_size and zlib.crc32(b) == m.CRC)
            else:
                check(status == "unverified")
    return dict(levels=levels, unique_parts=len(seen), previous=len(data["older_parts"]),
                raw_rechecked=raw is not None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ordered_ids", type=pathlib.Path)
    parser.add_argument("--raw", type=pathlib.Path)
    args = parser.parse_args()
    print(json.dumps(run(args.ordered_ids, args.raw), sort_keys=True))
