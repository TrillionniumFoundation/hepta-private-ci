"""Final complete ZIP/member byte verification. Never loads a model or changes weights."""
import argparse,hashlib,json,os,pathlib,stat,time,zipfile
SIZE=158747076
EXPECTED_SHA="bf478a1d88c331c854cdca78c18d5915dc0b9cdbd4208f589c3277559444586a"
MANIFEST_SHA="5e2c2070629af81ece7ed30322883c80cda4e4bc5d44eb1a4069a3a81cacd77c"
WEIGHTS={"decoded_baseline.safetensors":"592743d424f263c1ea2c62df222e6ac2efd027dd9e4fffcdb9929e2504a44e3c",
         "latent_adam_step10.safetensors":"f2971f14be0c7ca1e745874ec06a6a06a38b377a1da84a0db9ef7e19b2b8e421"}
def need(x,m):
    if not x:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--protocol",required=True);ap.add_argument("--sha256",required=True);ap.add_argument("--result",required=True);a=ap.parse_args()
    started=time.monotonic();cpu=time.process_time()
    p_raw=pathlib.Path(a.protocol).read_bytes();need(sha(p_raw)==a.sha256,"frozen transport protocol");p=json.loads(p_raw)
    need(p["source"]["sha256"]==EXPECTED_SHA and p["source"]["bytes"]==SIZE,"same original source")
    root=pathlib.Path(p["local_transfer_root"]);dr=root/"endpoints"
    ident_raw=(dr/"PARTIAL_IDENTITY.json").read_bytes();need(sha(ident_raw)==p["local_partial_identity_sha256"],"original partial identity")
    ident=json.loads(ident_raw);partial=pathlib.Path(ident["path"]);fd=os.open(partial,os.O_RDONLY|os.O_NOFOLLOW)
    before=os.fstat(fd);need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and
        (before.st_dev,before.st_ino,before.st_size)==(ident["dev"],ident["inode"],SIZE),"same completed partial")
    try:
        expected_offsets=list(range(0,SIZE,65536))
        names={x.name for x in (dr/"accepted").iterdir()}
        need(names=={"%09d.json"%off for off in expected_offsets},"all and only2423 original chunks")
        excluded=set(p["excluded_original_chunk_indices"])
        need(len(excluded)==len(p["excluded_original_chunk_indices"]) and all(type(i)is int and 0<=i<len(expected_offsets) for i in excluded),"exact excluded chunk set")
        kinds={};old_records=0;new_records=0
        for offset in expected_offsets:
            rec=json.loads((dr/"accepted"/("%09d.json"%offset)).read_bytes());n=min(65536,SIZE-offset)
            need(rec["offset"]==offset and rec["bytes"]==n and rec["version"]==p["source"]["version"],"original range identity")
            chunk=os.pread(fd,n,offset);need(len(chunk)==n and sha(chunk)==rec["sha256"],"complete original chunk byte hash")
            kind=rec.get("transport","original_h_binary_read")
            kinds[kind]=kinds.get(kind,0)+1
            if offset//65536 in excluded:
                need(kind=="original_h_binary_read","only frozen old chunks use old transport provenance");old_records+=1
            else:
                need(kind=="official_read_multiple_files_base85_sidecars_v1" and rec["protocol_sha256"]==a.sha256,"only frozen sidecar route")
                new_records+=1
        need(old_records==len(excluded) and new_records==len(expected_offsets)-len(excluded),"exact176old/2247new provenance partition")
        binding=pathlib.Path(a.protocol).parent/p["existing_accepted_binding"]["path"]
        bb=binding.read_bytes();need(len(bb)==p["existing_accepted_binding"]["bytes"] and sha(bb)==p["existing_accepted_binding"]["sha256"],"original excluded receipts binding")
        old=json.loads(bb)
        for row in old["files"]:
            data=(root/row["path"]).read_bytes();need(len(data)==row["bytes"] and sha(data)==row["sha256"],"old complete receipt unchanged")
        h=hashlib.sha256()
        for off in range(0,SIZE,1<<20):h.update(os.pread(fd,min(1<<20,SIZE-off),off))
        need(h.hexdigest()==EXPECTED_SHA,"original complete ZIP SHA")
        member_records=[]
        with os.fdopen(os.dup(fd),"rb") as file:
            with zipfile.ZipFile(file) as archive:
                infos=archive.infolist();need(len(infos)==3 and len({x.filename for x in infos})==3,"exact three unique members")
                mi=archive.getinfo("ARCHIVE_CONTENT_MANIFEST.json");need(mi.file_size<=16384,"bounded manifest")
                mb=archive.read(mi);need(sha(mb)==MANIFEST_SHA,"original archive manifest SHA")
                manifest=json.loads(mb);need(manifest["schema"]=="theta.actual-byte-archive.v1" and len(manifest["files"])==2,"original two-endpoint manifest")
                need(manifest["science_protocol_sha256"]=="6a5b5502ec47a4703da41d559fe33761d9a64a12111d44aafaa25a26365bb8a1" and
                     manifest["science_result_sha256"]=="0adeaa00a955bc197a054014705199dc7f92db30c4b152070124bac1e74b8978","completed actual experiment binding")
                need({x.filename for x in infos}=={"ARCHIVE_CONTENT_MANIFEST.json"}|{x["path"] for x in manifest["files"]},"exact member names")
                seen=set()
                for row in manifest["files"]:
                    path=pathlib.PurePosixPath(row["path"]);need(not path.is_absolute() and ".." not in path.parts,"contained archive member")
                    name=path.name;need(name in WEIGHTS and name not in seen and row["bytes"]==85383224 and row["sha256"]==WEIGHTS[name],"actual fixed endpoint")
                    seen.add(name);info=archive.getinfo(row["path"]);need(info.file_size==row["bytes"],"member extent")
                    mh=hashlib.sha256();count=0
                    with archive.open(info) as stream:
                        while True:
                            block=stream.read(1<<20)
                            if not block:break
                            count+=len(block);need(count<=row["bytes"],"member read cap");mh.update(block)
                    need(count==row["bytes"] and mh.hexdigest()==row["sha256"],"whole original endpoint byte hash and ZIP CRC")
                    member_records.append({"path":row["path"],"bytes":count,"sha256":mh.hexdigest()})
        after=os.fstat(fd);fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
        need(all(getattr(before,x)==getattr(after,x) for x in fields),"local ZIP unchanged throughout final verification")
    finally:os.close(fd)
    result={"passed":True,"schema":"hepta.theta-endpoint-complete-byte-verification.v1","zip_path":str(partial),
            "bytes":SIZE,"sha256":EXPECTED_SHA,"manifest_sha256":MANIFEST_SHA,"members":member_records,
            "all_original_chunks_verified":len(expected_offsets),"transport_chunk_counts":kinds,
            "old_preexisting_receipts_unchanged":len(old["files"]),"new_models":0,"new_forwards":0,
            "new_optimizer":0,"new_endpoint_selection":0,"no_endpoint_extraction":True,
            "new_Library_save":0,"archive_not_renamed":True,"CPU_seconds":time.process_time()-cpu,
            "wall_seconds":time.monotonic()-started}
    raw=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    with pathlib.Path(a.result).open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
