"""Single-core SQLite component experiment. Does NOT run Agentd or REG130."""
from contextlib import closing, nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns

from history import PINS, MODE, raw, check
from transport130 import MAGIC, exchange, receive


def migrations(repo):
    groups = []
    for name, length in [("memory", 16), ("evidence", 14)]:
        prefix = f"codex-rs/hepta-{name}/migrations/"
        paths = sorted(k for k in PINS["sha256"] if k.startswith(prefix) and k.endswith(".sql"))
        check(len(paths) == length, "SQL pins")
        groups.append([raw(repo, p).decode() for p in paths])
    return groups


def db(path):
    conn = sqlite3.connect(path, isolation_level=None)
    check(conn.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",), "WAL")
    conn.execute("PRAGMA synchronous=FULL")
    return closing(conn)


def build(groups, work):
    images = []
    with TemporaryDirectory(dir=work) as tmp:
        for i, scripts in enumerate(groups):
            path = Path(tmp) / f"{i}.sqlite"
            with db(path) as conn:
                for script in scripts:
                    conn.executescript("BEGIN;\n" + script + "\nCOMMIT;")
                table = ("cognitive_meta", "authbus_restore_checkpoint")[i]
                check(conn.execute("SELECT count(*) FROM " + table).fetchone() == (0,), "assigned")
                check(conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone() == (0, 0, 0), "ckpt")
            check(not Path(str(path) + "-wal").exists(), "WAL residue")
            images.append(path.read_bytes())
    # This is a deliberately different, local component check. It cannot
    # produce an AuthBus frontier or any valid owner/Agentd receipt.
    return (*images, sha256(b"sqlite-component-only\0" + images[1]).digest())


def produce(root, work, fd, nonce):
    *images, checksum = build(migrations(root), work)
    data = MAGIC + nonce
    for image in images:
        data += len(image).to_bytes(8, "little") + image
    data += checksum
    with open(f"/proc/self/fd/{fd}", "wb") as out:
        check(out.write(data) == len(data), "write")
        out.flush()
        os.fsync(out.fileno())
    print(sha256(data).hexdigest())


def emit(root, work, fd, nonce):
    return subprocess.check_output([sys.executable, "-BS", __file__, "emit", root, work,
                                    str(fd), nonce.hex()], pass_fds=(fd,), text=True,
                                   stdin=subprocess.DEVNULL, timeout=30).strip()


def read_spec(spec):
    pid, fd, nonce, digest = spec.split()
    with open(f"/proc/{int(pid)}/fd/{int(fd)}", "rb") as src:
        return receive(src.fileno(), bytes.fromhex(nonce), digest)


def install(folder, images, marker):
    m, e, checksum = images
    check(sha256(b"sqlite-component-only\0" + e).digest() == checksum, "checksum")
    folder.mkdir(mode=0o700)
    for name, data in (("mem", m), ("ev", e)):
        path = folder / name
        with path.open("xb") as out:
            check(out.write(data) == len(data), "copy")
            out.flush()
            os.fsync(out.fileno())
        fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        with db(path) as conn:
            check(conn.execute("PRAGMA user_version").fetchone() == (0,), "dirty database")
            check(conn.execute("PRAGMA quick_check").fetchone() == ("ok",), "check")
            conn.execute(f"PRAGMA user_version={marker}")


def resources():
    return sum(int(1e6 * (x.ru_utime + x.ru_stime)) for x in (
        resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)))


def run(repo, groups, arm, lanes):
    start, before = monotonic_ns(), resources()
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        transport = exchange(lambda fd, nonce: emit(repo, work, fd, nonce)) if arm else nullcontext()
        with transport as ctx:
            for i in range(lanes):
                images = read_spec(ctx[0]) if ctx else build(groups, work)
                install(work / str(i), images, i + 1)
            paths = list(work.glob("*/*"))
            check(len(paths) == len({p.stat().st_ino for p in paths}) == 2 * lanes, "not private")
            for path in paths:
                with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as conn:
                    check(conn.execute("PRAGMA user_version").fetchone() ==
                          (int(path.parent.name) + 1,), "isolation")
            if ctx:
                check(read_spec(ctx[0]) == images, "source changed")
    return dict(arm="RT"[arm], lanes=lanes, generation_calls=1 if arm else lanes,
                elapsed_ns=monotonic_ns()-start, cpu_us=resources()-before,
                local_db_reopens=2*lanes, lengths=[len(images[0]), len(images[1])])


def audit(repo):
    os.umask(0o077)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    groups = migrations(repo)
    warm = [run(repo, groups, arm, 2) for arm in (0, 1)]
    runs = [run(repo, groups, arm, 16) for arm in MODE]
    delta = []
    for j in range(0, len(runs), 2):
        r, t = sorted(runs[j:j + 2], key=lambda row: row["arm"])
        delta.append({key: t[key] - r[key] for key in ("elapsed_ns", "cpu_us")})
    return dict(component="Python SQLite serial isolated template copies, no Rust or signed delivery",
                pin=PINS["commit"], sql_versions=list(map(len, groups)), order="RTTRTRRT",
                reg130_qualified=False, warm=warm, paired=runs, paired_T_minus_R=delta)


if __name__ == "__main__":
    if sys.argv[1] == "emit":
        produce(Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]), bytes.fromhex(sys.argv[5]))
    else:
        print(json.dumps(audit(Path(sys.argv[1]).resolve()), sort_keys=True, indent=2))
