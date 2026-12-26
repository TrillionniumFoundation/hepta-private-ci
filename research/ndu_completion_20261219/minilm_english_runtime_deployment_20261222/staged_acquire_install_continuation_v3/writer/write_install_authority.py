"""Write only the approved fixed MiniLM install authority; never run the installer."""
import sys, os, stat, time, json, hashlib

ROOT = "/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2"
SOURCE_NAME, TRANSPORT_NAME = "source_v3", "transport_v3"
AUTH_NAME, ACQUIRE_NAME = "AUTH.install.json", "AUTH.acquire.json"
PARENT_SOURCE_PUBLICATION = "d53c5c004ca264c8bfbb430912f2db272bf0f404"
FREEZE_PIN = {"bytes":2594,"sha256":"0490be6e672eb3286bf37e704c52ab329d500c78ff614d1d8822319f6288b6ae"}
INSTALL_TEMPLATE_PIN = {"bytes":9763,"sha256":"0775da5617b7760f94ce033adafe41392467a149a847cfa2f351c2b0352d80f3"}
ACQUIRE_TEMPLATE_PIN = {"bytes":9625,"sha256":"909ae3c615f93879dd8c799b702b7b92593eeb225eff26fa4c754984470fed92"}
RECEIPT = "MATERIALIZATION_INSTALL_AUTH_v2.json"
OUTPUTS = {"install_v3", "venv_v1"}
START = time.monotonic()
DEADLINE = START + 30
FD, CLEANUP, WRITES, FINAL, WRITE_PREFIX = {}, [], {}, {}, []
INITIAL, AFTER, TRANSPORT_BEFORE, TRANSPORT_AFTER = {}, {}, {}, {}
CFG, CONFIG_PIN = {}, None
INPUTS_BEFORE, INPUTS_AFTER = {}, {}
IO = {"read_requested": 0, "read_bytes": 0, "read_calls": 0,
      "write_bytes": 0, "write_calls": 0, "opens": 0,
      "metadata_calls": 0, "directory_entries": 0, "fsync_calls": 0}
FIRST = None

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def tick():
    need(time.monotonic() <= DEADLINE, "materialization_deadline")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def pin(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def hexword(value, length):
    return type(value) is str and len(value) == length and set(value) <= set("0123456789abcdef") and value != "0" * length

def stamp(s):
    return [str(v) for v in (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
                            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)]

def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate_JSON_key")
        result[key] = value
    return result

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))

def remember(error):
    global FIRST
    if FIRST is None:
        FIRST = {"type": type(error).__name__, "message": str(error)[:2000]}

def open_fd(key, path, flags, mode=0o600, directory=None):
    tick()
    need(key not in FD and len(FD) < 16 and IO["opens"] < 128, "descriptor_budget")
    IO["opens"] += 1
    fd = os.open(path, flags | os.O_NOFOLLOW, mode, dir_fd=directory)
    FD[key] = fd
    return fd

def close(key):
    fd = FD.pop(key, None)
    if fd is not None:
        try:
            os.close(fd)
        except BaseException as error:
            CLEANUP.append({"key": key, "type": type(error).__name__, "message": str(error)[:2000]})

def metadata(fd=None, directory=None, name=None):
    tick()
    need(IO["metadata_calls"] < 1024, "metadata_budget")
    IO["metadata_calls"] += 1
    return os.fstat(fd) if fd is not None else os.stat(name, dir_fd=directory, follow_symlinks=False)

def sync(fd):
    tick()
    need(IO["fsync_calls"] < 128, "fsync_budget")
    IO["fsync_calls"] += 1
    os.fsync(fd)

def names(fd):
    tick()
    result = set()
    with os.scandir(fd) as entries:
        for entry in entries:
            tick()
            IO["directory_entries"] += 1
            need(len(result) < 64 and IO["directory_entries"] <= 512, "directory_entry_budget")
            result.add(entry.name)
    return result

def top_inventory(fd):
    result = {}
    for name in sorted(names(fd)):
        s = metadata(directory=fd, name=name)
        need(stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode), "ordinary_old_root_member")
        result[name] = stamp(s)
    return result

def request_read(count):
    tick()
    need(0 <= count and IO["read_requested"] + count <= 1048576
         and IO["read_calls"] < 4096, "materialization_read_budget")
    IO["read_requested"] += count
    IO["read_calls"] += 1
