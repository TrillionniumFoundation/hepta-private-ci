"""Receive official bounded multi-file responses into the existing immutable partial."""
import argparse,base64,fcntl,hashlib,json,os,pathlib,re,stat,sys,traceback
_INGRESS={}
def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()
def put_new(p,b):
    fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def unique(pairs):
    d={}
    for k,v in pairs:
        need(k not in d,"duplicate JSON field");d[k]=v
    return d
def parse_json(b):return json.loads(b,object_pairs_hook=unique)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--protocol",required=True);ap.add_argument("--sha256",required=True)
    args=ap.parse_args();raw=pathlib.Path(args.protocol).read_bytes();need(sha(raw)==args.sha256,"protocol pin");p=parse_json(raw)
    root=pathlib.Path(p["local_transfer_root"]);out=root/"batch_transport_v1"
    need(out.is_dir(),"receiver initialized")
    ingress_raw=sys.stdin.buffer.read();ingress_sha=sha(ingress_raw)
    ingress_path=out/"ingress"/(ingress_sha+".json")
    try:put_new(ingress_path,ingress_raw)
    except FileExistsError:need(ingress_path.read_bytes()==ingress_raw,"immutable original ingress replay")
    _INGRESS.update(path=str(ingress_path),sha256=ingress_sha,bytes=len(ingress_raw),stage="original_ingress_durable",out=str(out))
    e=parse_json(ingress_raw);req=e["request"];rj=e["response_json"];response=parse_json(rj)
    need(req["host"]=="ai395" and req["max_file_bytes"]==42000 and req["max_response_bytes"]==262144,"official batch tool caps")
    need(type(e["attempt"])is int and e["attempt"]>0,"attempt number")
    paths=req["paths"];need(1<=len(paths)<=6 and len(set(paths))==len(paths),"one to six distinct paths")
    batch=sha(("\n".join(paths)).encode());need(batch==e["batch_id"],"batch identity")
    attempt_path=out/"attempts"/("%s-attempt-%04d.json"%(batch,e["attempt"]))
    rawsha=sha(rj.encode())
    if attempt_path.exists():
        old=parse_json(attempt_path.read_bytes());need(old["original_response_json_sha256"]==rawsha and old["request"]==req,"immutable receipt replay")
        print(json.dumps({"accepted":old["accepted"],"replayed_local_receipt":True,"batch_id":batch}));return 0
    texts=[x["text"] for x in response.get("content",[]) if x.get("type")=="text"]
    parsed=None
    if not response.get("isError") and len(texts)==1:
        try:parsed=parse_json(texts[0])
        except (ValueError,TypeError):pass
    if not isinstance(parsed,dict) or not isinstance(parsed.get("files"),list):
        put_new(attempt_path,enc({"request":req,"attempt":e["attempt"],"batch_id":batch,"accepted":False,
                    "original_response_json_sha256":rawsha,"response_json":rj}))
        print(json.dumps({"accepted":False,"batch_id":batch}));return 0
    need(len(texts[0].encode())<=262144 and parsed.get("encoding")=="utf-8" and parsed.get("truncated") is False,"complete bounded UTF8 response")
    need(parsed.get("atomic_snapshot") is False and parsed.get("snapshot_scope")=="independent_file","independent file scope")
    entries=parsed["files"];need(len(entries)==len(paths) and [x["path"] for x in entries]==paths,"exact ordered files")
    source=p["source"];excluded=set(p["excluded_original_chunk_indices"]);pending=[];seen=set();template=rj;ingress_template=ingress_raw.decode("utf-8");restorations=[]
    for f in entries:
        text=f["text"];b=text.encode();need(f["eof"]is True and len(b)==f["size"]<=42000 and sha(b)==f["sha256"],"complete text file SHA")
        need(re.fullmatch(r"\d+:\d+:\d+:\d+:\d+",f["version"])is not None and int(f["version"].split(":")[2])==len(b),"file version")
        item=parse_json(text);index=item["original_chunk_index"];half=item["half"]
        need(type(index)is int and type(half)is int and index>=0 and half in (0,1),"page identity")
        need(index not in excluded and index*65536<source["bytes"],"only frozen missing original ranges")
        n=min(65536,source["bytes"]-index*65536);offset=index*65536+half*32768;size=min(32768,n-half*32768)
        need(size>0 and (index,half) not in seen,"unique positive page");seen.add((index,half))
        expected=str(pathlib.Path(p["output_root"])/("pages/chunk_%06d_half_%d.json"%(index,half)))
        need(f["path"]==expected,"canonical sidecar path")
        need(item["schema"]=="hepta.theta-endpoint-byte-sidecar.v1" and item["archive_sha256"]==source["sha256"] and
             item["archive_version"]==source["version"] and item["original_chunk_bytes"]==n and
             item["source_offset"]==offset and item["source_bytes"]==size and item["encoding"]=="base85","source binding")
        chunksha=item["original_chunk_sha256"];need(re.fullmatch("[0-9a-f]{64}",chunksha)is not None,"original chunk SHA")
        data=base64.b85decode(item["data"]);need(len(data)==size and sha(data)==item["source_sha256"],"decoded page bytes")
        need(base64.b85encode(data).decode()==item["data"],"canonical lossless base85")
        marker="@@WSP_BASE85_FROM_PARTIAL:%d:%d@@"%(offset,size)
        if item["data"] in template:
            template=template.replace(item["data"],marker)
            ingress_template=ingress_template.replace(item["data"],marker)
            restorations.append((marker,item["data"]))
        receipt={"path":f["path"],"version":f["version"],"text_bytes":len(b),"text_sha256":f["sha256"],
                 "original_chunk_index":index,"half":half,"offset":offset,"bytes":size,"sha256":sha(data),
                 "original_chunk_sha256":chunksha,"original_chunk_bytes":n}
        pending.append((receipt,data))
    restored=template
    for marker,value in restorations:restored=restored.replace(marker,value)
    need(restored==rj,"full original MCP response exact reconstruction")
    restored_ingress=ingress_template
    for marker,value in restorations:restored_ingress=restored_ingress.replace(marker,value)
    need(restored_ingress.encode()==ingress_raw,"full original ingress exact reconstruction")
    _INGRESS["stage"]="all_pages_validated_before_write"
    free=os.statvfs(root);need(free.f_bavail*free.f_frsize>=64*1024*1024+sum(len(x[1]) for x in pending),"64MiB floor")
    identity_raw=(root/"endpoints/PARTIAL_IDENTITY.json").read_bytes()
    need(sha(identity_raw)==p["local_partial_identity_sha256"],"frozen original partial identity record")
    partial_ident=parse_json(identity_raw);partial=pathlib.Path(partial_ident["path"])
    need(root.resolve()==root and partial_ident["size"]==source["bytes"],"canonical local root and exact original extent")
    lockfd=os.open(out/"receiver.lock",os.O_RDWR|os.O_NOFOLLOW)
    try:
        fcntl.flock(lockfd,fcntl.LOCK_EX)
        fd=os.open(partial,os.O_RDWR|os.O_NOFOLLOW)
        try:
            s=os.fstat(fd);need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and
                 (s.st_dev,s.st_ino,s.st_size)==(partial_ident["dev"],partial_ident["inode"],partial_ident["size"]),"same original partial inode")
            # Validate all prior page identities before any write in this response.
            for rec,data in pending:
                page=out/"pages"/("%09d.json"%rec["offset"])
                if page.exists():need(parse_json(page.read_bytes())==rec and os.pread(fd,len(data),rec["offset"])==data,"idempotent page reconciliation")
                else:need(not (root/"endpoints/accepted"/("%09d.json"%(rec["original_chunk_index"]*65536))).exists(),"do not overwrite completed original chunk")
            _INGRESS["stage"]="writing_validated_pages"
            for rec,data in pending:
                page=out/"pages"/("%09d.json"%rec["offset"])
                if not page.exists():
                    need(os.pwrite(fd,data,rec["offset"])==len(data),"complete pwrite")
                    os.fsync(fd);need(os.pread(fd,len(data),rec["offset"])==data,"page readback")
                    put_new(page,enc(rec))
            completed=[]
            for index in sorted(set(rec["original_chunk_index"] for rec,data in pending)):
                n=min(65536,source["bytes"]-index*65536)
                pages=[out/"pages"/("%09d.json"%(index*65536+h)) for h in range(0,n,32768)]
                if not all(q.exists() for q in pages):continue
                rr=[parse_json(q.read_bytes()) for q in pages]
                need(len({q["original_chunk_sha256"] for q in rr})==1,"same original chunk SHA across pages")
                cb=os.pread(fd,n,index*65536);cs=sha(cb);need(len(cb)==n and cs==rr[0]["original_chunk_sha256"],"whole original64KiB chunk verification")
                cp=root/"endpoints/accepted"/("%09d.json"%(index*65536))
                final={"offset":index*65536,"bytes":n,"sha256":cs,"version":source["version"],
                       "transport":"official_read_multiple_files_base85_sidecars_v1","protocol_sha256":args.sha256,
                       "page_receipts":[str(q) for q in pages]}
                if cp.exists():need(parse_json(cp.read_bytes())==final,"immutable whole-chunk receipt")
                else:put_new(cp,enc(final))
                completed.append(index)
        finally:os.close(fd)
    finally:os.close(lockfd)
    saved={"request":req,"attempt":e["attempt"],"batch_id":batch,"accepted":True,
           "protocol_sha256":args.sha256,"original_response_json_sha256":rawsha,
           "original_response_json_template":template,"template_reconstruction":"Each marker uses canonical base85 of offset/bytes from original partial",
           "roundtrip_exact":True,"pages":[q for q,d in pending],"completed_original_chunk_indices":completed,
           "original_ingress_bytes":len(ingress_raw),"original_ingress_sha256":ingress_sha,
           "original_ingress_json_template":ingress_template,"ingress_roundtrip_exact":True}
    put_new(attempt_path,enc(saved))
    _INGRESS["stage"]="complete_attempt_committed_before_ingress_deduplication"
    need(attempt_path.read_bytes()==enc(saved),"durable exact successful receipt")
    readfd=os.open(partial,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        st=os.fstat(readfd);need((st.st_dev,st.st_ino,st.st_size)==(partial_ident["dev"],partial_ident["inode"],partial_ident["size"]),"same partial for exact response reconstruction")
        def restore_marker(match):
            off=int(match.group(1));count=int(match.group(2))
            need(0<=off and 0<count<=32768 and off+count<=source["bytes"],"bounded template marker")
            value=os.pread(readfd,count,off);need(len(value)==count,"complete template range")
            return base64.b85encode(value).decode()
        pattern=r"@@WSP_BASE85_FROM_PARTIAL:([0-9]+):([0-9]+)@@"
        actual_response=re.sub(pattern,restore_marker,saved["original_response_json_template"]).encode()
        actual_ingress=re.sub(pattern,restore_marker,saved["original_ingress_json_template"]).encode()
        need(sha(actual_response)==rawsha and sha(actual_ingress)==ingress_sha and actual_ingress==ingress_raw,"postwrite original MCP and ingress bytes exact")
    finally:os.close(readfd)
    need(ingress_path.read_bytes()==ingress_raw,"original ingress unchanged before redundant removal")
    ingress_path.unlink()
    put_new(out/"ingress_dedup"/(ingress_sha+".json"),enc({"ingress_sha256":ingress_sha,"bytes":len(ingress_raw),"attempt_receipt":str(attempt_path),"MCP_response_sha256":rawsha,"both_original_byte_strings_verified_from_actual_partial":True,"removed_only_redundant_success_ingress":True}))
    _INGRESS["stage"]="completed"
    print(json.dumps({"accepted":True,"batch_id":batch,"pages":len(pending),"completed_original_chunks":completed}))
    return 0
if __name__=="__main__":
    try:raise SystemExit(main())
    except SystemExit:raise
    except BaseException as exc:
        if _INGRESS:
            failure={"ingress":dict(_INGRESS),"error":repr(exc),"traceback":traceback.format_exc(),"failed_response_and_partial_writes_must_not_be_treated_as_completed":True}
            dst=pathlib.Path(_INGRESS["out"])/"failures"/(_INGRESS["sha256"]+".json")
            if not dst.exists():put_new(dst,enc(failure))
        raise
