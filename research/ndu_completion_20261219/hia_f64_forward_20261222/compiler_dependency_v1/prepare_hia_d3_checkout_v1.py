"""Materialize one fixed compiler checkout through normal Git; no build or model execution."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import stat
import subprocess
import sys
import time

ROOT=Path("/home/qian-qi/.cache/ndu-hia-fixed-compiler-d3-checkout-282018167c22-v1")
CHECKOUT=ROOT/"checkout"
GIT=Path("/usr/bin/git")
PYTHON=Path("/usr/bin/python3.14")
COMMIT="d3e2c90173cf733e42b299d0c4274df4b593a12f"
TREE="8d8b0fb8d015fb7edab302498bb9ed4c74ab6f49"
URL="https://github.com/TrillionniumFoundation/Hepta.git"
PINS={str(GIT):(4551864,"d568b97d259381d6dc350a67339e62f1043b8136a08783e1a956e0b80907aac7"),
      str(PYTHON):(7477160,"52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41")}
FIELDS=("st_dev","st_ino","st_size","st_mode","st_nlink","st_mtime_ns","st_ctime_ns")
START=time.monotonic()
COMMANDS=[]

def need(ok,label):
    if not ok:raise ValueError(label)

def guard():
    need(time.monotonic()-START<540,"checkout_total_540s")
    need(shutil.disk_usage(ROOT if ROOT.exists() else ROOT.parent).free>=512<<20,"keep_512MiB_free")

def raw(path,limit):
    guard()
    before=path.lstat()
    need(path.resolve(strict=True)==path and stat.S_ISREG(before.st_mode)
         and before.st_nlink==1 and before.st_size<=limit,"regular_bounded_checkout_file")
    with path.open("rb",buffering=0) as handle:
        opened=os.fstat(handle.fileno())
        need(all(getattr(before,k)==getattr(opened,k) for k in FIELDS),"opened_file_identity")
        chunks=[];returned=0
        while True:
            block=handle.read(min(65536,before.st_size+1-returned))
            returned+=len(block)
            need(returned<=before.st_size,"file_extent")
            if not block:break
            chunks.append(block)
        after=path.lstat();descriptor=os.fstat(handle.fileno())
        need(all(getattr(before,k)==getattr(after,k)==getattr(descriptor,k) for k in FIELDS),"file_changed")
    value=b"".join(chunks)
    need(len(value)==before.st_size,"complete_file")
    return value,before

def identity(path,pin):
    value,_=raw(path,pin[0])
    need((len(value),hashlib.sha256(value).hexdigest())==pin,"executable_identity")
    return value

def run(label,args,seconds):
    guard()
    out=ROOT/(label+".stdout");err=ROOT/(label+".stderr")
    env=os.environ.copy();env["GIT_TERMINAL_PROMPT"]="0"
    record={"label":label,"argv":args,"returncode":None,"complete":False}
    COMMANDS.append(record)
    with out.open("xb",buffering=0) as stdout,err.open("xb",buffering=0) as stderr:
        process=subprocess.run([str(GIT),*args],cwd=str(ROOT),env=env,stdin=subprocess.DEVNULL,
            stdout=stdout,stderr=stderr,timeout=min(seconds,max(1,539-(time.monotonic()-START))),check=False)
        stdout.flush();stderr.flush();os.fsync(stdout.fileno());os.fsync(stderr.fileno())
    record["returncode"]=process.returncode
    for label_path in (out,err):
        data,_=raw(label_path,2<<20)
        record[label_path.suffix[1:]]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
    record["complete"]=True
    need(process.returncode==0,"normal_git_"+label+"_failed")
    return raw(out,2<<20)[0]

def write(name,value):
    data=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(data)<=2<<20,"bounded_receipt")
    path=ROOT/name
    with path.open("xb",buffering=0) as handle:
        view=memoryview(data)
        while view:
            count=handle.write(view)
            need(type(count) is int and 0<count<=len(view),"receipt_write")
            view=view[count:]
        os.fsync(handle.fileno())
    need(raw(path,2<<20)[0]==data,"receipt_readback")
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}

def main():
    need(sys.flags.isolated==sys.flags.no_site==sys.flags.dont_write_bytecode==1
         and sys.flags.optimize==0 and __debug__ and Path(sys.executable).resolve()==PYTHON,"isolated_invocation")
    need(not ROOT.exists() and not ROOT.is_symlink() and ROOT.parent.resolve()==ROOT.parent,"fresh_owned_checkout_root")
    need(shutil.disk_usage(ROOT.parent).free>=1<<30,"start_1GiB_free")
    for path,pin in PINS.items():identity(Path(path),pin)
    ROOT.mkdir(mode=0o700)
    resource.setrlimit(resource.RLIMIT_FSIZE,(128<<20,128<<20))
    run("01_init",["init",str(CHECKOUT)],30)
    run("02_fetch",["-C",str(CHECKOUT),"fetch","--depth=1",URL,COMMIT],240)
    run("03_checkout",["-C",str(CHECKOUT),"checkout","--detach","FETCH_HEAD"],120)
    head=run("04_identity",["-C",str(CHECKOUT),"rev-parse","HEAD","HEAD^{tree}"],30)
    need(head.decode().splitlines()==[COMMIT,TREE],"fixed_git_commit_tree")
    need(run("05_status",["-C",str(CHECKOUT),"status","--porcelain=v1","--untracked-files=all"],30)==b"","clean_checkout")
    tree=run("06_inventory",["-C",str(CHECKOUT),"ls-tree","-rz","HEAD"],30)
    inventory={};total=0
    for record in tree.split(b"\0"):
        if not record:continue
        metadata,name=record.split(b"\t",1);mode,kind,oid=metadata.split()
        relative=name.decode("utf-8")
        need(mode==b"100644" and kind==b"blob" and not Path(relative).is_absolute()
             and ".." not in Path(relative).parts and relative not in inventory,"fixed_regular_git_entry")
        data,info=raw(CHECKOUT/relative,8<<20)
        need(not info.st_mode&0o111,"tracked_mode")
        actual=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        need(actual==oid.decode(),"git_blob_identity")
        inventory[relative]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"git_blob":actual}
        total+=len(data)
        need(len(inventory)<=2580 and total<=72216576,"fixed_tree_extent")
    need(len(inventory)==2580 and total==72216576,"complete_tree_extent")
    contract=inventory["docs/HIA_SELFHOST_CORE_SUPPORT.json"]
    need(contract["bytes"]==171295 and contract["sha256"]=="bc309c5904b12ed57b8530b71de18c9044b4d24cd87c9f4fe5768e77e6b21257","fixed_contract")
    cold=json.loads(raw(CHECKOUT/"docs/HIA_SELFHOST_CORE_SUPPORT.json",1<<20)[0])["source_identity"]["files"]
    need(len(cold)==915 and all(inventory.get(n,{}).get("sha256")==s for n,s in cold.items()),"all_915_cold_members")
    for path,pin in PINS.items():identity(Path(path),pin)
    need(run("07_final_status",["-C",str(CHECKOUT),"status","--porcelain=v1","--untracked-files=all"],30)==b"","final_clean_checkout")
    disk_bytes=0;disk_files=0
    for folder,dirs,files in os.walk(ROOT,followlinks=False):
        for name in dirs:need(not (Path(folder)/name).is_symlink(),"no_checkout_directory_symlinks")
        for name in files:
            p=Path(folder)/name;s=p.lstat()
            need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,"no_checkout_special_files")
            disk_files+=1;disk_bytes+=s.st_size
            need(disk_files<=6000 and disk_bytes<=256<<20,"checkout_disk_cap")
    result={"schema":"hepta.ndu.fixed-d3-checkout.v1","complete":True,"commit":COMMIT,"tree":TREE,
        "checkout":str(CHECKOUT),"files":inventory,"tracked_files":len(inventory),"tracked_bytes":total,
        "cold_members":len(cold),"commands":COMMANDS,"disk_files_before_receipt":disk_files,
        "disk_bytes_before_receipt":disk_bytes,"wall_before_receipt_seconds":time.monotonic()-START,
        "builds":0,"model_calls":0,"dependency_installs":0,"old_checkouts_modified":False}
    receipt=write("RESULT.json",result)
    directory=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(directory)
    finally:os.close(directory)
    guard()
    print(json.dumps({"complete":True,"checkout":str(CHECKOUT),"tracked_files":2580,
        "tracked_bytes":total,"cold_members":915,"result":receipt},sort_keys=True),flush=True)
    guard()
    return 0

if __name__=="__main__":
    try:raise SystemExit(main())
    except Exception as error:
        if ROOT.is_dir():
            try:write("FAILURE.json",{"complete":False,"error_type":type(error).__name__,
                "error":str(error),"commands":COMMANDS,"builds":0,"model_calls":0})
            except Exception:pass
        raise
