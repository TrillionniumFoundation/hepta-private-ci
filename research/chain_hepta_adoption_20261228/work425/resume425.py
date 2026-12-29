"""One cold consumer. At startup: static code, one trust value, one immutable backup."""
import base64
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sqlite3
from struct import unpack_from
import sys

P = Path(__file__).resolve().parent
plan = runpy.run_path(str(P/"requests412.py"))
old = runpy.run_path(str(P/"worker419.py"))
reader = runpy.run_path(str(P/"reader408.py"))
check = old["check"]
EMPTY = bytes(32)


def hash32(data):
    return sha256(data).digest()


def io(value):
    print(json.dumps(value, sort_keys=True), flush=True)


def identity(raw):
    check(len(raw) == 129 and 0 <= raw[96] <= 4, "fixed trust record")
    check((raw[96] == 0) == (raw[97:] == EMPTY), "explicit initial state")
    return raw[:32], raw[32:64], raw[64:96], raw[96], raw[97:]


def validate(index, heads, pairs):
    """Authenticate a prefix by the directory and the current head, with no future pins."""
    directory, archive, config, n, current = identity(heads)
    recv = plan["receiver"](index, directory.hex())
    check(archive.hex() == recv.total_sha256 and recv.layout == "parallel", "HRS1 name")
    previous = EMPTY
    entries = []
    frames = []
    pos = 0
    for i in range(n):
        for role, query in plan["ask"](recv, i).items():
            seq, who, q, reply = pairs[pos]
            pos += 1
            check((seq, who, q) == (i+1, role, query), "historical query")
            recv.accept(reply, q)
        prefix = recv.read(0, plan["ENDS"][i])
        if i == 0:
            check(unpack_from(">4sIH", prefix) == (b"HRS1", 4, 896), "HRS1 header")
            cuts = [922+x for x in unpack_from(">4I", prefix, 906)] + [recv.size]
            check(cuts == [922]+plan["ENDS"], "index and transport agree")
            rates, weights = reader["_rates"](prefix[10:906], config)
        wire = reader["_apply"](prefix[cuts[i]:cuts[i+1]], frames[-1] if frames else None)
        check(len(wire) == 6973 and wire[:5] == b"HTE5\x01", "format")
        check(wire[5:37] == config and wire[37:69] == weights, "config and weights")
        check(wire[69:101] == previous and hash32(wire[:-32]) == wire[-32:], "lineage")
        check(all(any(wire[p:p+32]) for p in range(101,261,32)), "binding fields")
        seq, time, width = unpack_from(">QQQ", wire, 261)
        check(seq == i+1 and width == 256 and time >= seq, "schedule")
        check(i == 0 or time > entries[-1]["us"], "monotonic")
        hidden, visible = reader["_readout"](wire,rates,seq,time)
        entries.append(dict(seq=seq,us=time,checkpoint_id=wire[-32:].hex(),checkpoint=hash32(wire).hex(),
                            hidden=hash32(hidden).hex(),visible=hash32(visible).hex()))
        previous = wire[-32:]
        frames.append(wire)
    check(len(pairs) == pos, "no extra messages")
    if n:
        check(hash32(frames[-1]) == current, "independent expected head")
    if n == 4:
        check(hash32(recv.full()) == archive, "whole archive")
    return recv, entries


def compact(index, pairs):
    return index + b"".join(q + reply for _,_,q,reply in pairs)


def parse(stream, heads):
    directory, _, _, n, _ = identity(heads)
    index = stream[:628]
    r = plan["receiver"](index, directory.hex())
    pos = len(index)
    pairs = []
    for i in range(n):
        for role, expected in plan["ask"](r,i).items():
            q = stream[pos:pos+41]
            check(q == expected, "query in frozen schedule")
            mask = int.from_bytes(q[-4:], "big")
            length = 41+sum(width for k,width in enumerate(r.widths) if mask & (1<<k))
            reply = stream[pos+41:pos+41+length]
            r.accept(reply,q)
            pairs.append((i+1,role,q,reply))
            pos += 41+length
    check(pos == len(stream) and stream == compact(index,pairs), "stream size")
    return index,pairs


def history(entries):
    rows = [(0,EMPTY,EMPTY)]
    for x in entries:
        rows.append((x["seq"],bytes.fromhex(x["checkpoint_id"]),rows[-1][1]))
    return rows


