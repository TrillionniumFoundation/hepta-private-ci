import gzip, hashlib, json, os, stat
source = "/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v5/build_run_v1/RESULT.json"
expected_size = 6025693
expected_sha = "fd2e634383493b093d08a1d05bd1315740102445738d65adc7763eb1db2e2bdd"
root = "/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v5/result_transport_v1"
fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW)
try:
    before = os.fstat(fd)
    assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == expected_size
    with os.fdopen(fd, "rb", closefd=False) as stream:
        raw = stream.read(expected_size + 1)
    after = os.fstat(fd)
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink")
    assert all(getattr(before, k) == getattr(after, k) for k in fields)
finally:
    os.close(fd)
assert len(raw) == expected_size and hashlib.sha256(raw).hexdigest() == expected_sha
packed = gzip.compress(raw, compresslevel=6, mtime=0)
assert len(packed) <= 2097152 and packed[:4] == b"\x1f\x8b\x08\x00"
os.mkdir(root, 0o700)
def save(name, data):
    fd = os.open(root + "/" + name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        offset = 0
        while offset < len(data):
            n = os.write(fd, data[offset:])
            assert n > 0
            offset += n
        os.fsync(fd)
    finally:
        os.close(fd)
save("RESULT.json.gz", packed)
record = dict(schema="ndu.lossless-result-transport.v1", source=source,
              source_bytes=len(raw), source_sha256=expected_sha,
              compressed_bytes=len(packed), compressed_sha256=hashlib.sha256(packed).hexdigest(),
              source_metadata_unchanged=True, source_reads=1, model_calls=0, AD_calls=0,
              transformation="gzip only; original RESULT unchanged")
save("TRANSPORT.json", (json.dumps(record, separators=(",", ":")) + "\n").encode())
print(json.dumps(record, separators=(",", ":")))
