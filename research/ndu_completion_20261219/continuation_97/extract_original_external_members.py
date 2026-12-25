import hashlib, json, lzma, os, stat, tarfile
from pathlib import Path
archive = Path("/home/qian-qi/.cache/ndu-library-archive-recovery-282018167c22-v1/Hepta_NDU_External_Writers_Raw_Run_20261220.tar.xz")
out = archive.parent / "external_members_v1"
wanted = {
 "external_writers_run/cohort/inputs.npz": ("inputs.npz", 594427, "5815b8e163dfa3f27d6bce56391cd3c5b0f19a7197798da96226bf0ec0cc193d"),
 "external_writers_run/cohort/targets.npz": ("targets.npz", 153209, "430adc4f9c81cd9db77093dd30ff61d6b4ab34c716fd55a4741be654f3f1dbbf")}
expected = "535cbc3f9bac359bdd58c9c144cfb2fcbfdf1c83b82a5087dc1e587c7d5c0583"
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
    assert stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==216375056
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
 archive_bytes=216375056,archive_sha256=expected,members=found,
 tar_members_visited=count,tar_uncompressed_bytes_returned=limited.returned,
 source_metadata_unchanged=True,npz_or_npy_decoding=False,model_calls=0,AD_calls=0,noise_reconstruction=False)
write("EXTRACTION_RESULT.json",(json.dumps(record,separators=(",",":"))+"\n").encode())
print(json.dumps(record,separators=(",",":")))
