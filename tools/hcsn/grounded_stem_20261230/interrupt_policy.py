"""One-way temporal proposal gate. Does not access next observations or devices."""
from hashlib import sha256
import re
import numpy as np

from . import android_policy as base, interrupt_field as field
from policy import ThetaMemory, advance
from hia_action import choose

MODES = ("physical", "direct", "original", "static", "one_bit", "linear",
         "no_theta", "wait_only", "down_only", "command_only")
WAIT = {"action_type":"wait"}


def key(text):
    return sha256(text.encode("utf8")).digest()


def scene(nodes, w, h):
    # Fixed-size signature. Noninteractive clocks and counters are excluded.
    return key(repr([(n["class_name"],n["text"],n["description"],n["bounds"])
                     for n in nodes if n["enabled"] and (n["editable"] or n["clickable"])
                     and n["bounds"][1] > h*.04 and n["bounds"][0] < w]))


def locate(d, action):
    if not action or "x" not in action:
        return None
    x,y = action["x"], action["y"]
    covered = []
    for n in d["nodes"]:
        l,t,r,b = n["bounds"]
        if l <= x < r and t <= y < b and n["enabled"] and (n["editable"] or n["clickable"]):
            covered.append(((r-l)*(b-t), (l,t,r,b), n["class_name"], n["text"], n["description"]))
    return key(repr(min(covered))) if covered else None


def command(d, old):
    # For ambiguous bare "scroll up", assume a finger gesture on the content.
    # Preserve explicit destinations and all non-scroll directions.
    q = base.normalize(d["instruction"])
    if old and old.get("direction") == "up" and re.match(r"^(?:please )?scroll up\b",q):
        if not re.search(r"\b(?:top|beginning|previous|earlier|back|first|start)\b",q):
            return dict(old, direction="down")
    return old


def quantize(v):
    return max(0,min(100,int(round(100*float(v)))))


class Stream:
    def __init__(self):
        self.gate = field.model()
        self.theta = ThetaMemory(backend="hia")
        self.reset()

    def reset(self):
        self.address = None
        self.scene = None
        self.last_target = None
        self.clear_pulse()

    def clear_pulse(self):
        self.b = np.full(2,.375)
        self.a = np.ones(2)
        self.theta.reset()
        self.h = np.zeros(2)
        self.ema = np.zeros(3)

    def predict(self, d):
        raw = base.predict(d)
        static = command(d,raw)
        q = base.normalize(d["instruction"])
        address = key(q)
        repeat = address == self.address
        digest = scene(d["nodes"],d["width"],d["height"])
        target = locate(d, raw)
        if not repeat:
            self.clear_pulse()
        kind = base.parse(d)[0]
        repeatable = kind in ("scroll", "navigate_back", "navigate_home", "input_text", "long_press")
        progress = any(n["class_name"].endswith("ProgressBar") for n in d["nodes"])
        context = (int(raw is None), int(repeat and self.scene!=digest),
                   int(kind=="open_app"), int(repeatable),
                   int(repeat and target is not None and target==self.last_target), int(progress))
        memory = (quantize(self.b[0]-self.b[1]),quantize(self.a[1]-self.a[0]),
                  quantize(self.h[0]-self.h[1]))
        row = memory+context
        strength = field.score(self.gate,row)
        def active(v):
            return choose([[int(v)]],[1],field.THRESHOLD,1)[0]==0
        def linear(signal):
            v = sum(x*w for x,w in zip(tuple(signal)+context,field.LAW,strict=True))
            return active(v)
        veto = active(strength)
        visible = {
            "physical": WAIT if veto else static,
            "direct": WAIT if linear(memory) else static,
            "original": raw, "static": static,
            "one_bit": WAIT if linear((11,17,5) if repeat else (0,0,0)) else static,
            "linear": WAIT if linear(tuple(map(quantize,self.ema))) else static,
            "no_theta": WAIT if linear((*memory[:2],0)) else static,
            "wait_only": WAIT if veto else raw,
            "down_only": dict(raw,direction="down") if raw and raw.get("direction") in ("up","down") else raw,
            "command_only": WAIT if repeat and not repeatable else static,
        }
        # Causal update after reading the old memory, irrespective of the outcome.
        self.b, self.a = advance(np.array([1.,-1.]),self.b,self.a,.3)
        self.h = self.theta.step(self.b,.3)
        self.ema = .75*self.ema + np.array([.11,.17,.05])
        self.address, self.scene, self.last_target = address, digest, target
        return [visible[m] for m in MODES]