def backup(path, index, pairs, heads, entries):
    # Same P419 DDL, but only the three static pins reside in meta, not the test descriptor.
    src = sqlite3.connect(":memory:", isolation_level=None)
    dst = sqlite3.connect(path, isolation_level=None)
    try:
        src.execute("PRAGMA page_size=4096")
        src.execute("PRAGMA foreign_keys=ON")
        src.execute("BEGIN")
        old["schema"](src,dict(index=base64.b64encode(index),pins=base64.b64encode(heads[:96])))
        src.executemany("INSERT INTO parts VALUES(?,?,?,?)", pairs)
        links = history(entries)
        src.executemany("INSERT INTO history VALUES(?,?,?)", links[1:])
        src.execute("UPDATE head SET seq=?,id=? WHERE k=1",links[-1][:2])
        src.execute("COMMIT")
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def persist(path, data):
    with path.open("xb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())


def stored(path, heads, mode):
    if mode == "compact":
        index, pairs = parse(path.read_bytes(), heads)
    else:
        db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1", uri=True)
        try:
            check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite copy")
            index, prefix = db.execute("SELECT directory,pins FROM meta WHERE k=1").fetchone()
            check(prefix == heads[:96], "same static trust")
            pairs = db.execute("SELECT seq,role,q,r FROM parts ORDER BY seq,role").fetchall()
            links = db.execute("SELECT * FROM history ORDER BY seq").fetchall()
            observed = db.execute("SELECT seq,id FROM head WHERE k=1").fetchone()
        finally:
            db.close()
    recv, entries = validate(index,heads,pairs)
    if mode == "sqlite":
        check(links == history(entries) and observed == links[-1][:2], "publication head")
    return index, pairs, recv, entries


def filename(root, mode, n):
    return root/(mode+str(n))


def stage(root, mode, index, pairs, heads):
    _, entries = validate(index, heads, pairs)
    n = len(entries)
    path = filename(root, mode, n)
    check(not path.exists(), "immutable generation")
    if mode == "compact":
        persist(path, compact(index, pairs))
    else:
        backup(path,index,pairs,heads,entries)
    check(stored(path,heads,mode)[3] == entries, "fresh copy verified")
    pending = root/"pending"
    persist(pending,heads)
    os.replace(pending,root/"current")
    fd = os.open(root, os.O_DIRECTORY|os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def metric(path):
    data = path.read_bytes()
    return dict(bytes=len(data),gzip9=len(gzip.compress(data, mtime=0)),sha256=hash32(data).hex())


def load(root, mode):
    heads = (root/"current").read_bytes()
    path = filename(root,mode,identity(heads)[3])
    check(sorted(f.name for f in root.iterdir()) == sorted(["current",path.name]), "only cold material")
    index, pairs, r, entries = stored(path,heads,mode)
    n = len(entries)
    initial = metric(path)
    io(dict(event="cold", n=n, entries=entries, storage=initial,
            applied=r.ledger,trust_sha256=hash32(heads).hex()))
    kept = [(heads,path,entries)]
    for i in range(n,4):
        # Scheduled independent digest arrives out of band before any new responses.
        approval = bytes.fromhex(input())
        check(len(approval)==32, "external frame expectation")
        expected = heads[:96]+bytes([i+1])+approval
        wanted = plan["ask"](r,i)
        missing = r.missing(0,plan["ENDS"][i],plan["LIVE"][i])
        check(wanted and missing, "strictly later records only")
        io(dict(event="ask", seq=i+1, queries={k:v.hex() for k,v in wanted.items()},slots=missing))
        replies = json.loads(input())
        check(sorted(replies)==sorted(wanted),"exact reply set")
        new = []
        for role,q in wanted.items():
            new.append((i+1,role,q,base64.b64decode(replies[role], validate=True)))
        check((root/"current").read_bytes() == heads, "unchanged before publication")
        pairs = pairs+new
        stage(root, mode, index, pairs, expected)
        heads = (root/"current").read_bytes()
        check(heads == expected, "published approved head")
        path = filename(root,mode,i+1)
        index, pairs, r, update = stored(path,heads,mode)
        check(update[:-1] == entries, "old immutable frames")
        for prior, old_path, earlier in kept:
            check(stored(old_path,prior,mode)[3] == earlier, "old generation readback")
        entries = update
        kept.append((heads,path,entries))
        io(dict(event="published", seq=i+1, storage=metric(path), entries=entries,
                old_readbacks=len(kept)-1, applied=r.ledger))
    check(hash32(r.full()) == heads[32:64], "complete cold and incremental")
    io(dict(event="final", seq=4, identity=hash32(r.full()).hex(), prior_reads=len(kept)-1))


if __name__ == "__main__":
    mode = sys.argv[1]
    check(mode in ("sqlite","compact"),"backend")
    load(P/"store",mode)
