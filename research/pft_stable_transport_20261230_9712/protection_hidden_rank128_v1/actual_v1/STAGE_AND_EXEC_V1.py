"""Create-only source staging and same-PID exec for one fixed rank audit."""
import hashlib, json, os, resource, stat, sys, time
from pathlib import Path
ROOT = Path("/home/qian-qi/pft971240-protection-rank128-v1")
BUNDLE_BYTES = 123491
BUNDLE_SHA = "c575c95c038dae9cfc6ca9b82e173f3dc6fce5c9e26cae22764ee652253d1f9b"
PINS = {"source/rank128_core.py":{"bytes":18710,"sha256":"763c74ccc3d99ab7d7a1928e28bd7fb2a290f52719531c7f9480b21f12ad51bf"},"source/run_rank128.py":{"bytes":7154,"sha256":"f057816be3207c74c2cfbc3b6d8b200eff224a4d442dc1c33bc35ebe38e554c0"},"input/INPUT.json":{"bytes":95559,"sha256":"04756c8354112a3c43253864760d30a3c1b3a204e5f4739f62f8f20e866add04"}}
def need(ok, code):
    if not ok:
        raise RuntimeError(code)
def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def read_same(path, pin):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size == pin["bytes"], "SOURCE_TYPE_SIZE")
        raw = os.read(fd, pin["bytes"] + 1)
        after = os.fstat(fd)
        fields = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        need(fields(before) == fields(after) and ident(raw) == pin, "SOURCE_IDENTITY")
        return raw
    finally:
        os.close(fd)
def save(path, raw):
    with path.open("xb") as f:
        need(f.write(raw) == len(raw), "SHORT_WRITE")
        f.flush()
        os.fsync(f.fileno())
    return ident(raw)
need(sys.platform.startswith("linux") and sys.flags.isolated == 1 and sys.dont_write_bytecode, "LINUX_ISOLATED")
os.umask(0o077)
cpu = min(os.sched_getaffinity(0))
os.sched_setaffinity(0, {cpu})
resource.setrlimit(resource.RLIMIT_CPU, (30,35))
resource.setrlimit(resource.RLIMIT_AS, (268435456,268435456))
resource.setrlimit(resource.RLIMIT_CORE, (0,0))
if os.nice(0) < 15:
    os.nice(15 - os.nice(0))
raw = sys.stdin.buffer.read(262145)
need(len(raw) == BUNDLE_BYTES and ident(raw)["sha256"] == BUNDLE_SHA, "BUNDLE_IDENTITY")
bundle = json.loads(raw)
need(set(bundle) == {"schema","files"} and bundle["schema"] == "pft.rank128.create-only.bundle.v1", "BUNDLE_SCHEMA")
need(type(bundle["files"]) is dict and set(bundle["files"]) == set(PINS), "BUNDLE_FILES")
ROOT.mkdir(mode=0o700, exist_ok=False)
(ROOT / "source").mkdir(mode=0o700, exist_ok=False)
(ROOT / "input").mkdir(mode=0o700, exist_ok=False)
written = {}
for name, pin in PINS.items():
    text = bundle["files"][name]
    need(type(text) is str, "TEXT_TYPE")
    data = text.encode("utf-8")
    need(ident(data) == pin, "BUNDLE_MEMBER_IDENTITY")
    written[name] = save(ROOT / name, data)
    need(read_same(ROOT / name, pin) == data, "STAGED_READBACK")
argv = ["/usr/bin/python3", "-I", "-B", str(ROOT / "source/run_rank128.py")]
receipt = {"schema":"pft.rank128.create-only.staging.v1","status":"SOURCES_STAGED_ABOUT_TO_EXEC",
           "pid":os.getpid(),"same_pid_exec":True,"new_children":0,
           "scientific_result_known":False,"automatic_retry":False,
           "bundle_identity":ident(raw),"source_pins":written,"argv":argv,
           "applied_limits":{"cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
              "address_space":list(resource.getrlimit(resource.RLIMIT_AS)),
              "affinity":sorted(os.sched_getaffinity(0)),"nice":os.nice(0)}}
receipt_bytes = (json.dumps(receipt,sort_keys=True,separators=(",",":"),ensure_ascii=True)+"\n").encode("ascii")
save(ROOT / "STAGING_RECEIPT.json", receipt_bytes)
fd = os.open(ROOT / "input/INPUT.json", os.O_RDONLY | os.O_NOFOLLOW)
before = os.fstat(fd)
need(stat.S_ISREG(before.st_mode) and before.st_size == PINS["input/INPUT.json"]["bytes"], "STDIN_TYPE_SIZE")
data = os.read(fd, before.st_size + 1)
after = os.fstat(fd)
fields = lambda x: (x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
need(fields(before) == fields(after) and ident(data) == PINS["input/INPUT.json"], "STDIN_IDENTITY")
need(os.lseek(fd,0,os.SEEK_SET) == 0, "STDIN_REWIND")
os.dup2(fd,0,inheritable=True)
if fd != 0:
    os.close(fd)
os.execv(argv[0],argv)
