"""Fixed-size local research log. The pinned frame catalog is a separate input."""
from dataclasses import dataclass
import fcntl
import os
from pathlib import Path
import struct
import sys

from forest import Node

BASE = Path(__file__).resolve().parent.with_name("causal_mem_20261229")
sys.path.insert(0, str(BASE))
from memory import MAX_SEQ, SLOTS, decode, natural, validate_catalog, wire
from slot import Q, require, sha

MAGIC = b"HCIXV001"
ROW = struct.Struct("<8s32s32s32s4Q10Q32s8x")
require(ROW.size == 256, "record layout")
WM, WP, HM, HP, RESET, UPGRADE, ROLL, REVOKE = range(1,9)


@dataclass(frozen=True, slots=True)
class Version:
    tip: str
    cmd: int = 0
    arg: int = 0
    epoch: int = 1
    gen: int = 1
    high: tuple = (0,0)
    tails: tuple = (0,0)
    first: tuple = (0,0)
    last: tuple = (0,0)


def replace(t, slot, value):
    return (t[0],value) if slot else (value,t[1])


class Journal:
    """Single writer. A failed append requires close and recovery from a trusted tip."""

    def __init__(self, path, catalog, root, expected_tip, kernel=None):
        validate_catalog(catalog)
        raw = wire(catalog)
        require(sha(raw) == root, "catalog pin")
        self.frames = decode(raw)["frames"]
        self.cut = sum(f["generation"] == 1 for f in self.frames)
        self.sources = {}
        for i,f in enumerate(self.frames,1):
            self.sources.setdefault(f["source"], i)
        self.root = root
        self.versions = [Version(root)]
        self.nodes = {0:None}
        self.writes = {}
        self.blocked = {}
        self.seen = {}
        self.kernel = kernel
        self.file = Path(path).open("a+b",buffering=0)
        try:
            fcntl.flock(self.file,fcntl.LOCK_EX|fcntl.LOCK_NB)
            fd = os.open(Path(path).parent, os.O_RDONLY|os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            self.file.seek(0)
            while record := self.file.read(ROW.size):
                require(len(record) == ROW.size, "torn record")
                tag, pin, parent, token, seq, gen, cmd, arg, *_ = ROW.unpack(record)
                require(tag == MAGIC and pin.hex() == root and parent.hex() == self.tip
                        and seq == len(self.versions) and gen == self.current.gen, "chain")
                self._commit(token, cmd, arg, record)
            require(self.tip == expected_tip, "external tip mismatch")
        except BaseException:
            self.close()
            raise

    def close(self):
        self.file.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    @property
    def current(self):
        return self.versions[-1]

    @property
    def tip(self):
        return self.current.tip

    def request(self, op_id, op, argument=None):
        return dict(op_id=op_id, parent=self.tip, root=self.root, seq=len(self.versions),
                    epoch=self.current.epoch, generation=self.current.gen, op=op, argument=argument)

    def command(self, op, arg):
        if op == "WRITE":
            require(type(arg) is dict and set(arg)=={"slot","index"} and
                    arg["slot"] in SLOTS and natural(arg["index"]), "write type")
            return WM+SLOTS.index(arg["slot"]),arg["index"]
        if op == "HOLD":
            require(arg in SLOTS,"hold type")
            return HM+SLOTS.index(arg),0
        if op == "RESET":
            require(arg is None,"reset")
            return RESET,0
        if op == "UPGRADE":
            require(arg is None,"cutover")
            return UPGRADE,0
        if op == "ROLLBACK":
            require(natural(arg),"target revision")
            return ROLL,arg
        if op == "REVOKE":
            require(type(arg) is str and arg in self.sources,"revocation")
            return REVOKE,self.sources[arg]
        raise ValueError("operation")

    def preflight(self, token, cmd, arg):
        v = self.current
        require(len(self.versions) <= MAX_SEQ and token not in self.seen, "operation id")
        if cmd in (WM,WP):
            require(v.high[cmd-WM] < arg <= len(self.frames) and arg >= max(v.high),"event time")
            frame = self.frames[arg-1]
            require(frame["generation"] == v.gen,"origin generation")
            require(frame["source"] not in self.blocked,"revoked source")
        elif cmd in (HM,HP,RESET,UPGRADE):
            require(arg == 0,"unused argument")
            if cmd == RESET:
                require(v.epoch < MAX_SEQ,"reset")
            if cmd == UPGRADE:
                require(v.gen == 1 and v.high == (self.cut, self.cut),"cutover")
        elif cmd == ROLL:
            require(natural(arg) and arg < len(self.versions)-1,"target revision")
            target = self.versions[arg]
            require((target.epoch,target.gen)==(v.epoch,v.gen),"barrier")
        elif cmd == REVOKE:
            require(natural(arg) and arg <= len(self.frames),"revocation")
            source = self.frames[arg-1]["source"]
            require(self.sources[source] == arg and source not in self.blocked,"revocation")
        else:
            raise ValueError("operation")

    def bounds(self, tails):
        pairs = [self.nodes[t].bounds() if t else (0,0) for t in tails]
        return tuple(zip(*pairs))

    def values(self, first, last):
        return {s:None if i==0 else [self.frames[i-1][s][:],self.frames[j-1][s][:]]
                for s,i,j in zip(SLOTS,first,last,strict=True)}

    def read(self, seq=None, *, history=False):
        """Current view or earlier view in the current epoch, filtered by today's revocations."""
        require(not self.file.closed,"closed")
        if seq is None:
            seq = len(self.versions)-1
        require(type(seq) is int and 0 <= seq < len(self.versions),"read version")
        v = self.versions[seq]
        require(v.epoch == self.current.epoch,"read barrier")
        first,last = (v.first,v.last) if seq == len(self.versions)-1 else self.bounds(v.tails)
        reply = dict(epoch=v.epoch,generation=v.gen,high=dict(zip(SLOTS,v.high)),
                     values=self.values(first,last))
        if history:
            reply.update(blocked=list(self.blocked),
                         ids={s:self.nodes[t].visible() if t else [] for s,t in zip(SLOTS,v.tails)})
        return reply

    @property
    def state(self):
        """Compatibility view. Materializing ids costs a traversal."""
        return self.read(history=True)

    def previous_prediction(self):
        require(not self.file.closed,"closed")
        v = self.current
        i,j = v.last
        if not i or i != j or v.high != (i,i) or self.frames[i-1]["generation"] != v.gen:
            return None
        f = self.frames[i-1]
        signed = [2*p-Q for p in f["PRED"]]
        if any(abs(p)>8*Q for p in signed):
            return None
        return dict(authority="DENY_ALL",event=i+1,previous=i,receipt=v.tip,
                    generation=v.gen,epoch=v.epoch,prediction=signed+f["MEM"])

    def native_check(self, cmd, arg, first, last):
        # The last WRITE always overwrites latest, leaving the first untouched.
        # For a view rebuild, only the two surviving endpoints are needed.
        prior = self.values(self.current.first,self.current.last)
        goal = self.values(first,last)
        for a,s in enumerate(SLOTS):
            pair = None if prior[s] is None else tuple(map(tuple,prior[s]))
            if cmd == WM+a:
                pair = self.kernel.step(pair,"WRITE",tuple(self.frames[arg-1][s]))
            elif cmd == HM+a:
                pair = self.kernel.step(pair,"HOLD")
            elif cmd in (RESET,REVOKE,ROLL):
                pair = self.kernel.step(pair,"RESET")
                for i in dict.fromkeys((first[a],last[a])):
                    if i:
                        pair = self.kernel.step(pair,"WRITE",tuple(self.frames[i-1][s]))
            require(wire(pair) == wire(goal[s]), "native mismatch")

    def _commit(self, token, cmd, arg, existing=None):
        self.preflight(token,cmd,arg)
        v = self.current
        seq = len(self.versions)
        epoch,gen,high,tails = v.epoch,v.gen,v.high,v.tails
        first,last = v.first,v.last
        try:
            if cmd in (WM,WP):
                a = cmd-WM
                self.nodes[seq] = Node(self.nodes[tails[a]],arg)
                self.writes.setdefault(self.frames[arg-1]["source"],[]).append(seq)
                high,tails = replace(high,a,arg),replace(tails,a,seq)
                first,last = replace(first,a,first[a] or arg),replace(last,a,arg)
            elif cmd == RESET:
                tails = first = last = (0,0)
                epoch += 1
            elif cmd == UPGRADE:
                gen += 1
            elif cmd == REVOKE:
                source = self.frames[arg-1]["source"]
                self.blocked[source] = seq
                for i in self.writes.get(source,()):
                    self.nodes[i].erase()
                first,last = self.bounds(tails)
            elif cmd == ROLL:
                tails = self.versions[arg].tails
                first,last = self.bounds(tails)
            values = self.values(first,last)
            raw = ROW.pack(MAGIC,bytes.fromhex(self.root),bytes.fromhex(v.tip),token,
                           seq,v.gen,cmd,arg,epoch,gen,*high,*tails,*first,*last,
                           bytes.fromhex(sha(wire(values))))
            if existing is None:
                self.native_check(cmd,arg,first,last)
                require(self.file.seek(0,os.SEEK_END) == (seq-1)*ROW.size, "external change")
                require(self.file.write(raw) == len(raw), "short write")
                os.fsync(self.file)
            else:
                require(raw == existing, "record mismatch")
            self.versions.append(Version(sha(raw),cmd,arg,epoch,gen,high,tails,first,last))
            self.seen[token] = seq
        except BaseException:
            self.close()
            raise

    def apply(self, q):
        require(not self.file.closed, "closed")
        q = decode(wire(q))
        require(type(q) is dict and type(q.get("op_id")) is str and
                0 < len(q["op_id"]) <= 128, "operation id")
        token = bytes.fromhex(sha(wire(q["op_id"])))
        seq = self.seen.get(token)
        op,arg = q.get("op"),q.get("argument")
        if seq is not None:
            prior,v = self.versions[seq-1:seq+1]
            expected = dict(op_id=q["op_id"],parent=prior.tip,root=self.root,seq=seq,
                            epoch=prior.epoch,generation=prior.gen,op=op,argument=arg)
            require(wire(q) == wire(expected) and self.command(op,arg) == (v.cmd,v.arg),
                    "conflicting retry")
            return {"duplicate":True,"receipt":v.tip}
        require(type(op) is str and wire(q)==wire(self.request(q["op_id"],op,arg)),
                "version or schema")
        require(self.kernel is not None,"read-only")
        self._commit(token,*self.command(op,arg))
        return {"duplicate":False,"receipt":self.tip}
