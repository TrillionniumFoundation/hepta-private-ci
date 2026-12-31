"""Optional CPU check in three new, disposable owner databases. No device actions."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

import numpy as np


PROTOCOL = "221562eb2de129fc513cae91e96b9c840f1ee4aa"
PIN = {
    "tools/hcsn/clock_organ_20261230/model.py": "8b1412f6ad9de1c63eaf61ded07ab0e4e0d06fbb045865c326e036b47e9d49f6",
    "tools/hcsn/clock_organ_owner_20261230/codec.py": "65515a971bd563464dc7f8d6d67802c736d56cc4c0ba58b38bb87dfe4e3502d4",
    "tools/hcsn/clock_organ_owner_20261230/owner.py": "f061127118793cd254640d148f9043218a48f548630502dfcdf6f24c0caaa79f",
    "tools/hcsn/clock_organ_owner_20261230/qualify.py": "9bf418fbd1b6ca8856815c4b4dfd03a979923551bf7530df384476ba317d1f8c",
    "tools/hcsn/clock_organ_owner_20261230/worker.py": "532131394688c00873ec32e0136fce91129cf41f0f9dc57eabf2adb31ac5bc2c",
    "tools/hcsn/direct_stem_20261227/program.py": "5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081",
    "tools/hcsn/direct_stem_20261227/source_profiles.py": "5b43bbe8785e649ae18f1d6cd159436fcb3c3e4af18d574c8d439d58055c53ff",
    "tools/hcsn/direct_stem_20261227/upstream/config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
    "tools/hcsn/evidence_cell_20261230/results/evidence_fast.npz": "2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187",
    "tools/hcsn/evidence_cell_20261230/results/evidence_slow.npz": "7ddbc98a68bbb62259c8e8c4e1810e382b0ef2b9505729e82855ed96b580d316",
    "tools/hcsn/foundation_20261227/artifacts.py": "9cbe03abfb79acf7a00991c7f9b1f867bd08253b2aa647bd81bb50b2fd44b57f",
    "tools/hcsn/leased_stem_20261230/affine_step.hepta": "f5bd27856831b3f09643ed2897585c1ba13e3f96a7589b8220411c8e249d945f",
    "tools/hcsn/leased_stem_20261230/hia_kernel.py": "1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad",
    "tools/hcsn/leased_stem_20261230/model.py": "9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b",
    "tools/hcsn/theta_memory_20261229/memory.py": "e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b"
}
SESSION = "fixed-mechanical-sequence"


def check(test, detail):
    if not test:
        raise RuntimeError(detail)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def tag(*fields):
    return sha(json.dumps(fields, separators=(",", ":"), ensure_ascii=True).encode())


def seed(identity, session):
    return tag("clock-owner-span/1", identity, sha(session.encode()))


def request(seq, kind, data):
    shape = [32] if data else None
    desc = dict(kind=kind, sequence=seq, dtype="<f8" if data else None, shape=shape)
    return sha(json.dumps(desc, sort_keys=True, separators=(",", ":")).encode()+b"\x00"+data)


def extend(prev, seq, kind, req, state, receipt):
    return tag("append/1", prev, seq, kind, req, state, receipt)


def inputs(i, opposite_nuisance=False):
    a = np.asarray([(1, -1)[i]]+[((i+1)*(j+3) % 17-8)/8 for j in range(1, 32)], dtype="<f8")
    if opposite_nuisance:
        a[1] = 0. if a[1] else .125
    return a


def vectors():
    a = seed(sha(b"conformance/1"), SESSION)
    q = request(0, "forecast", b"")
    x = request(1, "observe", inputs(0).tobytes())
    b = extend(a, 0, "forecast", q, sha(b"S0"), sha(b"P0"))
    result = dict(req0=q, req1=x, digest=extend(b, 1, "observe", x, sha(b"S1"), sha(b"P1")))
    check(result == {"req0":"33249101b47d6ee8a7fd84a6565d391b568daab0d1cc3a28822e3e6e1fff7f2d","req1":"a5a1bd76e65248f15c69481779eb68e19bbfc63c34557359771897c64cfa257e","digest":"52d34f48c2c7db58da83107abb10b0bdb135ed4d92045778a039f44c03945f4a"}, "cross-runtime framing")
    return result


def setup(root):
    for path, expected in PIN.items():
        check(sha((root / path).read_bytes()) == expected, "fixed source " + path)
    sys.path.insert(0, str(root))
    global ClockOwner, ClockOrgan, codec
    from tools.hcsn.clock_organ_owner_20261230 import codec
    from tools.hcsn.clock_organ_owner_20261230.owner import ClockOwner
    from tools.hcsn.clock_organ_20261230.model import ClockOrgan
    check(Path(codec.__file__).resolve() == root / "tools/hcsn/clock_organ_owner_20261230/codec.py",
          "source path")


class Client:
    """Toy external acknowledgement frontier. Kept in RAM, not a durable store."""
    def __init__(self, ident):
        self.ident, self.n = ident, 0
        self.initial = self.root = seed(ident, SESSION)

    def ack(self, receipt, kind, data=b""):
        n = self.n
        req = request(n, kind, data)
        check((receipt["owner_identity_sha256"], receipt["session"], receipt["sequence"],
               receipt["revision"], receipt["kind"], receipt["request_sha256"]) ==
              (self.ident, SESSION, n, n+1, kind, req), "unexpected reply")
        self.root = extend(self.root, n, kind, req, receipt["state_sha256"],
                           sha(codec.canonical(receipt).encode()))
        self.n += 1


def verify(path, bound):
    """Read one consistent snapshot and rematerialize it from the event input bytes."""
    text = codec.canonical(bound)
    ident = sha(text.encode())
    c = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True, isolation_level=None)
    try:
        c.execute("PRAGMA query_only=ON")
        c.execute("BEGIN")
        check(c.execute("SELECT identity, identity_sha FROM metadata WHERE id=1").fetchone() ==
              (text, ident), "owner identity")
        revision, state, seal = c.execute(
            "SELECT revision,state,state_sha FROM sessions WHERE id=?", (SESSION,)).fetchone()
        rows = c.execute("SELECT seq,kind,input,request_sha,receipt,receipt_sha,state_sha "
                         "FROM events WHERE session=? ORDER BY seq", (SESSION,)).fetchall()
    finally:
        c.close()
    check(revision == len(rows) and sha(state.encode()) == seal, "length or checkpoint digest")
    replay = ClockOrgan()
    losses = {m: 0. for m in codec.METHODS}
    roots = [seed(ident, SESSION)]
    raw = codec.canonical(codec.snapshot(replay, bound, losses))
    for n, (seq, kind, data, req, reply, digest, next_sha) in enumerate(rows):
        check(seq == n and req == request(n, kind, data), "input or event mismatch")
        check(type(data) is bytes and len(data) == (256 if kind == "observe" else 0), "width")
        if kind == "forecast":
            payload = replay.predict()
        elif kind == "observe":
            payload = replay.observe(np.frombuffer(data, dtype="<f8"))
            losses = {m: losses[m]+payload["losses"][m] for m in codec.METHODS}
        elif kind == "terminal":
            payload = replay.terminal_query()
        else:
            raise ValueError("unrecognized event")
        raw = codec.canonical(codec.snapshot(replay, bound, losses))
        check(next_sha == sha(raw.encode()), "per-step complete state")
        expected = codec.canonical(dict(session=SESSION, sequence=n, kind=kind, revision=n+1,
            owner_identity_sha256=ident, request_sha256=req, state_sha256=next_sha, result=payload,
            cumulative_losses=losses))
        check(reply == expected and digest == sha(expected.encode()), "full receipt")
        roots.append(extend(roots[-1], n, kind, req, next_sha, digest))
    check(raw == state, "final state differs from direct replay")
    codec.restore(codec.parse(state), bound)
    return dict(roots=roots, state=state, last=rows[-1][4] if rows else None,
                req=rows[-1][3] if rows else None, replay_steps=replay.forward_calls)


def status(client, replay, outstanding=None):
    n, roots = client.n, replay["roots"]
    if roots[0] != client.initial:
        return "scope"
    if len(roots) <= n:
        return "stale"
    if roots[n] != client.root:
        return "fork"
    if len(roots) == n+1:
        return "confirmed"
    if len(roots) != n+2 or outstanding is None:
        return "ahead"
    return "needs_ack" if outstanding == replay["req"] else "wrong_request"


def demo(tmp):
    bound = codec.identity(ClockOrgan(), PROTOCOL)
    client = Client(sha(codec.canonical(bound).encode()))
    db = [tmp/(s+".sqlite") for s in ("a", "b", "c")]
    for path in db:
        with ClockOwner(path, create=True, protocol_commit=PROTOCOL) as owner:
            owner.create_session(SESSION)
    seen, checks = [], {}
    def read(i):
        result = verify(db[i], bound)
        seen.append(result["replay_steps"])
        return result
    def record(name, got, want):
        checks[name] = got
        check(got == want, name)
    empty = read(0)
    record("empty", status(client, empty), "confirmed")
    with ClockOwner(db[0], protocol_commit=PROTOCOL) as a:
        client.ack(a.forecast(SESSION, 0), "forecast")
        client.ack(a.observe(SESSION, 1, inputs(0)), "observe", inputs(0).tobytes())
    ready = read(0)
    record("ready", status(client, ready), "confirmed")
    with ClockOwner(db[0], protocol_commit=PROTOCOL) as a:
        client.ack(a.forecast(SESSION, 2), "forecast")
    pending = read(0)
    record("pending", status(client, pending), "confirmed")
    record("old_complete", status(client, ready), "stale")
    with ClockOwner(db[2], protocol_commit=PROTOCOL) as c:
        c.forecast(SESSION, 0)
        c.observe(SESSION, 1, inputs(0))
        c.terminal(SESSION, 2)
    read_closed = read(2)
    record("closed_same_revision", status(client, read_closed), "fork")
    intent = request(3, "observe", inputs(1).tobytes())
    with ClockOwner(db[0], protocol_commit=PROTOCOL) as a:
        a.observe(SESSION, 3, inputs(1))  # Deliberately ignore the returned reply.
    ahead = read(0)
    record("without_outstanding", status(client, ahead), "ahead")
    record("known_outstanding", status(client, ahead, intent), "needs_ack")
    record("different_outstanding", status(client, ahead, request(3, "observe",
           inputs(1, True).tobytes())), "wrong_request")
    with ClockOwner(db[0], protocol_commit=PROTOCOL) as a:
        response = a.observe(SESSION, 3, inputs(1))
        record("retrieval", codec.canonical(response) == ahead["last"], True)
        client.ack(response, "observe", inputs(1).tobytes())
        record("acknowledged", status(client, ahead), "confirmed")
        client.ack(a.terminal(SESSION, 4), "terminal")
    final = read(0)
    record("complete", status(client, final), "confirmed")
    with ClockOwner(db[1], protocol_commit=PROTOCOL) as b:
        b.forecast(SESSION, 0)
        b.observe(SESSION, 1, inputs(0, True))
        b.forecast(SESSION, 2)
        b.observe(SESSION, 3, inputs(1))
        b.terminal(SESSION, 4)
    alternate = read(1)
    record("same_final_checkpoint", alternate["state"] == final["state"], True)
    record("same_final_receipt", alternate["last"] == final["last"], True)
    record("wrong_history", status(client, alternate), "fork")
    record("different_profile", status(Client(sha(b"different profile")), final), "scope")
    revisions = [len(x["roots"])-1 for x in (final, alternate, read_closed)]
    check(revisions == [5, 5, 3] and seen == [0, 2, 2, 4, 4, 6, 6], "accounting")
    return dict(checks=checks, committed_events=revisions, replay_core_steps_by_read=seen,
                replay_core_steps=sum(seen), model_ids=bound["models"], vectors=vectors(),
                external_anchor_durable=False, actual_crash=False)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--scratch", type=Path, required=True)
    args = p.parse_args()
    setup(args.root.resolve())
    with TemporaryDirectory(prefix="owner-span-", dir=args.scratch) as name:
        print(json.dumps(demo(Path(name)), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
