"""Separate prefix-only inference from the immutable local media provider."""

import json
import sqlite3
from pathlib import Path

import gauge
import numpy as np
import packet
import receiver
import render_selected

import decision

GRID = Path(__file__).resolve().parents[1]
AUDIO = (np.dtype("<i2"), (3, 1600))
VIDEO = (np.dtype("u1"), (3, 5, 32, 32, 3))


def store(folder, audio, video, outcomes, tag):
    """Prepare a private source. No labels or media after 1.4 seconds are stored."""
    count = len(audio)
    if (
        audio.shape != (count, 7, 1600) or audio.dtype != np.int16
        or video.shape != (count, 7, 5, 32, 32, 3) or video.dtype != np.uint8
        or outcomes.dtype != np.bool_ or outcomes.shape != (2*count, 2)
        or type(tag) is not str or not tag
    ):
        raise ValueError("staging")
    folder.mkdir(mode=0o700)
    with (folder / "prefix.npz").open("xb") as f:
        np.savez(f, audio=audio[:, :4], video=video[:, :4], tag=np.asarray(tag))
    db = sqlite3.connect(folder / "segments.db")
    try:
        with db:
            db.execute("CREATE TABLE setting(version TEXT NOT NULL)")
            db.execute("INSERT INTO setting VALUES(?)", (tag,))
            db.execute("CREATE TABLE outcome(i INTEGER, n INTEGER, ok INTEGER, PRIMARY KEY(i,n))")
            db.executemany("INSERT INTO outcome VALUES(?,?,?)",
                           [(i,n,int(y[n])) for i,y in enumerate(outcomes) for n in range(2)])
            db.execute("CREATE TABLE asset(k INTEGER, part INTEGER, data BLOB, PRIMARY KEY(k,part))")
            for which, src in enumerate((audio,video), start=1):
                db.executemany("INSERT INTO asset VALUES(?,?,?)", (
                    (i,which,x[4:7].tobytes()) for i,x in enumerate(src)
                ))
    finally:
        db.close()


class Provider:
    def __init__(self, folder, tag):
        uri = (folder / "segments.db").resolve().as_uri() + "?mode=ro"
        self.db = sqlite3.connect(uri, uri=True)
        if self.db.execute("SELECT version FROM setting").fetchall() != [(tag,)]:
            self.db.close()
            raise ValueError("source identity")
        self.tag = tag
        self.attempts = self.bytes = 0

    def read(self, i, n, part):
        if part not in (1, 2) or n not in (0, 1):
            raise ValueError("order")
        ok, = self.db.execute("SELECT ok FROM outcome WHERE i=? AND n=?", (i,n)).fetchone()
        self.attempts += 1
        if not ok:
            return b""
        data, = self.db.execute(
            "SELECT data FROM asset WHERE k=? AND part=?", (i//2,part)
        ).fetchone()
        self.bytes += len(data)
        return data

    def close(self):
        self.db.close()


def array(which, payload):
    dt, shape = {1: AUDIO, 2: VIDEO}[which]
    if type(payload) is not bytes or len(payload) != int(np.prod(shape))*dt.itemsize:
        raise ValueError("segment size")
    return np.frombuffer(payload, dtype=dt).reshape((1,*shape))


def load_prefix(folder):
    with np.load(folder/"prefix.npz", allow_pickle=False) as data:
        if set(data.files) != {"tag","audio","video"}:
            raise ValueError("unrequested field")
        a, v, tag = data["audio"], data["video"], data["tag"].item()
    if type(tag) is not str or not tag:
        raise ValueError("source version")
    a.flags.writeable = v.flags.writeable = False
    return a, v, tag


class Generator:
    def __init__(self, folder, assets, model_path, sha, kind, family):
        if family not in ("heads", "market") or kind not in ("F", "R", "H"):
            raise ValueError("task")
        self.audio, self.video, self.tag = load_prefix(folder)
        self.kind, self.family = kind, family
        lock = json.loads((GRID / "peer/test_sources.json").read_text())
        self.norm = receiver.load(assets / "norm-v1.npz", lock["normalizer"])
        base = receiver.load(assets / "gauge-v1.npz", lock["gauge"])
        self.model = receiver.load(model_path, sha)
        self.cut = json.loads((GRID / "training/gauge_v1.json").read_text())["cut"]
        if lock["gauge"] != self.cut["model"]:
            raise ValueError("reference model")
        self.renders = 0
        self.n = 2 * len(self.audio)
        if len(self.video) * 2 != self.n or self.n < 2:
            raise ValueError("cohort")
        roots, draft = [], []
        for lo in range(0, self.n, 32):
            ids = np.arange(lo, min(lo+32,self.n))
            v = receiver.Visible(
                tuple(receiver.PROMPTS[i%2] for i in ids),
                self.audio[ids//2],self.video[ids//2]
            )
            logits = render_selected.root(v, base, self.norm)
            roots.append(gauge.root(self.cut,v.cue,logits))
            draft.append(logits.argmax(1))
        self.roots = np.concatenate(roots)
        self.draft = np.concatenate(draft)
        modules = (
            Path(__file__), GRID/"service/delivery_log.py", Path(decision.__file__),
            Path(receiver.__file__), Path(receiver.motion.__file__),
            Path(render_selected.__file__), Path(packet.__file__), Path(gauge.__file__),
        )
        self.release = decision.digest(
            decision.canonical([self.tag,kind,family,sha,lock,self.cut]),
            self.audio.tobytes(), self.video.tobytes(),
            self.roots.tobytes(), self.draft.tobytes(),
            *(p.read_bytes() for p in modules),
        )

    def view(self, i, evidence):
        if type(i) is not int or i not in range(self.n) or not set(evidence) <= {1,2}:
            raise ValueError("input")
        # Copy this prefix only. No other requests or identity in model inputs.
        k = i // 2
        return receiver.Visible(
            (receiver.PROMPTS[i%2],),
            self.audio[k:k+1].copy(), self.video[k:k+1].copy(),
            *(array(part,evidence[part]) if part in evidence else None for part in (1,2))
        )

    def receipt(self, i, seq, order, payload):
        if not payload:
            return 1
        visible = self.view(i, {order: payload})
        if seq:
            return 2
        return 2 + int(gauge.paid(self.cut,order,visible.observe(order))[0])

    def render(self, i, evidence, mask):
        view = self.view(i,evidence)
        if self.family == "heads":
            result = render_selected.deliver(
                view,self.draft[i:i+1],mask,self.model,self.kind,self.norm
            )
        else:
            if mask != 15:
                raise ValueError("all outputs required")
            prediction = receiver.forward(self.model,self.kind,self.norm,view)
            result = packet.render(view,prediction)
        self.renders += 1
        files = result.files(0,i%2)
        decoded = packet.decode(i%2,files)
        for actual, saved in zip(decoded,(result.word[0],result.audio[0],result.frames[0]),strict=True):
            np.testing.assert_array_equal(actual,saved)
        return files
