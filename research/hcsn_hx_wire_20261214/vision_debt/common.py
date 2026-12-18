"""Adapter for the original paired protocols, with no edits to earlier modules."""
from contextlib import contextmanager
from functools import lru_cache
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(ROOT / "vision_cpu")]
from paired_cpu import pen
from paired_image import metrics
from debt_put import solution
import retrieve
import edits
import numpy as np
from scipy.interpolate import CubicHermiteSpline

flow = pen.flow
SEEDS = pen.SEEDS
MODES = ("put", "two_hits", "tangent", "no_call", "no_put")
BRANCHES = [panel + "/" + mode for panel in solution.PANELS for mode in MODES]
TASKS = ("photo", "pen")


def get_data(task):
    if task == "pen":
        with patch.object(pen, "HERE", HERE):
            x, widths, info = pen.data()
        if json.loads(json.dumps(info)) != json.loads((ROOT/"paired_cpu/result.json").read_text())["data"]:
            raise ValueError("pen source mismatch")
        return (x, widths), info
    if task == "photo":
        with patch.object(retrieve.photo_data, "CACHE", HERE/".inputs"):
            *args, info = retrieve.photo_data.data()
        if info != json.loads((ROOT/"vision_cpu/result.json").read_text())["data"]:
            raise ValueError("image or text source mismatch")
        args[2] = args[2]/np.sqrt(args[2].shape[1])
        return args, info
    raise ValueError("unknown task")


class ContractDrive:
    def __init__(self, panel, mode):
        self.h, self.q = solution.contract(**solution.PANELS[panel])
        self.mode = mode
        self.const = tuple(float(t) for t in self.reference(np.asarray(flow.D)))
        grid = np.arange(5121)/1024
        c,p,dc,dp = self.reference(grid)
        self.table = np.ascontiguousarray(np.column_stack([
            CubicHermiteSpline(grid,c,dc).c.T, CubicHermiteSpline(grid,p,dp).c.T]))
        self.table.flags.writeable = False

    def reference(self,x):
        return solution.pair(self.h,self.q,x,panic=self.mode=="two_hits")

    def cubic(self,x):
        z = np.maximum(x,0.)
        if not np.all(z <= 5.):
            raise FloatingPointError("lookup outside verified range")
        idx = np.minimum((z*1024).astype(np.intp),5119)
        u = z-idx/1024
        a,b,c,d,e,f,g,h = np.moveaxis(self.table[idx],-1,0)
        return ((a*u+b)*u+c)*u+d, ((e*u+f)*u+g)*u+h, (3*a*u+2*b)*u+c, (3*e*u+2*f)*u+g

    def __call__(self, x, exact=False):
        C,P,dc,dp = self.const
        if self.mode == "tangent":
            return flow.C0+dc*(x-flow.D), flow.P0+dp*(x-flow.D), dc, dp
        c,p,dc,dp = self.reference(x) if exact else self.cubic(x)
        if self.mode == "no_call":
            c,dc = C,0.
        if self.mode == "no_put":
            p,dp = P,0.
        # The shared recurrence subtracts C0 and P0 internally. This shift
        # exactly implements c(x)-C(panel), p(x)-P(panel) for each contract.
        return (c-C)+flow.C0, (p-P)+flow.P0, dc,dp


@lru_cache(maxsize=None)
def drive(branch):
    panel, mode = branch.split("/")
    if branch not in BRANCHES:
        raise ValueError("unknown contract or ablation")
    return ContractDrive(panel,mode)


@contextmanager
def branch_context(branch):
    """Scoped kernel injection. Run one branch per process at a time."""
    if branch in ("old", "leak", "attention", "lif"):
        yield "hx" if branch=="old" else branch
    else:
        kernel = drive(branch)
        def factory(kind):
            if kind != "hx":
                raise ValueError("expected HX tower")
            return pen.layer.CachedNumpy(kernel)
        with patch.object(pen, "dynamics", factory):
            yield "hx"


def true_pairs(task,scores):
    if task=="photo":
        return retrieve.metrics.by_image(scores)
    raise ValueError("pen uses per-sample measures")


def aggregate(matrices):
    by_key = {key: np.mean(value,axis=0) for key,value in matrices.items()}
    n = len(next(iter(by_key.values())))
    draws = np.random.default_rng(67331).multinomial(n, np.full(n,1/n), size=3000)
    summaries = {key:dict(recall=pen.pct(mat), mr=round(float(mat.mean())*100,6))
                 for key,mat in sorted(by_key.items())}
    diff = {}
    for key in ["A/put","B/put"]:
        if key not in by_key:
            continue
        changes = {}
        for other in sorted(by_key):
            if other == key:
                continue
            d = (by_key[key]-by_key[other]).mean(1)*100
            changes[other] = np.round([d.mean(), *np.quantile(draws@d/n,[.025,.975])],6).tolist()
        diff[key] = changes
    return dict(summary=summaries, paired_pp=diff)


def save(obj,name):
    (HERE/name).write_text(json.dumps(obj,indent=1,allow_nan=False)+"\n",encoding="utf8")
