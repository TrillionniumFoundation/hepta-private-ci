"""Bounded saved-byte publication after the separate scientific process exits."""
import base64
import hashlib
import json
import lzma
import os
import resource
import signal
import stat
import sys
import time
import zipfile

CAPS = {
    "source.original.py":65536,"input.original.json":262144,"interval_core.original.py":16384,
    "ADMISSION.json":131072,"PROBLEM.json":1048576,"BRANCH.json":262144,"BASELINE.json":131072,
    "SEARCH.jsonl":2097152,"LINES.json":262144,"COEFFICIENTS.json":32768,"RESIDUAL.i16le":32000,
    "CANDIDATE.json":262144,"GAP.json":262144,"RESULT.json":131072,
    "RECEIPT.json":131072,"ARTIFACT_MANIFEST.json":65536}
ZIP_CAP, XZ_CAP, LOG_CAP = 8 << 20, 1 << 20, 10 << 20
START_WALL, START_CPU = time.monotonic(), time.process_time()
RECORD = {"schema":"shared-audio-ci-publication.v1","transport_complete":False,
          "all16_scientific_outputs_complete":False,"adoption":False,"scientific_execution":False,
          "zip_roundtrip_complete":False,"zip_log_emission_complete":False,"log_bytes_emitted":0}
OUTPUT = None


def need(ok, message):
    if not ok:
        raise ValueError(message)


def check():
    need(time.monotonic()-START_WALL <= 110 and time.process_time()-START_CPU <= 100,
         "publication work budget")


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")


def stamp(s):
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)


def directory(path):
    need(os.path.isabs(path) and os.path.normpath(path)==path,"canonical directory")
    current="/"
    for p in path.split("/")[1:]:
        current=os.path.join(current,p)
        s=os.lstat(current)
        need(stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode),"nofollow directory")
    return path


def read(path, cap):
    check()
    directory(os.path.dirname(path))
    a=os.lstat(path)
    need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"bounded ordinary file")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        need(stamp(a)==stamp(os.fstat(fd)),"opened inode")
        parts,total=[],0
        while total<a.st_size:
            check()
            part=os.read(fd,min(65536,a.st_size-total))
            need(part,"complete read")
            parts.append(part)
            total+=len(part)
        need(os.read(fd,1)==b"" and stamp(a)==stamp(os.fstat(fd)),"stable EOF")
    finally:
        os.close(fd)
    need(stamp(a)==stamp(os.lstat(path)),"postread version")
    return b"".join(parts),stamp(a)


def write(path, body):
    check()
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        cursor=0
        while cursor<len(body):
            check()
            n=os.write(fd,body[cursor:cursor+65536])
            need(n>0,"full write")
            cursor+=n
        os.fsync(fd)
    finally:
        os.close(fd)
    again,_=read(path,len(body))
    need(again==body,"full output readback")


def emit_records(prefix, records):
    lines=[prefix+canonical(row) for row in records]
    need(RECORD["log_bytes_emitted"]+sum(map(len,lines))<=LOG_CAP,
         "aggregate full ZIP and XZ log framing bound")
    for line in lines:
        check()
        print(line.decode("ascii"),end="",flush=True)
        RECORD["log_bytes_emitted"]+=len(line)


