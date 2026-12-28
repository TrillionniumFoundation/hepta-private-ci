"""Common fixed read-only checks. No checkpoint or session artifacts in this directory at install."""
from pathlib import Path
import base64, hashlib, json, os, stat, sys

HOME=Path(__file__).resolve().parent
CODE=HOME.parent/"hepta-hcsn-ce49-v2-2182140c-run01"
REBUILT=HOME.parent/"hepta-hcsn-ce49-shards-2182140c-68"/"first"/"reconstructed"
INBOX=HOME/"received"
FILES={"ADOPTED.json":139,"transition.json":5988,"head_edit.json":1574,"head_edit.npz":33806,"state.npz":198478}
MANIFEST="c66770794b9e197677d8e43bf996466c7853e254d4507988b661f2087361b55c"
COMMIT="2182140cc7345f7901e5e6541736449bcb6163ce"
PLAN="a013ec026b1dfcaf7774c9c6751b058046ee489b376e4f618689a20f66e0cec9"

class Stop(Exception):
    pass

def require(ok,label):
    if not ok:
        raise Stop(label)

def enc(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def st(path):
    a=path.lstat()
    require(stat.S_ISREG(a.st_mode),"regular_file")
    return (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)

def direct(folder):
    require(folder.is_dir() and folder.resolve()==folder,"direct_directory")

def read(path,max_bytes=2_097_152,*,exact=None,digest=None):
    sig=st(path)
    require(0<sig[2]<=max_bytes and (exact is None or sig[2]==exact),"artifact_size")
    with os.fdopen(os.open(path,os.O_NOFOLLOW|os.O_RDONLY),"rb") as stream:
        event=os.fstat(stream.fileno())
        require(sig==(event.st_dev,event.st_ino,event.st_size,event.st_mtime_ns,event.st_ctime_ns),"same_file")
        raw=stream.read(max_bytes+1)
    require(len(raw)==sig[2] and sig==st(path),"stable_artifact")
    require(digest is None or sha(raw)==digest,"content_pin")
    return raw

def environment():
    require(HOME.name=="hepta-hcsn-ce49-receive-2182140c-71" and Path.cwd()==HOME,"experiment_dir")
    require(sys.flags.dont_write_bytecode and sys.flags.isolated and not sys.flags.optimize,"interpreter")
    require(os.environ.get("OMP_NUM_THREADS")=="2" and
            all(os.environ.get(k) in ("",None) for k in ("CUDA_VISIBLE_DEVICES","HIP_VISIBLE_DEVICES","ROCR_VISIBLE_DEVICES")),"cpu_configuration")
    direct(HOME)
    direct(CODE)
    direct(REBUILT)

def source_pins():
    plan=json.loads(read(HOME/"v2_plan.json",digest=PLAN))
    expected=plan["sources"]
    require(plan["commit"]==COMMIT and len(expected)==20,"release")
    direct(CODE/"tools")
    listed=set()
    for name in (CODE/"tools").rglob("*"):
        require(not name.is_symlink(),"direct_source")
        if name.is_file():
            listed.add(name.relative_to(CODE).as_posix())
    require(listed==set(expected),"source_inventory")
    for name,spec in expected.items():
        data=read(CODE/name,exact=spec["bytes"],digest=spec["sha256"])
        require(hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data,usedforsecurity=False).hexdigest()==spec["blob"],"blob")
    return sha(enc(expected))

def base_observation():
    # Only metadata plus the known manifest here. Native load_direct_stem verifies
    # and reads all checkpoint bytes independently during the actual resume.
    obj=json.loads(read(REBUILT/"manifest.json",exact=157826,digest=MANIFEST))
    inventory={"manifest.json":157826}
    for i,row in enumerate(obj["tensors"]):
        c,=row["chunks"]
        require(c["file"]==f"chunk_{i:08d}.npy" and c["file_bytes"]==128+4*row["numel"],"chunk_layout")
        inventory[c["file"]]=c["file_bytes"]
    require(len(inventory)==209 and sum(inventory.values())==403480818 and
            set(p.name for p in REBUILT.iterdir())==set(inventory),"checkpoint_inventory")
    observed={k:st(REBUILT/k) for k in sorted(inventory)}
    require(all(sig[2]==inventory[key] for key,sig in observed.items()),"checkpoint_sizes")
    return sha(enc(observed))

def storage_observation():
    direct(INBOX)
    require(set(p.name for p in INBOX.iterdir())==set(FILES),"five_members")
    seen={}
    for name,n in FILES.items():
        path=INBOX/name
        require(stat.S_IMODE(path.stat().st_mode)==0o400 and path.stat().st_nlink==1,"one_readonly_copy")
        # Only fingerprint bytes here. The caller's semantic expectations never
        # come from these five files. LocalSession.resume checks them natively.
        seen[name]=sha(read(path,exact=n))
    return sha(enc(seen))

def safe_failure(error,stage):
    print(enc(dict(status="failed",stage=stage,error=type(error).__name__,
        condition=str(error) if isinstance(error,Stop) else "withheld")).decode(),flush=True)
