"""Copy frozen completed archive bytes into bounded UTF-8 sidecars; no model code."""
import argparse,base64,hashlib,json,os,pathlib,resource,signal,stat,sys,time,traceback
START=time.monotonic()
CPU=time.process_time()
def need(v,m):
    if not v: raise ValueError(m)
def sha(b): return hashlib.sha256(b).hexdigest()
def encode(v): return (json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def version(s): return ":".join(str(getattr(s,k)) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns"))
def create(p,b,mode=0o400):
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    with os.fdopen(fd,"wb") as f: f.write(b);f.flush();os.fsync(f.fileno())
def hash_fd(fd,size):
    h=hashlib.sha256();off=0
    while off<size:
        b=os.pread(fd,min(1<<20,size-off),off);need(b,"complete source hash read");h.update(b);off+=len(b)
    return h.hexdigest()
def main():
    a=argparse.ArgumentParser();a.add_argument("--protocol",required=True);a.add_argument("--sha256",required=True);args=a.parse_args()
    pr=pathlib.Path(args.protocol).read_bytes();need(sha(pr)==args.sha256,"protocol hash");p=json.loads(pr)
    need(p["schema"]=="hepta.theta-endpoint-batched-byte-transport.v1","protocol schema")
    limits=p["limits"]
    resource.setrlimit(resource.RLIMIT_CPU,(limits["CPU_seconds"],limits["CPU_seconds"]))
    resource.setrlimit(resource.RLIMIT_AS,(limits["AS_bytes"],limits["AS_bytes"]))
    resource.setrlimit(resource.RLIMIT_FSIZE,(limits["file_bytes_cap"],limits["file_bytes_cap"]))
    resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.alarm(limits["wall_seconds"])
    allowed=os.sched_getaffinity(0);need(allowed,"one available CPU");os.sched_setaffinity(0,{min(allowed)})
    os.umask(0o077)
    root=pathlib.Path(p["output_root"]);need(root.is_absolute() and root.parent.resolve()==root.parent,"canonical parent")
    need(not root.exists(),"create-only output root");root.mkdir(mode=0o700)
    create(root/"CLAIM.json",encode({"protocol_sha256":args.sha256,"pid":os.getpid(),"automatic_retry":False,"new_model":0,"new_archive":0}))
    rows=[];fd=None;code=1;error=None;counts={"source_full_hashes":0,"source_range_bytes":0,"sidecar_files":0,"sidecar_bytes":0}
    result={"passed":False,"protocol_sha256":args.sha256,"new_model":0,"new_forward":0,"new_optimizer":0,"new_archive":0,"original_modified":False}
    try:
        source=pathlib.Path(p["source"]["path"]);need(source.resolve()==source,"canonical source")
        fd=os.open(source,os.O_RDONLY|os.O_NOFOLLOW);before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1,"single-link regular source")
        need(version(before)==p["source"]["version"] and before.st_size==p["source"]["bytes"],"original immutable source version")
        need(hash_fd(fd,before.st_size)==p["source"]["sha256"],"original complete SHA before copy");counts["source_full_hashes"]+=1
        chunks=(before.st_size+65535)//65536
        excluded=p["excluded_original_chunk_indices"]
        need(excluded==sorted(set(excluded)) and all(type(i)is int and 0<=i<chunks for i in excluded),"frozen excluded complete chunks")
        excluded=set(excluded);remaining=chunks-len(excluded)
        free=os.statvfs(root);need(free.f_bavail*free.f_frsize>=p["limits"]["minimum_free_bytes"]+remaining*2*42000,"sidecars and64MiB reserve")
        pages=root/"pages";pages.mkdir(mode=0o700)
        for index in range(chunks):
            if index in excluded:continue
            offset=index*65536;n=min(65536,before.st_size-offset)
            block=os.pread(fd,n,offset);need(len(block)==n,"complete original range");counts["source_range_bytes"]+=n
            block_sha=sha(block)
            for half,start in enumerate(range(0,n,32768)):
                raw=block[start:start+32768];raw_sha=sha(raw)
                item={"schema":"hepta.theta-endpoint-byte-sidecar.v1","archive_sha256":p["source"]["sha256"],
                      "archive_version":p["source"]["version"],"original_chunk_index":index,
                      "original_chunk_bytes":n,"original_chunk_sha256":block_sha,
                      "half":half,"source_offset":offset+start,"source_bytes":len(raw),"source_sha256":raw_sha,
                      "encoding":"base85","data":base64.b85encode(raw).decode("ascii")}
                content=encode(item);need(len(content)<=p["read_multiple_files"]["max_file_bytes"],"sidecar file cap")
                rel="pages/chunk_%06d_half_%d.json"%(index,half)
                create(root/rel,content)
                rows.append({"path":rel,"bytes":len(content),"sha256":sha(content),
                             "original_chunk_index":index,"half":half,"source_offset":offset+start,
                             "source_bytes":len(raw),"source_sha256":raw_sha,"original_chunk_sha256":block_sha})
                counts["sidecar_files"]+=1;counts["sidecar_bytes"]+=len(content)
                need(counts["sidecar_bytes"]<=p["limits"]["sidecar_total_bytes_cap"],"total sidecar cap")
        need(version(os.fstat(fd))==version(before),"source identity after all range copies")
        need(hash_fd(fd,before.st_size)==p["source"]["sha256"],"original complete SHA after copy");counts["source_full_hashes"]+=1
        need(version(os.fstat(fd))==version(before),"source identity after final hash")
        manifest={"schema":"hepta.theta-endpoint-byte-sidecar-manifest.v1","protocol_sha256":args.sha256,
                  "source":p["source"],"excluded_original_chunk_indices":p["excluded_original_chunk_indices"],
                  "files":rows}
        mb=encode(manifest);need(len(mb)<=limits["file_bytes_cap"],"manifest cap");create(root/"MANIFEST.json",mb)
        import gzip
        gz=gzip.compress(mb,compresslevel=6,mtime=0);create(root/"MANIFEST.json.gz",gz)
        result.update(passed=True,source_version_after=version(os.fstat(fd)),source_sha256=p["source"]["sha256"],
                      excluded_complete_chunks=len(excluded),copied_original_chunks=remaining,
                      sidecar_manifest={"path":str(root/"MANIFEST.json"),"bytes":len(mb),"sha256":sha(mb)},
                      compressed_manifest={"path":str(root/"MANIFEST.json.gz"),"bytes":len(gz),"sha256":sha(gz)},
                      largest_sidecar_bytes=max([r["bytes"] for r in rows],default=0),
                      sidecar_files=len(rows),sidecar_bytes=sum(r["bytes"] for r in rows),
                      complete_original_hashes_equal=True)
        code=0
    except BaseException as e:error={"repr":repr(e),"traceback":traceback.format_exc()}
    finally:
        if fd is not None:os.close(fd)
    result.update(error=error,counts=counts,CPU_seconds=time.process_time()-CPU,wall_seconds=time.monotonic()-START,
                  maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,actual_CPU_affinity=sorted(os.sched_getaffinity(0)))
    create(root/"RESULT.json",encode(result));print(json.dumps(result,sort_keys=True),flush=True)
    return code
if __name__=="__main__":raise SystemExit(main())
