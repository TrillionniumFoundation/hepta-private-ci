"""Physical 0.1B lexical rows for directly observed equivalences, no backprop."""
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from . import physical_actions as a, scale_replay as r
from .scale_visit_dense import dense_history

HERE = Path(__file__).resolve().parent
SCALE = "0.1B"
N = 256
SRC = slice(a.J, a.J+N)
DEST = slice(-N-a.J,-a.J)
DRIVE = "blocks.0.drive.weight"
THRESHOLD = .493
GAIN = .55


def codes():
    j = np.arange(N)[:,None]
    t = np.arange(32) % 8
    return (2*((j >> t) & 1)-1)/np.sqrt(32.)


def response(drives):
    y = drives[:, None, :]
    return r.flow(y, np.zeros_like(y))[:,0]


def new_rows(P, eps):
    target = GAIN*np.sqrt(1./64+eps)*codes()
    return (target@np.linalg.solve(P.T@P, P.T)).astype("<f4")


class Field:
    """Only incoming lexical driving rows are changed between generations."""
    def __init__(self, root):
        manifest = json.loads((HERE/"scale_results.json").read_bytes())
        self.program = r.program_for(SCALE)
        self.w, self.heads, self.cfg, meta = a.build(root, manifest, SCALE)
        r.require(meta["template_sha256"] == json.loads((HERE/"physical_ui_results.json").read_bytes())
                  ["scales"][SCALE]["template_sha256"], "wrong parent")
        self.parent = meta["template_sha256"]
        self.P = self.w["input_projection.weight"].astype(float)
        self.bank = new_rows(self.P, self.cfg.rms_eps)
        self.bank.flags.writeable = False
        self.w[DRIVE][SRC] = self.bank
        for path in ("time","gate","drive"):
            self.w[f"blocks.0.{path}.bias"][SRC] = 0
            if path!="drive":
                self.w[f"blocks.0.{path}.weight"][SRC] = 0
        for k in range(self.cfg.layers):
            self.w[f"blocks.{k}.out.weight"][DEST] = 0
            r.require(not self.w[f"blocks.{k}.out.bias"][DEST].any(),"side bias")
        self.w["blocks.0.out.weight"][DEST,SRC] = np.eye(N)/(3*self.cfg.effective_residual_scale)
        self.zero = a.digest(self.w, self.program)
        self.positions = np.arange(N)
        self.rebuild()

    def rebuild(self):
        # The same row supplies the input symbol and its detector. No class
        # representative or external word relation enters the forward pass.
        raw = self.w[DRIVE][SRC].astype(float)@self.P
        x = (raw/np.linalg.norm(raw,axis=1)[:,None]).astype("<f4")
        self.inputs = x
        u = x.astype(float)@self.P.T
        z = u/np.sqrt((u*u).mean(1,keepdims=True)+self.cfg.rms_eps)
        values = response(z@self.w[DRIVE][SRC].astype(float).T)
        self.hits = values >= THRESHOLD
        expected = self.positions[:,None] == self.positions[None,:]
        r.require(np.array_equal(self.hits, expected),"unexpected lexical output")
        self.margin = float(np.min(np.abs(values-THRESHOLD)))
        self.values = values

    def install(self, members):
        if len(members)>N or any(type(j)!=int or not 0<=j<len(members) for j in members):
            raise ValueError("invalid assignment")
        new = np.arange(N)
        new[:len(members)] = members
        r.require(np.array_equal(new[new],new), "non-idempotent partition")
        touched = np.flatnonzero(new != self.positions)
        previous = self.w[DRIVE][SRC].copy()
        prior_positions = self.positions.copy()
        self.w[DRIVE][a.J+touched] = self.bank[new[touched]]
        self.positions = new
        try:
            self.rebuild()
        except Exception:
            self.w[DRIVE][SRC] = previous
            self.positions = prior_positions
            self.rebuild()
            raise
        return dict(changed_rows=int(len(touched)), changed_scalar_count=int((previous != self.w[DRIVE][SRC]).sum()),
                    full_sha256=a.digest(self.w,self.program),
                    lexical_sha256=sha256(self.w[DRIVE][SRC]).hexdigest(),
                    table_sha256=sha256(self.hits).hexdigest(), margin=self.margin)

    def dense(self):
        x = self.inputs
        h = np.concatenate([dense_history(self.w,self.cfg,b[:,None])[:,0] for b in np.array_split(x,2)])
        v = h[:,DEST].astype(float) - x.astype(float)@self.P[DEST].T + .375
        r.require(np.array_equal(v>=THRESHOLD, self.hits), "dense mismatch")
        return dict(events=len(x), decisions=v.size, full_layers=self.cfg.layers,
                    max_gap=float(np.max(abs(v-self.values))), margin=float(np.min(abs(v-THRESHOLD))),
                    mismatch=0, sha256=sha256(h).hexdigest())

    def exchange(self, prior, current):
        state = a.digest(self.w,self.program)
        rec = self.install(current)
        child = self.w[DRIVE][SRC].copy()
        r.require(self.install(prior)["full_sha256"] == state, "lost checkpoint")
        replay = self.install(current)
        r.require(replay == rec and np.array_equal(self.w[DRIVE][SRC],child),"unstable replay")
        return dict(**rec, restored=state)
