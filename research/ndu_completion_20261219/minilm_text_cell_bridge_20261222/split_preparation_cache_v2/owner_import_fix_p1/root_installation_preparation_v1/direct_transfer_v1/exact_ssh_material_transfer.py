"""Exact bounded transfer over the two already authenticated SSH channels."""
import base64
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import stat
import sys
import time

ROOT=Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2")
PACK=ROOT/"transport_materials_to_desktop_v1"
RECEIVED=ROOT/"received_material_parts_v1"
INPUTS=ROOT/"prepare_inputs_v1"
START=time.monotonic()
IO=dict(file_read_bytes=0,stdin_bytes=0,stdout_bytes=0,destination_bytes=0,opens=0,closes=0,fsyncs=0)
CREATED,BEFORE,AFTER={},{},{}
MODE=CONFIG_SHA=None

def need(ok,why):
    if not ok:
        raise ValueError(why)

def timeout(signum,frame):
    raise TimeoutError("fixed540second_transfer_deadline")

def clock():
    need(time.monotonic()-START<540,"transfer_deadline")

def stamp(st):
    return [st.st_dev,st.st_ino,st.st_mode,st.st_uid,st.st_gid,
            st.st_nlink,st.st_size,st.st_mtime_ns,st.st_ctime_ns]

def canonical(path):
    need(path.is_absolute() and path.resolve(strict=True)==path
         and not any(p.is_symlink() for p in (path,*path.parents)),"canonical_no_symlink")

def closed(fd):
    os.close(fd)
    IO["closes"]+=1

def observe(path,expected,emit=False):
    clock()
    canonical(path)
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_uid==1000 and before.st_nlink==1
         and stat.S_IMODE(before.st_mode) in (0o600,0o644)
         and before.st_size==expected["bytes"]<=40<<20,"exact_owned_regular_file")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    IO["opens"]+=1
    digest,count=hashlib.sha256(),0
    try:
        need(stamp(os.fstat(fd))==stamp(before),"opened_file_identity")
        while True:
            clock()
            block=os.read(fd,min(65536,before.st_size-count+1))
            IO["file_read_bytes"]+=len(block)
            need(IO["file_read_bytes"]<=512<<20,"file_read_budget")
            count+=len(block)
            need(count<=before.st_size,"file_did_not_grow")
            if not block:
                break
            digest.update(block)
            if emit:
                sys.stdout.buffer.write(block)
                IO["stdout_bytes"]+=len(block)
        need(count==expected["bytes"] and digest.hexdigest()==expected["sha256"]
             and stamp(os.fstat(fd))==stamp(before)
             and stamp(path.lstat())==stamp(before),"whole_pin_and_metadata")
    finally:
        closed(fd)
    return dict(pin=expected,metadata=stamp(before))

def line_out(value):
    raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(raw)<=16384,"bounded_protocol_line")
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    IO["stdout_bytes"]+=len(raw)

def line_in():
    raw=sys.stdin.buffer.readline(16385)
    IO["stdin_bytes"]+=len(raw)
    need(len(raw)<=16384 and raw.endswith(b"\n"),"complete_bounded_protocol_line")
    return json.loads(raw)

def directory(path):
    canonical(path)
    st=path.lstat()
    need(stat.S_ISDIR(st.st_mode) and st.st_uid==1000
         and stat.S_IMODE(st.st_mode)==0o700,"owned_private_destination_directory")

def receive_file(row):
    path,expected=Path(row["destination"]),row["pin"]
    directory(path.parent)
    need(not os.path.lexists(path),"create_only_destination")
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
    IO["opens"]+=1
    CREATED[row["name"]]=dict(path=str(path),intended=expected,complete=False,bytes=0)
    digest,count=hashlib.sha256(),0
    try:
        while count<expected["bytes"]:
            clock()
            block=sys.stdin.buffer.read(min(65536,expected["bytes"]-count))
            need(bool(block),"source_stream_not_truncated")
            IO["stdin_bytes"]+=len(block)
            digest.update(block)
            pos=0
            while pos<len(block):
                clock()
                n=os.write(fd,block[pos:])
                need(n>0,"write_progress")
                pos+=n
                IO["destination_bytes"]+=n
                CREATED[row["name"]]["bytes"]+=n
            count+=len(block)
        need(count==expected["bytes"] and digest.hexdigest()==expected["sha256"],
             "received_complete_file_SHA256")
        os.fsync(fd)
        IO["fsyncs"]+=1
        need(os.fstat(fd).st_size==count,"complete_destination_length")
    finally:
        closed(fd)
    obs=observe(path,expected)
    CREATED[row["name"]].update(complete=True,readback=obs)
    return obs

