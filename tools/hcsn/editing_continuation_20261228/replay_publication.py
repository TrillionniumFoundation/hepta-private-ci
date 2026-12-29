"""Capture and replay the two original editing publications at their frozen source tree."""
import argparse
from hashlib import sha256
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile
from zipfile import ZIP_STORED,ZipFile,ZipInfo

COMMIT = "6f9c1d5adba582098378573a56cee66a112c15ec"
TREE = "a631a7f6830d77f69c54febe7145b5ed51d3e1d8"
EDIT = "research/hcsn_continuation_20261228/editing"
SRC = "tools/hcsn/editing_continuation_20261228"
STEM = "tools/hcsn/direct_stem_20261227"
FINISH = EDIT+"/results/pocket4_v1/QUALIFICATION_STATUS.json"
BASE = EDIT+"/PUBLICATION_MANIFEST.json"
BRIDGE = EDIT+"/native_bridge"
NATIVE = BRIDGE+"/PUBLICATION_MANIFEST.json"
M0 = "08fe5268eb3a909a6aa6d03e646eabb8612a34fdcc98f1e6144de15ab03e91db"
STATUS = "341dab5a675954d781987cc0b559a0bf7fdef1184a4ea801dfef487a98337a99"


def require(test,reason):
    if not test:
        raise ValueError(reason)


def digest(b):
    return sha256(b).hexdigest()


