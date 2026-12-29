"""Operator-driven diagnostics. No network, SSH, credential or host lookup."""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
from time import monotonic, sleep

SELF = Path(__file__).resolve()
ROLES = ("actor", "scorer")
SEQUENCE = [(6, "R"), (6, "T")] + [(8, x) for x in "RTTRTRRT"]
STREAM = dict(actor="+open -ready +batch -B +B -B2 +B2 -C +C -done -end -closed",
              scorer="+open -ready +start -batch +B -B +B2 -B2 +C -C +done -end -closed")


def wire(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def require(cond, why):
    if not cond:
        raise ValueError(why)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def emit(path, body):
    require(not path.exists() and not path.is_symlink(), "slot occupied")
    with path.open("xb") as f:
        f.write(wire(body))
        f.flush()
        os.fsync(f.fileno())


def label(kind, slot):
    require(kind in ("local", "link") and slot in range(10), "trial")
    return ("Local" if kind == "local" else "Link") + f"Trial{slot:02d}"


def envelope(pin, slot, role, step, body):
    tag = STREAM[role].split()[step][1:]
    require(type(body) is list and body and body[0] == tag, "wrong frame")
    raw = ["trial130", pin, slot, role, step, body]
    return raw + [digest(wire(raw))]


def publish(path, obj):
    require(len(wire(obj)) <= 65536, "frame size")
    tmp = path.with_suffix(".partial")
    emit(tmp, obj)
    os.link(tmp, path)  # Atomic no-replace.
    tmp.unlink()


def take(path, pin, slot, role, step):
    end = monotonic() + 218
    while not path.is_file():
        if monotonic() >= end:
            raise TimeoutError("operator transfer timeout")
        sleep(0.025)
    require(not path.is_symlink() and path.stat().st_size <= 65536, "bad packet")
    raw = path.read_bytes()
    obj = json.loads(raw)
    require(wire(envelope(pin, slot, role, step, obj[5])) == raw, "packet binding")
    return obj[5]


def packet(box, role, slot, step):
    return box / f"{role}{slot:02d}_{step:02d}.frame"


def service(root, work, pin, kind, slot, role, binary):
    require(role in ROLES and re.fullmatch("codex_hepta_agentd-[a-f0-9]{16}", binary), "program")
    ix, arm = SEQUENCE[slot]
    lab = root / "trial130Build/signedcheck"
    flags = ["systemd-run", "--user", "--wait", "--quiet", "--collect", "--pipe",
             "--service-type=exec", "-p", "CPUQuota=25%", "-p", "CPUQuotaPeriodSec=100ms",
             "-p", "MemoryMax=2G", "-p", "MemorySwapMax=0", "-p", "TasksMax=256",
             "--working-directory", str(work)]
    if role == "actor":
        flags += ["--setenv=TMPDIR=/dev/shm", "--setenv=HEPTA_PUBLISHED_TEST_BLANKS=1",
                  "--setenv=HEPTA_PUBLISHED_TEST_TICKS=1", "--setenv=HEPTA_PUBLISHED_TEST_PAIR=1",
                  "--setenv=HEPTA_COGNITIVE_TEST_CODEX_EXE="+str(lab / "codex")]
    return flags + ["/usr/bin/taskset", "--cpu-list", "1", sys.executable,
                    "-B", "-S", str(root / "protocol/peer130.py"), role, label(kind, slot),
                    str(ix), str(lab/"deps"/binary) if role == "actor" else "none", arm, pin]


def bridge(root, box, pin, slot, role, binary, here):
    # Controller-side pump or single service-side adapter. No executable or
    # path is taken from the channel. A trusted operator moves frames only.
    def expire(*_):
        raise TimeoutError("transport deadline")
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(245)
    path = lambda i:packet(box, role, slot, i)
    first = ["open", label("link", slot), *SEQUENCE[slot], digest(SELF.read_bytes())]
    process = None
    try:
        if here == "pump":
            publish(path(0), envelope(pin, slot, role, 0, first))
            reader, writer = sys.stdin.buffer, sys.stdout.buffer
        else:
            require(here == "service" and take(path(0), pin, slot, role, 0) == first, "start")
            command = service(root, box, pin, "link", slot, role, binary)
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            reader, writer = process.stdout, process.stdin
        stream = STREAM[role].split()
        for i in range(1,len(stream)-1):
            if stream[i].startswith("+") == (here == "pump"):
                raw = reader.readline(65537)
                require(0 < len(raw) <= 65536, "framing")
                v = json.loads(raw)
                require(wire(v) == raw, "canonical record")
                publish(path(i), envelope(pin, slot, role, i, v))
            else:
                data = wire(take(path(i), pin, slot, role, i))
                require(writer.write(data) == len(data), "write")
                writer.flush()
        i = len(stream)-1
        if process is not None:
            writer.close()
            rc = process.wait(timeout=15)
            require(not reader.read(1), "extra service output")
            publish(path(i), envelope(pin, slot, role, i, ["closed", rc]))
            require(rc == 0, "service failed")
        else:
            require(take(path(i), pin, slot, role, i) == ["closed", 0], "service exit")
    finally:
        signal.alarm(0)
        if process is not None:
            if not process.stdin.closed:
                process.stdin.close()
            process.wait(timeout=30)


def load(root, pin):
    require(re.fullmatch("[a-f0-9]{64}", pin), "pin")
    package = root / "protocol"
    path = package/"pin130.json"
    require(digest(path.read_bytes()) == pin, "wrong package")
    info = json.loads(path.read_bytes())
    require(info["revision"] == "2dc22900727997967d89dcae010c09b70a6dfd0b", "trial tree")
    require(all(Path(name).name == name and digest((package / name).read_bytes()) == expected
                for name, expected in info["scripts"].items()), "package drift")
    sys.path.insert(0, str(package))
    from prepare130 import verify_installation
    return verify_installation("controller", None, pin)["program"]


def examine(root, folder, pin, slot, kind, binary, actor, scorer):
    from review130 import examine as check
    name = label(kind, slot)
    ctl = json.loads((folder/(name+".relay")).read_bytes())
    ix, arm = SEQUENCE[slot]
    require(ctl["label"] == name and ctl["ix"] == ix and ctl["variant"] == "RT".index(arm),
            "wrong run")
    require(ctl["driver"] == digest(SELF.read_bytes()) and ctl["kind"] == kind, "driver")
    result = check(ctl, actor / name, scorer / name, pin, binary)
    obj = dict(result, pin=pin, driver=digest(SELF.read_bytes()),
               qualification=False, transport=kind, diagnostic=True)
    emit(folder / (name+".checked"), obj)
    return obj


def controller(root, folder, pin, slot, kind, binary):
    import relay130
    ix, arm = SEQUENCE[slot]
    name = label(kind, slot)
    # A single series, no replacement, preserve all failures even before start.
    for i in range(slot):
        earlier = json.loads((folder/(label(kind, i)+".checked")).read_bytes())
        require(earlier["label"] == label(kind,i) and earlier["diagnostic"]
                and earlier["transport"] == kind and earlier["pin"] == pin
                and earlier["driver"] == digest(SELF.read_bytes()), "previous trial")
    if slot == 0:
        folder.mkdir()
    require(folder.is_dir() and not folder.is_symlink(), "journal")
    emit(folder/(name+".intent"), dict(pin=pin, mode=arm, program=binary, slot=slot,
                                      driver=digest(SELF.read_bytes()), kind=kind))
    if kind == "local":
        for role in ROLES:
            (folder / role).mkdir(exist_ok=True)
        relay130.route = lambda _,role:service(root,folder/role,pin,kind,slot,role,binary)
    else:
        relay130.route = lambda _,role:[sys.executable, "-BS", str(SELF), "pump",
                                        str(root), str(folder), pin, str(slot), role]
    # The original relay starts its timer only after both ready frames, and
    # collects both end frames before stopping. It also measures total time.
    result = relay130.run(dict(ix=ix, images=True, variant="RT".index(arm), program=binary,
                        pin=pin, package="Diagnostic130", label=name,
                        routes={"AC":["localA"], "B":["localB"]}))
    result.update(kind=kind, driver=digest(SELF.read_bytes()))
    emit(folder / (name+".relay"), result)
    require(result["complete"], "incomplete result retained")
    if kind == "link":
        return dict(relay_only=True, transport="link", qualification=False,
                    window_ns=result["elapsed_ns"], label=name)
    return examine(root,folder,pin,slot,kind,binary,folder/"actor",folder/"scorer")


def main():
    os.umask(0o077)
    op, base, journal, pin, ix, *args = sys.argv[1:]
    root, folder, slot = Path(base).resolve(), Path(journal).absolute(), int(ix)
    require(slot in range(10), "slot")
    binary = load(root, pin)
    if op in ("local", "link"):
        value = controller(root,folder,pin,slot,op,binary)
    elif op in ("pump", "service"):
        [role] = args
        require(role in ROLES and folder.is_dir(), "adapter")
        bridge(root,folder,pin,slot,role,binary,op)
        return
    elif op == "review-link":
        actor, scorer = map(Path,args)
        require(actor.resolve() != scorer.resolve(), "separate records")
        value = examine(root,folder,pin,slot,"link",binary,actor,scorer)
    else:
        raise ValueError("mode")
    print(json.dumps({k:v for k,v in value.items() if k not in ("receipts", "log_hashes", "refused")},
                     sort_keys=True))


if __name__ == "__main__":
    main()
