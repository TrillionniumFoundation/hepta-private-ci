"""Local, three-provider checkpoint test. Data never leaves the test machine."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack

MANIFEST = "c66770794b9e197677d8e43bf996466c7853e254d4507988b661f2087361b55c"
N = 208
TOTAL = 403_322_992
ROLES = (0, 1, 2)
REQUEST = struct.Struct("!I")
HEADER = struct.Struct("!II")
DONE = 0xffffffff


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def dump(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def catalog(raw):
    check(sha(raw) == MANIFEST, "fixed checkpoint")
    tensors = json.loads(raw)["tensors"]
    check(len(tensors) == N, "number of chunks")
    entries = []
    for i, item in enumerate(tensors):
        block, = item["chunks"]
        name = f"chunk_{i:08d}.npy"
        size = 128 + 4 * item["numel"]
        check(block["file"] == name and block["offset"] == 0, "chunk name or order")
        check(block["count"] == item["numel"] and block["file_bytes"] == size, "size")
        entries.append((name, size, block["sha256"], item["payload_sha256"]))
    check(sum(t[1] for t in entries) == TOTAL, "coverage")
    return entries


def verify(data, item):
    name, size, full, body = item
    check(len(data) == size and sha(data) == full, name)
    check(data[:8] == b"\x93NUMPY\x01\x00" and int.from_bytes(data[8:10], "little") == 118, "NPY")
    check(sha(memoryview(data)[128:]) == body, "payload")


def distribute(tables, candidates):
    """Largest first. Deterministic role tie break."""
    loads = [0] * 3
    assigned = [None] * N
    for i in sorted(range(N), key=lambda k: (-tables[k][1], k)):
        options = candidates[i]
        check(options, "coverage")
        role = min(options, key=lambda r: (loads[r], r))
        assigned[i] = role
        loads[role] += tables[i][1]
    return assigned, loads


def place(tables):
    omissions, excluded = distribute(tables, [ROLES] * N)
    maps = [{} for _ in ROLES]
    sizes = [0] * 3
    for i, (_, size, _, _) in enumerate(tables):
        for role in ROLES:
            if omissions[i] != role:
                maps[role][i] = (sizes[role], size)
                sizes[role] += size
    check(sum(sizes) == 2 * TOTAL, "two copies")
    check(all(sizes[r] + excluded[r] == TOTAL for r in ROLES), "accounting")
    return maps, sizes


def receive(peer, size):
    data = bytearray(size)
    view = memoryview(data)
    while view:
        n = peer.recv_into(view)
        check(n > 0, "incomplete frame")
        view = view[n:]
    return data


def serve(fd, role):
    # Only one pack and the manifest are used. No path is supplied by the peer.
    tables = catalog(Path("manifest.json").read_bytes())
    index, sizes = place(tables)
    with socket.socket(fileno=fd) as peer, Path(f"role{role}.pack").open("rb") as f:
        peer.settimeout(120)
        check(os.fstat(f.fileno()).st_size == sizes[role], "pack")
        served = set()
        while True:
            n, = REQUEST.unpack(receive(peer, REQUEST.size))
            if n == DONE:
                check(served, "no work")
                return
            check(n in index[role] and n not in served, "role or repetition")
            served.add(n)
            offset, size = index[role][n]
            f.seek(offset)
            data = f.read(size)
            check(len(data) == size, "short read")
            peer.sendall(HEADER.pack(n, size))
            peer.sendall(data)

def retrieve(role, directory, target, assigned, tables):
    count = 0
    total = 0
    client, child = socket.socketpair()
    with client, child:
        client.settimeout(120)
        arg = [sys.executable, "-IB", str(Path(__file__).resolve()),
               "--serve", str(child.fileno()), str(role)]
        with subprocess.Popen(arg, pass_fds=(child.fileno(),), cwd=directory) as process:
            child.close()
            try:
                for i, r in enumerate(assigned):
                    if r != role:
                        continue
                    client.sendall(REQUEST.pack(i))
                    number, length = HEADER.unpack(receive(client, HEADER.size))
                    check((number, length) == (i, tables[i][1]), "framing")
                    data = receive(client, length)
                    verify(data, tables[i])
                    with (target / tables[i][0]).open("xb") as f:
                        check(f.write(data) == length, "output")
                        f.flush()
                        os.fsync(f.fileno())
                    count += 1
                    total += length
                client.sendall(REQUEST.pack(DONE))
                check(process.wait(timeout=60) == 0, "reader")
            finally:
                client.close()
        return {"role": role, "items": count, "bytes": total, "reader_exit": process.returncode}


def send(source, tables, raw, folders, maps, sizes):
    with ExitStack() as stack:
        files = []
        for r in ROLES:
            folders[r].mkdir()
            (folders[r] / "manifest.json").write_bytes(raw)
            files.append(stack.enter_context((folders[r] / f"role{r}.pack").open("xb")))
        for i, info in enumerate(tables):
            f = source / info[0]
            check(f.is_file() and not f.is_symlink(), "source")
            data = f.read_bytes()
            verify(data, info)
            for r, pack in enumerate(files):
                if i in maps[r]:
                    check(pack.tell() == maps[r][i][0], "placement")
                    check(pack.write(data) == len(data), "write")
        for f, n in zip(files, sizes, strict=True):
            f.flush()
            os.fsync(f.fileno())
            check(f.tell() == n, "storage")


def file_sha(f):
    h = hashlib.sha256()
    with f.open("rb") as stream:
        while data := stream.read(1024 * 1024):
            h.update(data)
    return h.hexdigest()


def sync_dir(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def recover(tmp, raw, folders, omitted, tables, maps, digests):
    roles = [r for r in ROLES if r != omitted]
    # The excluded pack is never opened by a provider in this round.
    options = [tuple(r for r in roles if i in maps[r]) for i in range(N)]
    assigned, loads = distribute(tables, options)
    check(loads[omitted] == 0 and sum(loads) == TOTAL, "retrieval coverage")
    target = tmp / "partial"
    target.mkdir()
    t0 = time.perf_counter_ns()
    with ThreadPoolExecutor(max_workers=2) as pool:
        calls = [pool.submit(retrieve, r, folders[r], target, assigned, tables) for r in roles]
        logs = [c.result() for c in calls]
    check(sum(l["items"] for l in logs) == N, "item count")
    check(all(l["bytes"] == loads[l["role"]] for l in logs), "peer bytes")
    with (target / "manifest.json").open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    sync_dir(target)
    t1 = time.perf_counter_ns()
    check(len(list(target.iterdir())) == N + 1, "readback count")
    check(sha((target / "manifest.json").read_bytes()) == MANIFEST, "readback root")
    with (tmp / "repaired.pack").open("xb") as repair:
        for i, item in enumerate(tables):
            data = (target / item[0]).read_bytes()
            verify(data, item)
            if i in maps[omitted]:
                check(repair.tell() == maps[omitted][i][0], "recovery order")
                repair.write(data)
        repair.flush()
        os.fsync(repair.fileno())
    repaired = file_sha(tmp / "repaired.pack")
    check(repaired == digests[omitted], "repaired provider identity")
    t2 = time.perf_counter_ns()
    return {"omitted": omitted, "providers": logs, "assignment": assigned, "repair_sha256": repaired,
            "acquisition_ns": t1 - t0, "readback_repair_ns": t2 - t1,
            "request_bytes": REQUEST.size * (N + 2), "header_bytes": HEADER.size * N,
            "sha256_verified_files": N, "sha256_verified_payloads": N}

def run(source, destination):
    source = source.resolve(strict=True)
    destination = destination.resolve()
    check(not destination.is_relative_to(source), "separate output")
    raw = (source / "manifest.json").read_bytes()
    tables = catalog(raw)
    maps, sizes = place(tables)
    destination.mkdir(exist_ok=False, mode=0o700)
    check(shutil.disk_usage(destination).free > 6 * TOTAL, "free space")
    report = {"manifest": MANIFEST, "program": file_sha(Path(__file__).resolve()),
              "bytes": TOTAL, "counts": [len(m) for m in maps], "sizes": sizes,
              "lengths": [row[1] for row in tables], "trials": [],
              "local_only": True, "independent_domains": 0, "model_executed": False}
    with tempfile.TemporaryDirectory(dir=destination) as stage:
        folders = [Path(stage) / f"peer_{r}" for r in ROLES]
        t0 = time.perf_counter_ns()
        send(source, tables, raw, folders, maps, sizes)
        report["preparation_ns"] = time.perf_counter_ns() - t0
        digests = [file_sha(folders[r] / f"role{r}.pack") for r in ROLES]
        report["digests"] = digests
        for omitted in ROLES:
            with tempfile.TemporaryDirectory(dir=destination) as d:
                tmp = Path(d)
                trial = recover(tmp, raw, folders, omitted, tables, maps, digests)
                report["trials"].append(trial)
                dump(destination / f"round{omitted}.json", trial)
                print("verified", omitted, trial["acquisition_ns"], trial["readback_repair_ns"], flush=True)
                if omitted == ROLES[-1]:
                    (tmp / "partial").rename(destination / "reconstructed")
                    sync_dir(destination)
    check((source / "manifest.json").read_bytes() == raw, "unchanged root")
    dump(destination / "transfer.json", report)
    print("complete", len(report["trials"]), TOTAL, file_sha(destination / "transfer.json"))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model", type=Path)
    p.add_argument("--destination", type=Path)
    p.add_argument("--serve", nargs=2, type=int, help=argparse.SUPPRESS)
    options = p.parse_args()
    if options.serve is not None:
        serve(*options.serve)
    else:
        if options.model is None or options.destination is None:
            p.error("provide --model and --destination")
        run(options.model, options.destination)
