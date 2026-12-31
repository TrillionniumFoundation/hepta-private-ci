"""Optional level check on post-37 aggregate receipts. No text is printed from payloads."""
import zipfile,io
import hashlib,pathlib,json,base64,zlib,struct,sys
from collections import Counter
ROW=struct.Struct(">HI32s")
CODES={"I":"identity","L":"json_lines","J":"json_structure","G":"gzip_checked","Z":"zip_checked"}
def check(ok):
    if not ok:raise ValueError("verification")
def sha(x):return hashlib.sha256(x).hexdigest()
def stable(x):return sha(json.dumps(x,separators=(",",":")).encode())
def run(root,ordered,receipts):
    data=ordered.read_bytes()
    check(sha(data)=="64e079da337797749bebae7d3b07489f200f3aeb0819cf8333217cb7910c4259")
    ids=[data[i:i+20].hex()for i in range(0,len(data),20)]
    for doc in receipts:
        r=json.loads(doc.read_bytes())
        v=base64.b64decode(r["witness_zlib_base64"],validate=True)
        z=zlib.decompressobj()
        b=z.decompress(v,44762*ROW.size+1)
        check(z.eof and not z.unused_data and not z.unconsumed_tail and sha(b)==r["record_content_sha256"])
        rows=list(ROW.iter_unpack(b))
        levels=r["entry_codes"]
        check(len(rows)==len(levels)==r["added"])
        check(Counter(CODES[k]for k in levels)==r["evidence"])
        opaque=[];structure=[]
        for (i,n,digest),level in zip(rows,levels):
            oid=ids[i]
            (opaque if level=="I"else structure).append(oid)
            if root=="-":continue
            p=pathlib.Path(root)/oid
            check(not p.is_symlink()and p.is_file()and p.stat().st_size==n)
            raw=p.read_bytes()
            check(hashlib.sha1(("blob %d\0"%n).encode()+raw).hexdigest()==oid and hashlib.sha256(raw).digest()==digest)
            if level=="I":continue
            check(n<=(32 if level=="Z"else 12)*1024*1024)
            if level=="G":
                z=zlib.decompressobj(31)
                z.decompress(raw,64*1024*1024+1)
                check(z.eof and not z.unused_data and not z.unconsumed_tail)
            elif level=="Z":
                with zipfile.ZipFile(io.BytesIO(raw))as target:
                    entries=target.infolist()
                    check(0<len(entries)<=12000 and sum(x.file_size for x in entries)<=64*1024*1024)
                    seen=set()
                    for x in entries:
                        name=x.filename
                        check(not name.startswith("/")and ".."not in name.split("/")and "\\"not in name and name not in seen)
                        check(x.file_size<=32*1024*1024 and x.compress_type in (0,8)and not x.flag_bits&1)
                        seen.add(name)
                        with target.open(x)as stream:
                            member=stream.read(x.file_size+1)
                            check(len(member)==x.file_size and zlib.crc32(member)==x.CRC)
            elif level=="J":check(isinstance(json.loads(raw.decode("utf-8")),(list,dict)))
            elif level=="L":
                for line in raw.decode("utf-8").rstrip().splitlines():check(isinstance(json.loads(line),(list,dict)))
            else:raise ValueError("level")
        check(stable(opaque)==r["object_only_ids_sha256"] and stable(structure)==r["structural_ids_sha256"])
        print(json.dumps({"count":len(rows),"evidence":r["evidence"],"bytes_checked":root!="-"},sort_keys=True))
if __name__=="__main__":
    run(sys.argv[1],pathlib.Path(sys.argv[2]),[pathlib.Path(p)for p in sys.argv[3:]])
