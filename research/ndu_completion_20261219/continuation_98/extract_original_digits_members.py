import hashlib, json, lzma, os, stat, tarfile
from pathlib import Path
archive = Path("/home/qian-qi/.cache/ndu-digits-original-git-recovery-ai395-282018167c22-v1/archive_run_v1/hepta-ndu-joint-20261220.tar.xz")
out = archive.parent / "digits_members_v1"
wanted = {
 "hepta-ndu-joint-20261220/data/train.npz": [
  "train.npz",
  211074,
  "912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5"
 ],
 "hepta-ndu-joint-20261220/data/validation_inputs.npz": [
  "validation_inputs.npz",
  56461,
  "700fe7d274b8edbe973e4877106bc6b26f20476142ce50901d79a06f3da1eeb0"
 ],
 "hepta-ndu-joint-20261220/data/validation_targets.npz": [
  "validation_targets.npz",
  15613,
  "dbcc2b795b939b1521b0dd7d5d2b6b4d796614d84129873fac6bdeb57fb49942"
 ],
 "hepta-ndu-joint-20261220/data/test_inputs.npz": [
  "test_inputs.npz",
  57173,
  "ac532a4762e0f831b630e8d38462f7aacdbeed14f907d3724cea6624fbbac3bf"
 ],
 "hepta-ndu-joint-20261220/data/test_targets.npz": [
  "test_targets.npz",
  15535,
  "db01b75891df567b4b074e06beff3ca26fae4ac356a47614c26c33d1f66dbf73"
 ]
}
expected = "fcf44c688d7127e9b4605a51db3761663e6fc169346b2e89103823b06008c11b"
def signature(st):
    return tuple(getattr(st,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink"))
def write(name, data):
    fd = os.open(out/name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd,"wb") as stream:
        assert stream.write(data) == len(data)
        stream.flush()
        os.fsync(stream.fileno())
class Limited:
    def __init__(self,stream): self.stream,self.returned=stream,0
    def read(self,n):
        assert 0 <= n <= 1 << 20
        data=self.stream.read(min(n,(256<<20)+1-self.returned))
        self.returned += len(data)
        assert self.returned <= 256 << 20, "decompressed_tar_cap"
        return data
assert archive.parent.resolve(strict=True)==archive.parent
fd=os.open(archive,os.O_RDONLY|os.O_NOFOLLOW)
found={}
with os.fdopen(fd,"rb") as raw:
    before=os.fstat(raw.fileno())
    assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==9199020
    digest=hashlib.file_digest(raw,"sha256").hexdigest()
    assert digest==expected
    raw.seek(0)
    out.mkdir(mode=0o700)
    count=0
    with lzma.LZMAFile(raw,"rb") as decoded:
        limited=Limited(decoded)
        with tarfile.open(fileobj=limited,mode="r|") as tf:
            for member in tf:
                count += 1
                assert count <= 4096
                if member.name not in wanted: continue
                assert member.name not in found and member.isreg() and not member.issparse()
                name,size,digest=wanted[member.name]
                assert member.size==size
                with tf.extractfile(member) as item:
                    data=item.read(size+1)
                assert len(data)==size and hashlib.sha256(data).hexdigest()==digest
                write(name,data)
                found[member.name]=dict(path=str(out/name),bytes=size,sha256=digest)
    assert signature(before)==signature(os.fstat(raw.fileno()))
assert set(found)==set(wanted)
record=dict(schema="ndu.exact-archived-members.v1",archive=str(archive),
 archive_bytes=9199020,archive_sha256=expected,members=found,
 tar_members_visited=count,tar_uncompressed_bytes_returned=limited.returned,
 source_metadata_unchanged=True,npz_or_npy_decoding=False,model_calls=0,AD_calls=0,noise_reconstruction=False)
write("EXTRACTION_RESULT.json",(json.dumps(record,separators=(",",":"))+"\n").encode())
print(json.dumps(record,separators=(",",":")))
