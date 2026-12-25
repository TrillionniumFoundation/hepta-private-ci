"""An owner receives a basis and changes its own projection database only."""
from pathlib import Path
import socket
import sqlite3
import sys

import numpy as np

from ..hidden_durable import durable as d
from ..hidden_packed import codec as q
from ..hidden_shares import shares as s
from . import wire


def retained(rows):
    if any(len(raw) != 148 for raw in rows):
        raise ValueError("bad projection row")
    scale = np.array([np.frombuffer(v, "<f4", 1)[0] for v in rows], float)
    if not np.isfinite(scale).all() or (scale < 0).any():
        raise ValueError("bad scale")
    codes = q.unpack(b"".join(v[4:] for v in rows), 96*len(rows), 12)
    return q.h.augment(((codes.reshape(-1, 96)-2047)/2047)*scale[:, None])


class Participant:
    def __init__(self, root, actor):
        self.root, self.actor = root, actor
        self.mapping = None

    def answer(self, request, raw):
        op = request["operation"]
        if op == "install":
            cfg = q.Config(request["m"], 12, request["sigma2"], .1)
            centers = np.frombuffer(raw, "<f8").reshape(cfg.m, 96)
            self.mapping = q.Map(cfg, centers)
            self.identity = request["basis"]
            return dict(status="loaded"), b""
        ticket = request["request"]
        d.require(op in ("prepare", "apply") and ticket["owner"] == self.actor
                  and ticket["bits"] == 12 and ticket["basis"] == self.identity, "misrouted request")
        name = "local"+str(self.actor)
        task, row = ticket["task"], ticket["ordinal"]
        metric = dict(scanned=0)
        with d.connect(self.root, name) as conn:
            actual = d.fingerprint(conn, name, metric)
            position = d.position(conn, request["expected"], actual, ticket if op == "apply" else None)
            if op == "prepare":
                ok = conn.execute("SELECT 1 FROM projection WHERE task=? AND ordinal=?", (task, row)).fetchone()
                n = conn.execute("SELECT count(*) FROM projection WHERE task=?", (task,)).fetchone()[0]
                d.require(ok and n == request["n"] and n >= 9, "invalid local removal")
                return dict(status="eligible", **metric), b""
            if position == "old":
                with d.transaction(conn):
                    cur = conn.execute("DELETE FROM projection WHERE task=? AND ordinal=?", (task, row))
                    d.require(cur.rowcount == 1, "unexpected absence")
                    d.put(conn, dict(previous=actual, claim=ticket["id"], version=ticket["version"]+1))
                    d.crash(3, request["fault"])
                d.crash(4, request["fault"])
                actual = d.fingerprint(conn, name, metric)
            d.require(not conn.execute("SELECT 1 FROM projection WHERE task=? AND ordinal=?",
                                       (task, row)).fetchone(), "row still present")
            keep = [t[0] for t in conn.execute("SELECT body FROM projection WHERE task=? ORDER BY ordinal",
                                              (task,))]
            d.require(len(keep) == request["n"]-1 and len(keep) >= 8, "wrong count")
            x = self.mapping.transform(retained(keep))
            cfg = self.mapping.cfg
            full = q.encode(x, request["domain"], cfg)
            packet = s.compact(full, cfg, len(keep))
            return dict(status="changed", digest=actual, decoded=len(keep), **metric), packet


def run(fd, root, actor):
    participant = Participant(root, actor)
    with socket.socket(fileno=fd) as channel:
        while True:
            try:
                doc, packet, _ = wire.receive(channel)
            except EOFError:
                return
            try:
                answer, payload = participant.answer(doc, packet)
            except (sqlite3.DatabaseError, PermissionError, ValueError, KeyError):
                answer, payload = dict(status="blocked"), b""
            wire.send(channel, answer, payload)


if __name__ == "__main__":
    run(int(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
