"""Check joined fragments without extracting files or adding objects to the ledger."""
import argparse, base64, hashlib, io, json, pathlib, stat, struct, zipfile, zlib


def check(ok):
    if not ok:
        raise ValueError("verification")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decoded(raw, group):
    if group["status"] == "gzip_checked":
        z = zlib.decompressobj(31)
        data = z.decompress(raw, 64*1024*1024 + 1)
        check(z.eof and not z.unconsumed_tail and not z.unused_data)
        check(len(data) == group["decoded"] <= 64*1024*1024)
        return
    check(group["status"] == "zip_checked")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries = z.infolist()
        check(0 < len(entries) <= 12000)
        check(sum(not m.is_dir() for m in entries) == group["members"])
        check(sum(m.file_size for m in entries) == group["decoded"] <= 64*1024*1024)
        names = set()
        for m in entries:
            check(m.filename not in names and ".." not in m.filename.split("/"))
            check(not m.filename.startswith("/") and "\\" not in m.filename)
            check(not stat.S_ISLNK(m.external_attr >> 16))
            check(m.file_size <= 32*1024*1024 and m.compress_type in (0, 8) and not m.flag_bits & 1)
            names.add(m.filename)
            with z.open(m) as f:
                body = f.read(m.file_size+1)
            check(len(body) == m.file_size and zlib.crc32(body) == m.CRC)


def run(root, ordered_ids, batch, groups):
    ids = ordered_ids.read_bytes()
    check(sha(ids) == "64e079da337797749bebae7d3b07489f200f3aeb0819cf8333217cb7910c4259")
    row = struct.Struct(">HI32s")
    witness = base64.b64decode(batch["witness_zlib_base64"], validate=True)
    z = zlib.decompressobj()
    raw = z.decompress(witness, 44762*row.size + 1)
    check(z.eof and not z.unconsumed_tail and not z.unused_data)
    check(sha(raw) == batch["record_content_sha256"])
    records = {i:(n, h) for i,n,h in row.iter_unpack(raw)}
    check(len(records) == batch["added"])
    seen = set()
    successes = 0
    for group in groups:
        ix = group["indices"]
        check(group["first"] in (0, 1) and len(ix) >= 2 and len(set(ix)) == len(ix))
        check(not (seen & set(ix)) and all(i in records for i in ix))
        seen.update(ix)
        check(sum(records[i][0] for i in ix) == group["bytes"])
        if group["status"] not in ("zip_checked", "gzip_checked"):
            continue
        check(group["bytes"] <= 32*1024*1024)
        successes += 1
        if root is None:
            continue
        data = bytearray()
        for i in ix:
            n, digest = records[i]
            oid = ids[i*20:(i+1)*20].hex()
            p = root/oid
            check(p.is_file() and not p.is_symlink() and p.stat().st_size == n)
            raw = p.read_bytes()
            check(hashlib.sha256(raw).digest() == digest)
            check(hashlib.sha1(("blob %d\0" % n).encode() + raw).hexdigest() == oid)
            data.extend(raw)
        check(sha(data) == group["sha256"])
        decoded(data, group)
    return {"groups":len(groups), "verified_groups":successes, "fragments":len(seen), "raw_rechecked":root is not None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ordered_ids", type=pathlib.Path)
    parser.add_argument("--raw", type=pathlib.Path)
    args = parser.parse_args()
    here = pathlib.Path(__file__).resolve()
    batch = json.loads(here.with_name("history_receipts_48.json").read_bytes())
    groups = json.loads(here.with_suffix(".json").read_bytes())
    print(json.dumps(run(args.raw, args.ordered_ids, batch, groups), sort_keys=True))