def admit():
    global MODE,CONFIG_SHA
    need(len(sys.argv)==4 and sys.argv[1] in ("send","receive"),"fixed_mode_arguments")
    MODE=sys.argv[1]
    raw=base64.b64decode(sys.argv[2],validate=True)
    need(len(raw)<=32768 and hashlib.sha256(raw).hexdigest()==sys.argv[3],"whole_config_pin")
    CONFIG_SHA=sys.argv[3]
    cfg=json.loads(raw)
    need(cfg["schema"]=="hepta.fixed-ssh-material-transfer.v1"
         and cfg["source_host"]=="qian-qi-ROG-Flow-Z13-GZ302EA-GZ302EA"
         and cfg["destination_host"]=="qian-qi"
         and cfg["source_original_H"]=="1a2b5851081-d253-38f27"
         and platform.node()==cfg["source_host" if MODE=="send" else "destination_host"]
         and platform.machine()=="x86_64" and os.getuid()==1000,"observed_exact_user_host")
    rows=cfg["files"]
    names={"PACK.json","RESULT.json","OUTPUT_MANIFEST.json","LOCATE.desktop.json",
           *("part_%03d.gz"%i for i in range(7))}
    need(type(rows)is list and len(rows)==11 and {r["name"] for r in rows}==names
         and sum(r["pin"]["bytes"] for r in rows)==128390182,"fixed_complete_eleven_file_set")
    for row in rows:
        name=row["name"]
        src=INPUTS/name if name=="LOCATE.desktop.json" else PACK/name
        dst=INPUTS/name if name=="LOCATE.desktop.json" else RECEIVED/name
        need(row["source"]==str(src) and row["destination"]==str(dst),"fixed_transfer_paths")
        need(type(row["pin"]["bytes"])is int and 0<row["pin"]["bytes"]<=40<<20
             and len(row["pin"]["sha256"])==64
             and set(row["pin"]["sha256"])<=set("0123456789abcdef"),"bounded_exact_pin")
    return cfg,rows

def main():
    error=None
    try:
        signal.signal(signal.SIGALRM,timeout)
        signal.alarm(540)
        os.umask(0o077)
        cfg,rows=admit()
        if MODE=="send":
            for row in rows:
                BEFORE[row["name"]]=observe(Path(row["source"]),row["pin"])
            line_out(dict(schema="hepta.fixed-file-stream-header.v1",config_sha256=CONFIG_SHA,
                          file_count=11,bytes=128390182,preflight_complete=True))
            for row in rows:
                current=observe(Path(row["source"]),row["pin"],True)
                need(current==BEFORE[row["name"]],"unchanged_source_during_stream")
            for row in rows:
                AFTER[row["name"]]=observe(Path(row["source"]),row["pin"])
            need(BEFORE==AFTER,"all_original_sources_unchanged")
            line_out(dict(schema="hepta.fixed-file-stream-footer.v1",config_sha256=CONFIG_SHA,
                          passed=True,source_before=BEFORE,source_after=AFTER,io=dict(IO)))
        else:
            directory(ROOT)
            directory(RECEIVED)
            directory(INPUTS)
            need(not os.listdir(RECEIVED),"empty_original_receiving_directory")
            for row in rows:
                need(not os.path.lexists(row["destination"]),"all_destinations_absent_before_write")
            fs=os.statvfs(ROOT)
            need(fs.f_bavail*fs.f_frsize>=(12<<30)+128390182,"original12GiB_floor_plus_transfer")
            header=line_in()
            need(header==dict(schema="hepta.fixed-file-stream-header.v1",config_sha256=CONFIG_SHA,
                 file_count=11,bytes=128390182,preflight_complete=True),"complete_pinned_stream_header")
            for row in rows:
                BEFORE[row["name"]]=receive_file(row)
            footer=line_in()
            need(footer["schema"]=="hepta.fixed-file-stream-footer.v1"
                 and footer["config_sha256"]==CONFIG_SHA and footer["passed"]is True
                 and footer["source_before"]==footer["source_after"]
                 and set(footer["source_after"])=={r["name"]for r in rows},
                 "source_complete_footer_and_unchanged_originals")
            need(sys.stdin.buffer.read(1)==b"","no_trailing_source_bytes")
            for row in rows:
                need(footer["source_after"][row["name"]]["pin"]==row["pin"],"original_source_pin")
                AFTER[row["name"]]=observe(Path(row["destination"]),row["pin"])
                need(AFTER[row["name"]]==BEFORE[row["name"]],"stable_received_full_readback")
            for path in (RECEIVED,INPUTS):
                fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
                IO["opens"]+=1
                try:
                    os.fsync(fd)
                    IO["fsyncs"]+=1
                finally:
                    closed(fd)
            fs=os.statvfs(ROOT)
            need(fs.f_bavail*fs.f_frsize>=12<<30,"final_original12GiB_floor")
        clock()
        need(IO["opens"]==IO["closes"],"all_transfer_file_descriptors_closed")
    except BaseException as exc:
        error=dict(type=type(exc).__name__,message=str(exc)[:2000])
    result=dict(schema="hepta.fixed-ssh-material-transfer-result.v1",mode=MODE,
                config_sha256=CONFIG_SHA,passed=error is None,first_error=error,
                created=CREATED,source_or_destination_before=BEFORE,after=AFTER,
                io=IO,elapsed_seconds=time.monotonic()-START,
                model_calls=0,qualification_calls=0,automatic_retry=False)
    destination=sys.stderr if MODE=="send" else sys.stdout
    print(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False),file=destination,flush=True)
    return 0 if error is None else 1

if __name__=="__main__":
    raise SystemExit(main())