def body(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def git(repo,*args,data=None):
    env = dict(os.environ,GIT_NO_REPLACE_OBJECTS="1",GIT_TERMINAL_PROMPT="0",LC_ALL="C")
    return subprocess.run(["git","-C",str(repo),*args],input=data,env=env,check=True,
                          stdout=subprocess.PIPE).stdout


def catalog(repo):
    require(git(repo,"rev-parse",COMMIT+"^{tree}").decode().strip()==TREE,"tree pin")
    records = {}
    for x in git(repo,"ls-tree","-r","-z",TREE).split(b"\0"):
        if not x:
            continue
        meta,p = x.split(b"\t",1)
        mode,kind,oid = meta.decode().split()
        if kind=="blob" and mode in ("100644","100755"):
            records[p.decode()] = (mode,oid)
    return records


def blobset(repo,paths,entries):
    ids = sorted({entries[p][1] for p in paths})
    data = io.BytesIO(git(repo,"cat-file","--batch",data=("\n".join(ids)+"\n").encode()))
    blocks = {}
    for name in ids:
        oid,kind,n = data.readline().decode().strip().split()
        require(oid==name and kind=="blob","blob selection")
        block = data.read(int(n))
        require(len(block)==int(n) and data.read(1)==b"\n","short read")
        blocks[name] = block
    require(not data.read(),"extra reply")
    return {k:blocks[entries[k][1]] for k in paths}


def required(files):
    def get(name):
        return json.loads(files[name])
    want = set()
    for manifest in (BASE,NATIVE):
        v = get(manifest)
        keys = [row["path"] for row in v["files"]]
        require(len(keys)==len(set(keys)),"publication repeated member")
        want.update(keys)
    want.update(rec["path"] for rec in get(EDIT+"/results/pocket4_v1/STAGING.json")["files"])
    for path,name in ((BRIDGE+"/FROZEN_SOURCES.json","source_sha256"),
                      (SRC+"/native_bridge/PROTOCOL.json","frozen_inputs"),
                      (BRIDGE+"/CAPSULE_SOURCE.json","original_source_sha256"),
                      (BRIDGE+"/fixtures/PRODUCER.json","source"),
                      (BRIDGE+"/native_qualification/EXECUTION.json","source_before")):
        want.update(get(path)[name])
    return want


def inventory(repo):
    db = catalog(repo)
    paths = sorted(k for k in db if k.startswith((SRC+"/",EDIT+"/",STEM+"/")))
    files = blobset(repo,paths,db)
    more = sorted(required(files)-files.keys())
    require(set(more)<=db.keys(),str(set(more)-db.keys()))
    return db,files,more

MEMBERS = 575
NAMES = "d7653aabe59b95de36b00771ca7063f228d31d53b2a89e8d3b6de337efca4d7f"
M1 = "df489929e0f23680a86f82e2b21f1210f735e6727c634a41c076cceb88fd3c99"


def validate(files):
    require(len(files)==MEMBERS and digest(body({p:digest(b) for p,b in files.items()}))==NAMES,
            "frozen file map")
    require(len(files[FINISH])==732 and digest(files[FINISH])==STATUS,"historical finish receipt")
    require(required(files)<=files.keys(),"missing source")
    for name,pin,count in ((BASE,M0,290),(NATIVE,M1,82)):
        require(digest(files[name])==pin,"manifest pin")
        publication = json.loads(files[name])
        require(len(publication["files"])==count,"member count")
        for row in publication["files"]:
            blob = files[row["path"]]
            require(len(blob)==row["bytes"] and digest(blob)==row["sha256"],"member "+row["path"])
    require(json.loads(files[NATIVE])["prior_publication_manifest_sha256"]==M0,"predecessor")


def pack(repo):
    db,files,extra = inventory(repo)
    files.update(blobset(repo,extra,db))
    validate(files)
    rows = []
    stream = io.BytesIO()
    with ZipFile(stream,"w",compression=ZIP_STORED,allowZip64=False) as archive:
        def add(name,data):
            info = ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.create_system = 3
            info.external_attr = 0o100400<<16
            archive.writestr(info,data)
        for name in sorted(files):
            raw = files[name]
            mode,oid = db[name]
            rows.append([name,mode,oid,len(raw),digest(raw)])
            add(name,raw)
        index = dict(schema="hepta.hcsn.frozen-source.v1",commit=COMMIT,tree=TREE,names=NAMES,rows=rows)
        add("INDEX.json",body(index))
    return stream.getvalue()


def inspect(raw,pin):
    require(pin==OBJECT and digest(raw)==pin,"external object")
    with ZipFile(io.BytesIO(raw)) as archive:
        index = json.loads(archive.read("INDEX.json"))
        require(index["commit"]==COMMIT and index["tree"]==TREE and index["names"]==NAMES,
                "frozen publication identity")
        names = [row[0] for row in index["rows"]]
        require(len(names)==MEMBERS and sorted(set(names))==names and
                archive.namelist()==names+["INDEX.json"],"inventory")
        files = {}
        for name,mode,oid,size,h in index["rows"]:
            path = PurePosixPath(name)
            require(not path.is_absolute() and ".." not in path.parts and str(path)==name and
                    "\\" not in name and mode in ("100644","100755"),"path")
            data = archive.read(name)
            require(size==len(data) and digest(data)==h and len(oid)==40,name)
            files[name] = data
    validate(files)
    return files


def save(repo,destination,pin):
    raw = pack(repo)
    require(pin==OBJECT and digest(raw)==pin,"noncanonical package")
    dest = Path(destination)
    dest.mkdir(mode=0o700,parents=True,exist_ok=True)
    location = dest/(pin+".zip")
    if not location.exists():
        fd,tmp = tempfile.mkstemp(dir=dest)
        try:
            with os.fdopen(fd,"wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
                os.fchmod(f.fileno(),0o400)
            os.link(tmp,location)
        finally:
            os.unlink(tmp)
    require(location.is_file() and not location.is_symlink(),"object path")
    inspect(location.read_bytes(),pin)
    return dict(archive=pin,bytes=len(raw),file_count=MEMBERS,files=NAMES,
                source=COMMIT,tree=TREE,base=M0,bridge=M1,finish=STATUS)


def replay(raw,pin):
    files = inspect(raw,pin)
    with tempfile.TemporaryDirectory() as work:
        base = Path(work)
        for name,data in files.items():
            file = base/name
            file.parent.mkdir(parents=True,exist_ok=True)
            with file.open("xb") as f:
                f.write(data)
        command = """
import json, runpy
from pathlib import Path
a = runpy.run_path("tools/hcsn/editing_continuation_20261228/verify_collection.py")["verify"]()
b = {"schema":"hepta.hcsn.native-event-collection-verification.v1","passed":False,"checks":[]}
runpy.run_path("research/hcsn_continuation_20261228/editing/native_bridge/verify_native_collection.py")["verify"](b)
print(json.dumps([a,b],sort_keys=True,allow_nan=False))
"""
        result = subprocess.run([sys.executable,"-I","-B","-c",command],cwd=base,
                                check=True,capture_output=True,timeout=120)
        a,b = json.loads(result.stdout)
        original = json.loads(files[EDIT+"/results/COLLECTION_VERIFICATION.json"])
        other = json.loads(files[BRIDGE+"/COLLECTION_VERIFICATION.json"])
        for x,y in ((a,original),(b,other)):
            require(body(x)==body(y),"saved fields differ "+str(sorted(k for k in x.keys()|y.keys()
                     if body(x.get(k))!=body(y.get(k)))))
        require(a["passed"] and b["passed"] and len(b["checks"])==25 and
                all(row["passed"] for row in b["checks"]),"verification")
        require(all((base/name).read_bytes()==data for name,data in files.items()),"changed file")
        return dict(archive=pin,verified=MEMBERS,inner_checks=[row["checks"] for row in a["runs"]],
                    original_archive_members=a["archive_members_verified"],
                    remaining_checks=len(b["checks"]),native_archive_members=b["original_members"],
                    report_sha256=[digest(body(x)) for x in (a,b)],same_fields=True,
                    new_training=0,new_native_runs=0,scope="historical publication only")

OBJECT = "e9e906caafab9eab40ea4d3f1b709d1c04489741a828fadb974a9dcd8e47af45"
LIVE_RECEIPT = EDIT+"/results/pocket4_v1/PROCESS_FINISH.json"


def mirror(repository):
    path = Path(repository)/LIVE_RECEIPT
    require(path.is_file() and not path.is_symlink(),"missing process receipt")
    require(digest(path.read_bytes())==STATUS,"changed process receipt")
    return STATUS


def check_archive(archive):
    path = Path(archive)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size==10998189,
            "object locator")
    return replay(path.read_bytes(),OBJECT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_mutually_exclusive_group(required=True)
    command.add_argument("--capture",type=Path,help="External object directory")
    command.add_argument("--archive",type=Path,help="Existing frozen archive")
    parser.add_argument("--repository",type=Path,default=Path(__file__).resolve().parents[3])
    parser.add_argument("--check-mirror",action="store_true")
    args = parser.parse_args()
    report = {"purpose":"historical byte replay","eligible_for_current_training":False}
    if args.capture:
        require(not args.capture.resolve().is_relative_to(args.repository.resolve()),
                "keep frozen publication outside the current repository")
        report["capture"] = save(args.repository,args.capture,OBJECT)
        path = args.capture/(OBJECT+".zip")
    else:
        path = args.archive
    if args.check_mirror:
        report["current_receipt"] = mirror(args.repository)
    report["replay"] = check_archive(path)
    sys.stdout.buffer.write(body(report))


if __name__=="__main__":
    main()