def main():
    global OUTPUT
    error=None
    code=2
    try:
        need(sys.version_info[:3]==(3,12,16) and sys.platform=="linux","fixed publication Python")
        for which,soft,hard in ((resource.RLIMIT_AS,256<<20,256<<20),
                (resource.RLIMIT_CPU,110,111),(resource.RLIMIT_FSIZE,8<<20,8<<20),
                (resource.RLIMIT_NOFILE,64,64),(resource.RLIMIT_CORE,0,0)):
            oldsoft,oldhard=resource.getrlimit(which)
            if oldhard!=resource.RLIM_INFINITY: hard=min(hard,oldhard)
            if oldsoft!=resource.RLIM_INFINITY: soft=min(soft,oldsoft)
            resource.setrlimit(which,(min(soft,hard),hard))
        signal.signal(signal.SIGALRM,lambda *_: (_ for _ in ()).throw(TimeoutError("115s publication alarm")))
        signal.alarm(115)
        os.setpriority(os.PRIO_PROCESS,0,max(15,os.getpriority(os.PRIO_PROCESS,0)))
        need(len(sys.argv)==5,"selfSHA science-dir new-pack-dir scientific-exit-code")
        source,_=read(os.path.abspath(__file__),32768)
        need(identity(source)["sha256"]==sys.argv[1],"publisher source SHA")
        root=directory(os.path.abspath(sys.argv[2]))
        output=os.path.abspath(sys.argv[3])
        need(output!=root and not output.startswith(root+"/"),"independent publication directory")
        directory(os.path.dirname(output))
        os.mkdir(output,0o700)
        OUTPUT=output
        source_exit=None if sys.argv[4]=="UNKNOWN" else int(sys.argv[4])
        need(source_exit is None or (str(source_exit)==sys.argv[4] and 0<=source_exit<=255),
             "normal recorded scientific exit or explicitly unknown")
        names=sorted(os.listdir(root))
        need(set(names)<=set(CAPS) and 0<len(names)<=16,"actual bounded output namespace")
        originals={}
        total=0
        for name in names:
            body,version=read(os.path.join(root,name),CAPS[name])
            originals[name]={**identity(body),"version":list(version)}
            total+=len(body)
        need(total<=sum(CAPS.values()),"actual aggregate original bound")
        complete=False
        if "ARTIFACT_MANIFEST.json" in names:
            raw,_=read(os.path.join(root,"ARTIFACT_MANIFEST.json"),CAPS["ARTIFACT_MANIFEST.json"])
            manifest=json.loads(raw)
            if manifest.get("complete") is True:
                need(manifest["schema"]=="shared-audio-ci-artifacts.v1" and source_exit==0
                     and set(names)==set(CAPS) and manifest["manifest_excludes_itself"] is True
                     and manifest["expected_success_file_count_including_manifest"]==16
                     and manifest["unbound_partial_output_names"]==[],"complete scientific manifest boundary")
                listed={item["name"]:item for item in manifest["files"]}
                need(len(listed)==len(manifest["files"])==15 and set(listed)==set(CAPS)-{"ARTIFACT_MANIFEST.json"},
                     "exact complete manifest members")
                for name,item in listed.items():
                    need(item["bytes"]==originals[name]["bytes"] and item["sha256"]==originals[name]["sha256"],
                         "manifest whole original SHA")
                need(manifest["total_before_manifest"]==total-originals["ARTIFACT_MANIFEST.json"]["bytes"],
                     "manifest exact total")
                complete=True
        RECORD.update(source_exit=source_exit,all16_scientific_outputs_complete=complete,
                      actual_files=len(names),original_bytes=total,originals=originals,
                      source_identity=identity(source),partial_scientific_prefix=not complete)
        zip_path=os.path.join(output,"originals.zip")
        with open(zip_path,"xb") as stream:
            with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_STORED,allowZip64=False) as archive:
                for name in names:
                    body,version=read(os.path.join(root,name),CAPS[name])
                    need(identity(body)=={k:originals[name][k] for k in ("bytes","sha256","git_blob")}
                         and list(version)==originals[name]["version"],"original stable before ZIP")
                    info=zipfile.ZipInfo(name,(1980,1,1,0,0,0))
                    info.compress_type=zipfile.ZIP_STORED
                    info.external_attr=0o100600<<16
                    archive.writestr(info,body)
                check()
            stream.flush()
            os.fsync(stream.fileno())
        zip_raw,_=read(zip_path,ZIP_CAP)
        zip_id=identity(zip_raw)
        with zipfile.ZipFile(zip_path,"r") as archive:
            need(archive.namelist()==names and len(archive.infolist())==len(names),"exact ZIP names")
            for name in names:
                check()
                body=archive.read(name)
                need(identity(body)=={k:originals[name][k] for k in ("bytes","sha256","git_blob")},
                     "ZIP CRC and original full SHA readback")
        RECORD["zip"]=zip_id
        need(len(zip_raw)<=5194662,"exact16-cap STORED ZIP projection")
        for name in names:
            body,version=read(os.path.join(root,name),CAPS[name])
            need(identity(body)=={k:originals[name][k] for k in ("bytes","sha256","git_blob")}
                 and list(version)==originals[name]["version"],"all originals stable before ZIP log")
        RECORD["zip_roundtrip_complete"]=True
        zip_records=[{"kind":"zip_archive","zip":zip_id,"original_files":len(names),
                      "all16_scientific_outputs_complete":complete,"source_exit":source_exit,
                      "scientific_adoption":False,"chunk_bytes":8192}]
        for offset in range(0,len(zip_raw),8192):
            part=zip_raw[offset:offset+8192]
            zip_records.append({"kind":"chunk","offset":offset,"bytes":len(part),
                "sha256":hashlib.sha256(part).hexdigest(),
                "data_base64":base64.b64encode(part).decode("ascii")})
        zip_chunks=(len(zip_raw)+8191)//8192
        zip_records.append({"kind":"zip_all16_complete" if complete else "zip_actual_prefix_complete",
                            "zip_roundtrip_complete":True,"all16_scientific_outputs_complete":complete,
                            "zip":zip_id,"chunks":zip_chunks,"source_exit":source_exit,
                            "scientific_adoption":False})
        emit_records(b"NDU_SHARED_Z_ZIP ",zip_records)
        RECORD.update(zip_log_emission_complete=True,zip_log_chunks=zip_chunks)
        del zip_records
        xz_path=os.path.join(output,"originals.zip.xz")
        compressor=lzma.LZMACompressor(format=lzma.FORMAT_XZ,check=lzma.CHECK_CRC64,
                     filters=[{"id":lzma.FILTER_LZMA2,"dict_size":16<<20}])
        fd=os.open(xz_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        compressed=0
        try:
            for offset in range(0,len(zip_raw),65536):
                check()
                block=compressor.compress(zip_raw[offset:offset+65536])
                need(compressed+len(block)<=XZ_CAP,"XZ exceeds1MiB; artifact prefix retained")
                at=0
                while at<len(block):
                    n=os.write(fd,block[at:])
                    need(n>0,"full XZ write")
                    at+=n
                compressed+=len(block)
            check()
            block=compressor.flush()
            need(compressed+len(block)<=XZ_CAP,"XZ exceeds1MiB; artifact prefix retained")
            at=0
            while at<len(block):
                n=os.write(fd,block[at:])
                need(n>0,"full final XZ write")
                at+=n
            compressed+=len(block)
            os.fsync(fd)
        finally:
            os.close(fd)
        del compressor
        xz,_=read(xz_path,XZ_CAP)
        decoder=lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=64<<20)
        restored=decoder.decompress(xz,max_length=ZIP_CAP+1)
        need(decoder.eof and decoder.check==lzma.CHECK_CRC64 and not decoder.unused_data
             and restored==zip_raw and identity(restored)==zip_id,"bounded full XZ roundtrip")
        for name in names:
            body,version=read(os.path.join(root,name),CAPS[name])
            need(identity(body)=={k:originals[name][k] for k in ("bytes","sha256","git_blob")}
                 and list(version)==originals[name]["version"],"all originals stable after packing")
        xz_id=identity(xz)
        chunks=[]
        records=[{"kind":"archive","xz":xz_id,"zip":zip_id,"original_files":len(names),
                  "all16_scientific_outputs_complete":complete,"source_exit":source_exit,
                  "scientific_adoption":False,"chunk_bytes":8192}]
        for offset in range(0,len(xz),8192):
            part=xz[offset:offset+8192]
            item={"offset":offset,"bytes":len(part),"sha256":hashlib.sha256(part).hexdigest()}
            chunks.append(item)
            records.append({"kind":"chunk",**item,"data_base64":base64.b64encode(part).decode("ascii")})
        RECORD.update(transport_complete=True,xz=xz_id,chunks=chunks,chunk_bytes=8192,
                      XZ_memory_dictionary_bytes=16<<20,compression_ratio_predicted=False,
                      log_reception_authenticated_here=False,
                      log_completion_requires_footer_and_all_chunk_SHA=True)
        receipt=canonical(RECORD)
        need(len(receipt)<=131072,"publication receipt bound")
        write(os.path.join(output,"PACK_RECEIPT.json"),receipt)
        records.append({"kind":"all16_complete" if complete else "actual_prefix_complete",
                        "transport_complete":True,"all16_scientific_outputs_complete":complete,
                        "xz":xz_id,"zip":zip_id,"receipt":identity(receipt),"chunks":len(chunks),
                        "source_exit":source_exit,"scientific_adoption":False})
        emit_records(b"NDU_SHARED_Z_ORIGINAL ",records)
        code=0 if complete else 2
    except Exception as exc:
        error={"type":type(exc).__name__,"message":str(exc)[:1024]}
        RECORD.update(error=error,transport_complete=False)
        if OUTPUT is not None:
            try:
                write(os.path.join(OUTPUT,"PACK_FAILURE.json"),canonical(RECORD))
            except Exception:
                pass
        print("NDU_SHARED_Z_PUBLICATION_UNKNOWN "+json.dumps(error,sort_keys=True),flush=True)
    print("NDU_SHARED_Z_PUBLICATION_END "+json.dumps({
        "exit_code":code,"transport_complete":RECORD["transport_complete"],
        "all16_scientific_outputs_complete":RECORD["all16_scientific_outputs_complete"],
        "zip_roundtrip_complete":RECORD["zip_roundtrip_complete"],
        "zip_log_emission_complete":RECORD["zip_log_emission_complete"],
        "completed_framed_log_bytes":RECORD["log_bytes_emitted"],
        "scientific_adoption":False,"wall_seconds":time.monotonic()-START_WALL,
        "cpu_seconds":time.process_time()-START_CPU,"error":error},sort_keys=True),flush=True)
    return code


if __name__=="__main__":
    raise SystemExit(main())
