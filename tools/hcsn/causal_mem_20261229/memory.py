"""Offline typed memory for recorded HCSN scores. Local Linux, cooperating processes only."""
import fcntl
import json
import os
from pathlib import Path
import tempfile

from slot import Q, lanes, require, sha

SLOTS = ("MEM", "PRED")
FORMAT = "hepta.research.hcsn.slot-pair.v1"
MAX_SEQ = (1 << 63)-1


def wire(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def decode(raw):
    value = json.loads(raw)
    require(raw == wire(value), "noncanonical data")
    return value


def natural(x):
    return type(x) is int and 0 < x <= MAX_SEQ


def validate_catalog(catalog):
    require(catalog["schema"] == FORMAT and catalog["authority"] == "DENY_ALL", "catalog")
    frames = catalog["frames"]
    require(type(frames) is list and len(frames) >= 2, "frames")
    for index, frame in enumerate(frames, 1):
        require(natural(frame["index"]) and frame["index"] == index and
                type(frame["source"]) is str and frame["source"], "origin")
        require(natural(frame["generation"]) and frame["generation"] in (1, 2), "model")
        for name in SLOTS:
            require(type(frame[name]) is list, "vector")
            lanes(tuple(frame[name]))
    require([f["generation"] for f in frames] == sorted(f["generation"] for f in frames)
            and frames[0]["generation"] == 1 and frames[-1]["generation"] == 2, "switch")


def publish(folder, revision, raw):
    with tempfile.NamedTemporaryFile(dir=folder, prefix=".staging-", delete=False) as f:
        require(f.write(raw) == len(raw), "short write")
        f.flush()
        os.fsync(f.fileno())
    os.link(f.name, folder / f"{revision:020}.json")
    os.unlink(f.name)
    fd = os.open(folder, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Owner:
    """Cold replay uses a Python provenance reducer. New writes additionally require HIA."""

    def __init__(self, directory, catalog, root, expected_tip, kernel=None):
        validate_catalog(catalog)
        require(sha(wire(catalog)) == root, "catalog pin")
        self.frames = decode(wire(catalog))["frames"]
        self.kernel = kernel
        self.directory = Path(directory)
        self.guard = (self.directory / "local.lock").open("a+b")
        self.tip = self.root = root
        self.states = [dict(epoch=1, generation=1, blocked=[], high={s:0 for s in SLOTS},
                            ids={s:[] for s in SLOTS}, values={s:None for s in SLOTS})]
        self.seen = {}
        try:
            fcntl.flock(self.guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            for seq, path in enumerate(sorted(self.directory.glob("*.json")), 1):
                require(path.name == f"{seq:020}.json", "revision gap")
                raw = path.read_bytes()
                item = decode(raw)
                q = item["request"]
                state = self.reduce(q)
                require(raw == wire(dict(request=q,state=state)), "replay mismatch")
                self.remember(q, state, sha(raw))
            require(self.tip == expected_tip, "external tip mismatch")
        except BaseException:
            self.close()
            raise

    def close(self):
        self.guard.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    @property
    def state(self):
        return self.states[-1]

    def previous_prediction(self):
        """Read-only eight-wide proposal for the immediately following event, or abstain."""
        require(not self.guard.closed, "closed")
        ids, values = self.state["ids"], self.state["values"]
        if not all(ids.values()):
            return None
        i = ids["MEM"][-1]
        if i != ids["PRED"][-1] or any(j != i for j in self.state["high"].values()):
            return None
        frame = self.frames[i-1]
        if frame["generation"] != self.state["generation"]:
            return None
        signed = tuple(2*p-Q for p in values["PRED"][1])
        if any(abs(p) > 8*Q for p in signed):
            return None
        return dict(authority="DENY_ALL", event=i+1, previous=i, receipt=self.tip,
                    generation=frame["generation"], epoch=self.state["epoch"],
                    prediction=list(signed)+list(values["MEM"][1]))

    def request(self, op_id, op, argument=None):
        return dict(op_id=op_id, parent=self.tip, root=self.root, seq=len(self.states),
                    epoch=self.state["epoch"], generation=self.state["generation"],
                    op=op, argument=argument)

    def reduce(self, q):
        # Pure replay. Derive first and latest by filtering committed event IDs,
        # independently of the binary payload returned by the HIA implementation.
        require(type(q) is dict and type(q.get("op_id")) is str and
                0 < len(q["op_id"]) <= 128 and q["op_id"] not in self.seen, "operation id")
        op, arg = q.get("op"), q.get("argument")
        require(type(op) is str and len(self.states) <= MAX_SEQ and
                wire(q) == wire(self.request(q["op_id"],op,arg)), "version or schema")
        state = decode(wire(self.state))
        ids, high, blocked = state["ids"], state["high"], state["blocked"]
        if op == "WRITE":
            require(type(arg) is dict and set(arg) == {"slot","index"} and
                    arg["slot"] in SLOTS and natural(arg["index"]), "write type")
            name, i = arg["slot"], arg["index"]
            require(high[name] < i <= len(self.frames) and i >= max(high.values()), "event time")
            frame = self.frames[i-1]
            require(frame["generation"] == state["generation"], "origin generation")
            require(frame["source"] not in blocked, "revoked source")
            ids[name].append(i)
            high[name] = i
        elif op == "HOLD":
            require(arg in SLOTS, "hold type")
        elif op == "RESET":
            require(arg is None and state["epoch"] < MAX_SEQ, "reset")
            state["epoch"] += 1
            ids = {s:[] for s in SLOTS}
        elif op == "UPGRADE":
            cut = sum(f["generation"] == 1 for f in self.frames)
            require(arg is None and state["generation"] == 1 and
                    all(i == cut for i in high.values()), "cutover")
            state["generation"] = 2
        elif op == "ROLLBACK":
            require(natural(arg) and arg < len(self.states)-1, "target revision")
            target = self.states[arg]
            require(target["epoch"] == state["epoch"] and
                    target["generation"] == state["generation"], "barrier")
            ids = target["ids"]
        elif op == "REVOKE":
            require(type(arg) is str and arg not in blocked and
                    any(f["source"] == arg for f in self.frames), "revocation")
            blocked.append(arg)
        else:
            raise ValueError("operation")
        for name in SLOTS:
            keep = [i for i in ids[name] if self.frames[i-1]["source"] not in blocked]
            state["ids"][name] = keep
            state["values"][name] = None if not keep else [
                self.frames[i-1][name] for i in (keep[0],keep[-1])]
        return state

    def transition(self, q, state):
        k, op, arg = self.kernel, q["op"], q["argument"]
        require(k is not None, "read-only")
        for name in SLOTS:
            prior = self.state["values"][name]
            pair = None if prior is None else tuple(map(tuple,prior))
            if op == "WRITE" and arg["slot"] == name:
                pair = k.step(pair, "WRITE", tuple(self.frames[arg["index"]-1][name]))
            elif op == "HOLD" and arg == name:
                pair = k.step(pair, "HOLD")
            elif op in ("RESET","REVOKE","ROLLBACK"):
                pair = k.step(pair, "RESET")
                for i in state["ids"][name]:
                    pair = k.step(pair, "WRITE", tuple(self.frames[i-1][name]))
            require(wire(pair) == wire(state["values"][name]), "native/reducer mismatch")
            # Persist bytes decoded from HIA after checking the reference.
            state["values"][name] = decode(wire(pair))

    def remember(self, q, state, tip):
        self.seen[q["op_id"]] = (wire(q), tip)
        self.states.append(state)
        self.tip = tip

    def apply(self, q):
        require(not self.guard.closed, "closed")
        q = decode(wire(q))
        require(type(q) is dict and type(q.get("op_id")) is str, "operation id")
        seen = self.seen.get(q["op_id"])
        if seen:
            require(wire(q) == seen[0], "conflicting retry")
            return {"duplicate":True, "receipt":seen[1]}
        state = self.reduce(q)
        self.transition(q, state)
        raw = wire(dict(request=q,state=state))
        try:
            publish(self.directory, q["seq"], raw)
        except BaseException:
            # Ambiguous directory durability. Force recovery with an outside tip.
            self.close()
            raise
        self.remember(q, state, sha(raw))
        return {"duplicate":False, "receipt":self.tip}
