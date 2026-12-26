"""Owner-side serialization and one-shot worker launches. Fail if scope setup fails."""
from concurrent.futures import ThreadPoolExecutor
import select
import struct
import subprocess

from student.features import demonstrations
from student.retail import check
from prefix import root

from ..blocks import Assembly, NODES, SIZE, SOURCES, bucket
from ..transport import PIN

READY = b"HFW1"
ROW = struct.Struct("<QB")


def project(records):
    fields = []
    for _, stage, x, label in records:
        check(type(stage) is int and stage in (0, 1, 2) and type(label) is int and
              label in ((0, 1), (2,), (5, 6, 7))[stage] and len(x) == 64 and
              all(type(v) is int and v in (0, 1) for v in x), "invalid observation")
        bits = sum(v << i for i, v in enumerate(x))
        fields.append(ROW.pack(bits, stage << 3 | label))
    check(0 < len(fields) <= 32767, "batch size")
    return b"".join(sorted(fields))


def execute(binary, payload):
    command = ["bwrap", "--unshare-user", "--unshare-pid", "--unshare-ipc", "--disable-userns",
               "--die-with-parent", "--new-session", "--clearenv", "--ro-bind", str(binary.resolve()),
               "/worker", "--chdir", "/", "--remount-ro", "/", "--", "/worker"]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          close_fds=True, bufsize=0) as child:
        try:
            check(select.select([child.stdout], [], [], 20)[0] and child.stdout.read(4) == READY,
                  "no scope acknowledgement")
            reply, err = child.communicate(input=payload, timeout=20)
            check(child.returncode == 0 and not err and len(reply) == SIZE, "worker refusal")
            return reply
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


def dispatch(manifest, repo, sources, binary):
    check(sources in (SOURCES, SOURCES[:1]), "unregistered sources")
    ledger = Assembly(manifest)
    if sources == SOURCES[:1]:
        ledger.withdraw("claude")
    jobs = []
    for source in sources:
        records = demonstrations(repo / "data/tau2/results/final", source)
        for node in range(NODES):
            subset = [row for row in records if bucket(row[0]) == node]
            meta = ledger.expected[(source, node)]
            check(root(subset) == meta["records"] and len(subset) == meta["rows"], "wrong partition")
            jobs.append((meta, project(subset)))
    audit = []
    with ThreadPoolExecutor(max_workers=NODES) as pool:
        futures = [pool.submit(execute, binary, payload) for _, payload in jobs]
        for (meta, payload), future in zip(jobs, futures, strict=True):
            block = future.result()
            check(ledger.ingest(meta["slot"], PIN, meta, block), "repeated block")
            audit.append(dict(source=meta["source"], slot=meta["slot"], rows=meta["rows"],
                              stdin=len(payload), stdout=len(READY) + len(block)))
    return ledger.aggregate(), audit
