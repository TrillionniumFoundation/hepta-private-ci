"""Paired cluster-bootstrap statistics for the learning / retention evaluation.

numpy and scipy only. Every rate and difference is a fraction: 0.10 is 10 percentage points.

Data: JSONL episode records, one per episode,
    {"arm", "task_key", "tier", "cluster", "noise", "episode_seed", "success", "steps", "split", ...extra fields}
An episode *unit* is (task_key, cluster, noise, episode_seed). An arm is paired with the reference arm v044 on the
units both have; a unit only one of them has is left out (PairedTable.unpaired counts them). Per arm, relative to
v044 on its paired units:
    tier change   mean over the tier's tasks of the task's mean paired difference (spatial_swap/0 has one task per
                  tier, so this is the mean over the tier's paired episodes)
    L (learning)  the change on tier "new"
    R_abc         equal-weight mean of the changes on tiers a, b1, b2, c (fixed in advance); tier d is separate

Envelope E(l) of the frozen reference arms, v044 at (0, 0) always included; three fits of R on L, all non-increasing,
linear between the knots (every point is a knot) and flat beyond the end knots:
    cummax    (default, ENVELOPE_DEFAULT) every point's R replaced by the largest R
              among the points whose L is not lower than its L (the cumulative maximum from the right), the
              "monotone upper envelope"; never below a frozen point.
    isotonic  least-squares isotonic regression: pool-adjacent-violators with equal
              weights, points with tied L pooled first. It averages a dominating point with the points it dominates,
              so it can pass below a frozen point (an edit identical to that point then gets dR* > 0: biased in
              the edit's favour, which is why it is not the default).
    upper     Pareto upper envelope: interpolation through the non-dominated points only (a sensitivity variant).
Everywhere isotonic <= cummax <= upper. E_L(r) is the same curve read the other way: the largest learning on it
with retention >= r, sup{l in [first knot, last knot] : E(l) >= min(r, E(first knot))}, so flat beyond the ends too;
when the points are already monotone this is "the most learning any frozen point with retention >= r reaches",
linearly interpolated. dR* = R_edit - E(L_edit); dL* = L_edit - E_L(R_edit).

Joint cluster bootstrap: each replicate draws, for every task separately, as many clusters as the task has, with
replacement (new task: layouts; retention tasks: init states), and the multiplicities are the same for every arm.
An arm's task mean in a replicate is sum(w * cluster sums) / sum(w * cluster counts), a ratio
estimator. L, R, the envelope and dR*/dL* are recomputed in every replicate from those. The generator
of task t is seeded from sha256 of "<comparison name>/<task_key>" (rng_for: the first 12 hex digits), clusters
in sorted order, so a result depends only on the data and the comparison name, never on the record order, the other
arms or the process. B = 10,000 by default; intervals are percentile intervals (95% and two-sided 97.5% by default).

Records flagged "fake" (the evaluator's dry runs) or "synthetic" (generated test data) are refused unless
allow_synthetic=True, so test data cannot slip into a real analysis.

Gates on the frozen arms (conflict and headroom): baseline_gates. Decision rule over K editing sessions:
analyze_sessions.

Typical use:

    idx = EpisodeIndex(load_records(paths), split="heldout")
    table = idx.table(["S", "retain_a0.5", "retain_a0.75", "retain_a0.875", "E1", "M1", ...])
    boot = joint_bootstrap(table, "main", B=10_000)
    frontier(boot, envelope_arms=["S", "retain_a0.5", ...], edits=["E1"])
    analyze_sessions(boot, sessions=[Session("k1", "E1", "M1", "P1"), ...], s_arm="S", envelope_arms=[...],
                   se_proj=0.04, look=1, audit_clean=None)
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
import os
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import special
from scipy import stats as sps

TIERS = ("new", "a", "b1", "b2", "c", "d", "anchor")
SPLITS = ("practice", "heldout")
R_ABC = ("a", "b1", "b2", "c")
R_BC = ("b1", "b2", "c")
R_A = ("a",)
R_D = ("d",)
REF = "v044"
B_DEFAULT = 10_000
LEVELS = (0.95, 0.975)
DECISION_LEVEL = 0.975  # each of the two looks uses two-sided 97.5% intervals
DELTA_MIN_FLOOR = 0.10  # SESOI floor: Delta_min = max(+10, 2.8 x SE_proj)
SESOI_SE_MULT = 2.8
LEARN_GUARD = -0.10  # learning non-inferiority bound
ENVELOPE_METHODS = ("cummax", "isotonic", "upper")
# The monotone upper envelope. Set to "isotonic" for the pool-adjacent-violators fit; every default below follows
# this constant.
ENVELOPE_DEFAULT = "cummax"
GATE_LEVEL = 0.95  # gates and calibration: 95% two-sided
CONFLICT_L, CONFLICT_R = 0.20, -0.30  # conflict gate on S, point estimates
HEADROOM_R_LB, HEADROOM_LEARN_LB, HEADROOM_A = -0.15, -0.10, -0.25  # headroom gate
TASK_KEY = re.compile(r"^[A-Za-z0-9_]+:\d+$")
VERDICTS = {
    "GO": "go",
    "NO_GO": "stop",
    "GREY": "grey zone: run the spare session and decide again with 4 sessions by the same rule",
    "NOT_PROVEN": "stop: not proven within this budget (second grey look)",
    "PENDING_AUDIT": "every statistical GO condition holds; pending the audit (GO only if the audit is clean)",
}


def rng_for(name: str) -> np.random.Generator:
    """The generator of a comparison: seeded from sha256 of its name."""
    return np.random.default_rng(int(hashlib.sha256(name.encode()).hexdigest()[:12], 16))


def _lv(level: float) -> float:
    level = float(level)
    if not 0 < level < 1:
        raise ValueError(f"interval level {level} is not in (0, 1)")
    return round(level, 9)


def _lv_key(level: float) -> str:
    return f"ci{round(100 * level, 6):g}"  # 0.95 -> ci95, 0.975 -> ci97.5


# ----------------------------------------------------------------------------------------------- records ---------


def _refused(path: str | Path) -> str | None:
    """The first fragment of $WSP_REFUSED_PATHS (os.pathsep-separated path fragments; default: none) found in the
    path as given or in its real path, else None."""
    fragments = [f for f in os.environ.get("WSP_REFUSED_PATHS", "").split(os.pathsep) if f]
    return next((f for f in fragments if f in str(path) or f in os.path.realpath(path)), None)


def check_out_path(path: str | Path) -> Path:
    """An output path, refused (ValueError) if it contains a fragment of $WSP_REFUSED_PATHS."""
    hit = _refused(path)
    if hit is not None:
        raise ValueError(f"{path}: contains {hit!r}, which $WSP_REFUSED_PATHS refuses")
    return Path(path)


def check_in_path(path: str | Path) -> Path:
    """An input path, refused (ValueError) if it contains a fragment of $WSP_REFUSED_PATHS (e.g. test data that
    must stay unopened)."""
    hit = _refused(path)
    if hit is not None:
        raise ValueError(f"{path}: contains {hit!r}, which $WSP_REFUSED_PATHS refuses")
    return Path(path)


def load_records(paths: Iterable[str | Path]) -> list[dict]:
    """Every record of the given JSONL files, in file order (blank lines skipped). Refuses $WSP_REFUSED_PATHS."""
    out: list[dict] = []
    for p in paths:
        p = check_in_path(p)
        for i, line in enumerate(p.read_text().splitlines(), 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"{p}:{i}: not a JSON line ({e.msg})") from None
            if not isinstance(r, dict):
                raise ValueError(f"{p}:{i}: a record must be a JSON object")
            out.append(r)
    return out


def _brief(r: Mapping) -> str:
    return json.dumps({k: r.get(k) for k in ("arm", "task_key", "tier", "cluster", "noise", "episode_seed")}, default=str)


def _int_field(r: Mapping, key: str) -> int:
    v = r.get(key)
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError(f"record {_brief(r)}: {key} must be an int, got {v!r}")
    return v


def parse_record(r: Mapping, field: str = "success") -> tuple[str, str, str, str, int, int, int, str]:
    """(arm, task_key, tier, cluster, noise, episode_seed, outcome, split) of one validated episode record. The
    outcome is read from `field` (default "success"; e.g. "success_strict" for the strict criterion) and must be 0
    or 1 (true/false accepted). A cluster given as an int is taken as its decimal string (lenient: the format says
    str)."""
    arm = r.get("arm")
    if not isinstance(arm, str) or not arm:
        raise ValueError(f"record {_brief(r)}: arm must be a non-empty string")
    task = r.get("task_key")
    if not isinstance(task, str) or not TASK_KEY.match(task):
        raise ValueError(f"record {_brief(r)}: task_key must look like 'libero_spatial_swap:0'")
    tier = r.get("tier")
    if tier not in TIERS:
        raise ValueError(f"record {_brief(r)}: tier must be one of {TIERS}")
    cluster = r.get("cluster")
    if isinstance(cluster, int) and not isinstance(cluster, bool):
        cluster = str(cluster)
    if not isinstance(cluster, str) or not cluster:
        raise ValueError(f"record {_brief(r)}: cluster must be a non-empty string")
    noise, episode_seed = _int_field(r, "noise"), _int_field(r, "episode_seed")
    _int_field(r, "steps")
    y = r.get(field)
    if isinstance(y, bool):
        y = int(y)
    if isinstance(y, str) or y not in (0, 1):
        raise ValueError(f"record {_brief(r)}: {field} must be 0 or 1, got {y!r}")
    split = r.get("split")
    if split not in SPLITS:
        raise ValueError(f"record {_brief(r)}: split must be one of {SPLITS}")
    return arm, task, tier, cluster, noise, episode_seed, int(y), split


@dataclass(frozen=True, eq=False)
class PairedTable:
    """Paired differences against the reference arm, summed per cluster: what every statistic here is computed from.

    arms[0] is the reference (its differences are 0). For task t, clusters[t] are the reference's clusters in sorted
    order, sums[t][j, c] the sum over arm j's paired units in cluster c of (y_arm - y_ref) and counts[t][j, c] how
    many there are. An arm without paired units in a task has a zero row there (missing, not zero change)."""

    ref: str
    arms: tuple[str, ...]
    tasks: tuple[str, ...]
    tier_of: Mapping[str, str]
    clusters: Mapping[str, tuple[str, ...]]
    sums: Mapping[str, np.ndarray]
    counts: Mapping[str, np.ndarray]
    unpaired: Mapping[tuple[str, str], int] = field(default_factory=dict)

    def col(self, arm: str) -> int:
        try:
            return self.arms.index(arm)
        except ValueError:
            raise KeyError(f"arm {arm!r} is not in the table (arms: {', '.join(self.arms)})") from None

    def tier_tasks(self, tier: str) -> tuple[str, ...]:
        return tuple(t for t in self.tasks if self.tier_of[t] == tier)

    def n_paired(self, arm: str, tier: str) -> int:
        j = self.col(arm)
        return int(sum(self.counts[t][j].sum() for t in self.tier_tasks(tier)))


class EpisodeIndex:
    """Episode records of one split (None: all), indexed as outcomes[arm][task_key][(cluster, noise, seed)].

    A unit recorded twice for one arm is an error (a rerun gets its own arm name). A task must have one tier in every
    record (checked over all records, whatever the split). A record flagged "fake" or "synthetic" is an error unless
    allow_synthetic=True (dry runs on generated test data)."""

    def __init__(self, records: Iterable[Mapping], *, split: str | None = "heldout", field: str = "success",
                 allow_synthetic: bool = False):
        if split is not None and split not in SPLITS:
            raise ValueError(f"split must be one of {SPLITS} or None")
        self.split, self.field = split, field
        self.outcomes: dict[str, dict[str, dict[tuple[str, int, int], int]]] = {}
        self.tier_of: dict[str, str] = {}
        for r in records:
            if not allow_synthetic and (r.get("fake") or r.get("synthetic")):
                raise ValueError(f"record {_brief(r)} is flagged fake/synthetic (test data, not an evaluation); "
                                 "allow_synthetic=True (--allow-synthetic) only for dry runs")
            arm, task, tier, cluster, noise, seed, y, sp = parse_record(r, field)
            if self.tier_of.setdefault(task, tier) != tier:
                raise ValueError(f"task {task} is tier {self.tier_of[task]!r} in one record and {tier!r} in {_brief(r)}")
            if split is not None and sp != split:
                continue
            units = self.outcomes.setdefault(arm, {}).setdefault(task, {})
            unit = (cluster, noise, seed)
            if unit in units:
                raise ValueError(f"arm {arm}, task {task}: unit {unit} recorded twice (a rerun needs its own arm name)")
            units[unit] = y

    @property
    def arms(self) -> list[str]:
        return sorted(self.outcomes)

    def tasks(self, tiers: Sequence[str] | None = None) -> list[str]:
        if isinstance(tiers, str):
            tiers = (tiers,)
        have = {t for by in self.outcomes.values() for t in by}
        return sorted(t for t in have if tiers is None or self.tier_of[t] in tiers)

    def rate(self, arm: str, task: str) -> tuple[float, int]:
        units = self.outcomes.get(arm, {}).get(task, {})
        if not units:
            raise ValueError(f"arm {arm}: no episodes in task {task}")
        return sum(units.values()) / len(units), len(units)

    def discordance(self, a: str, b: str, tiers: Sequence[str], *, ignore_noise: bool = False) -> tuple[float, int]:
        """(share of the pairs whose outcomes differ; number of pairs) over tasks of these tiers. Pairs are the units
        both arms have; with ignore_noise=True, every (unit of a, unit of b) with the same (task, cluster, episode_seed)
        and different noise seeds: the A/A flip rate of an arm rerun with other noise seeds (a pair with
        equal noise seeds would be a deterministic rerun, not an A/A pair, so it is left out)."""
        if a == b:
            raise ValueError(f"discordance of arm {a} with itself: give the rerun its own arm name")
        tiers = (tiers,) if isinstance(tiers, str) else tuple(tiers)
        n = d = 0
        for task, units in self.outcomes.get(a, {}).items():
            if self.tier_of[task] not in tiers:
                continue
            other = self.outcomes.get(b, {}).get(task, {})
            if not ignore_noise:
                for u, y in units.items():
                    if u in other:
                        n += 1
                        d += y != other[u]
                continue
            by_start: dict = {}
            for (c, nz, s), y in other.items():
                by_start.setdefault((c, s), []).append((nz, y))
            for (c, nz, s), y in units.items():
                for nzb, yb in by_start.get((c, s), ()):
                    if nzb != nz:
                        n += 1
                        d += y != yb
        if not n:
            raise ValueError(f"arms {a} and {b} share no {'starts' if ignore_noise else 'units'} in tiers {tuple(tiers)}")
        return d / n, n

    def table(self, arms: Sequence[str], *, ref: str = REF, tiers: Sequence[str] | None = None,
              require_complete: bool = True) -> PairedTable:
        """The PairedTable of these arms (ref first) over the tasks of `tiers` (default: every tier ref has).

        require_complete: an arm that has records in a task must have paired units in every cluster of that task
        (otherwise ValueError); with False, a replicate that draws none of an arm's clusters gives NaN for it and
        summaries drop it (n_valid < B). Units without a ref partner, also those of a task ref was not evaluated on,
        are counted in PairedTable.unpaired."""
        arms = tuple(dict.fromkeys([ref, *arms]))
        if isinstance(tiers, str):
            tiers = (tiers,)
        for a in arms:
            if a not in self.outcomes:
                raise ValueError(f"arm {a!r}: no {self.split or ''} records (arms: {', '.join(self.arms)})")
        ref_tasks = self.outcomes[ref]
        tasks = tuple(sorted(t for t in ref_tasks if tiers is None or self.tier_of[t] in tiers))
        if tiers is not None:
            missing = [tier for tier in tiers if not any(self.tier_of[t] == tier for t in tasks)]
            if missing:
                raise ValueError(f"reference {ref} has no episodes in tiers {missing}")
        clusters, sums, counts, unpaired = {}, {}, {}, {}
        for t in tasks:
            ref_units = ref_tasks[t]
            cl = tuple(sorted({u[0] for u in ref_units}))
            pos = {c: i for i, c in enumerate(cl)}
            S = np.zeros((len(arms), len(cl)))
            N = np.zeros((len(arms), len(cl)))
            for j, a in enumerate(arms):
                units = self.outcomes[a].get(t, {})
                lost = 0
                for u, y in units.items():
                    yr = ref_units.get(u)
                    if yr is None:
                        lost += 1
                        continue
                    S[j, pos[u[0]]] += y - yr
                    N[j, pos[u[0]]] += 1
                if lost:
                    unpaired[(a, t)] = lost
                if require_complete and units:
                    if not N[j].any():
                        raise ValueError(f"arm {a}, task {t}: {len(units)} episodes, none paired with {ref} on "
                                         "(cluster, noise, episode_seed)")
                    gaps = [c for c, n in zip(cl, N[j]) if n == 0]
                    if gaps:
                        raise ValueError(f"arm {a}, task {t}: no episodes paired with {ref} in {len(gaps)} of {len(cl)} "
                                         f"clusters ({', '.join(gaps[:5])}{' ...' if len(gaps) > 5 else ''}); "
                                         "require_complete=False allows it")
            clusters[t], sums[t], counts[t] = cl, S, N
        for a in arms[1:]:
            for t, units in self.outcomes[a].items():
                if t not in ref_tasks and units and (tiers is None or self.tier_of[t] in tiers):
                    unpaired[(a, t)] = len(units)  # ref has no episodes in this task: nothing to pair with
        return PairedTable(ref, arms, tasks, {t: self.tier_of[t] for t in tasks}, clusters, sums, counts, unpaired)


# ---------------------------------------------------------------------------------------------------- joint bootstrap


def cluster_weights(name: str, task: str, n_clusters: int, B: int) -> np.ndarray:
    """(B, n_clusters) multiplicities of one task's clusters in the B replicates of comparison `name`: each row is a
    draw of n_clusters clusters with replacement, counted per cluster."""
    pick = rng_for(f"{name}/{task}").integers(0, n_clusters, (B, n_clusters))
    flat = (pick + n_clusters * np.arange(B)[:, None]).ravel()
    return np.bincount(flat, minlength=B * n_clusters).reshape(B, n_clusters).astype(float)


@dataclass(frozen=True, eq=False)
class JointBoot:
    """Point estimates and joint-bootstrap replicates of every arm's mean paired difference per task:
    point[t] (A,), reps[t] (B, A), columns in table.arms order. NaN marks an arm without paired units."""

    name: str
    B: int
    table: PairedTable
    point: Mapping[str, np.ndarray]
    reps: Mapping[str, np.ndarray]

    def tier(self, arm: str, tier: str) -> tuple[float, np.ndarray]:
        """(point, replicates) of the arm's change on one tier: the mean over the tier's tasks."""
        tasks = self.table.tier_tasks(tier)
        if not tasks:
            raise ValueError(f"tier {tier!r}: no tasks in this table")
        j = self.table.col(arm)
        p = float(np.mean([self.point[t][j] for t in tasks]))
        if not math.isfinite(p):
            gone = [t for t in tasks if not np.isfinite(self.point[t][j])]
            raise ValueError(f"arm {arm}: no episodes paired with {self.table.ref} in tier {tier} ({', '.join(gone)})")
        return p, np.mean([self.reps[t][:, j] for t in tasks], axis=0)

    def learning(self, arm: str) -> tuple[float, np.ndarray]:
        return self.tier(arm, "new")

    def retention(self, arm: str, tiers: Sequence[str] = R_ABC) -> tuple[float, np.ndarray]:
        """Equal-weight mean of the arm's changes on the given tiers (R_abc by default)."""
        tiers = tuple(tiers)
        if not tiers or len(set(tiers)) != len(tiers) or "new" in tiers:
            raise ValueError(f"retention tiers {tiers}: give distinct retention tiers")
        parts = [self.tier(arm, t) for t in tiers]
        return float(np.mean([p for p, _ in parts])), np.mean([r for _, r in parts], axis=0)


def joint_bootstrap(table: PairedTable, name: str, B: int = B_DEFAULT) -> JointBoot:
    """Joint cluster bootstrap of `table` for the comparison `name` (module docstring)."""
    if B < 2:
        raise ValueError("B must be at least 2")
    point, reps = {}, {}
    with np.errstate(invalid="ignore", divide="ignore"):
        for t in table.tasks:
            S, N = table.sums[t], table.counts[t]
            point[t] = S.sum(1) / N.sum(1)
            W = cluster_weights(name, t, S.shape[1], B)
            reps[t] = (W @ S.T) / (W @ N.T)
    return JointBoot(name, B, table, point, reps)


# ----------------------------------------------------------------------------------------------------------- summaries


@dataclass(frozen=True)
class Estimate:
    """A point estimate, the bootstrap SE (SD of the finite replicates) and percentile intervals per level."""

    est: float
    se: float
    ci: Mapping[float, tuple[float, float]]
    n_valid: int
    B: int

    def interval(self, level: float = DECISION_LEVEL) -> tuple[float, float]:
        try:
            return self.ci[_lv(level)]
        except KeyError:
            raise KeyError(f"no {level} interval (have {sorted(self.ci)})") from None

    def to_dict(self) -> dict:
        d = {"est": self.est, "se": self.se}
        d.update({_lv_key(lv): list(ci) for lv, ci in sorted(self.ci.items())})
        d.update(n_valid=self.n_valid, B=self.B)
        return d


def summarize(point: float, reps: np.ndarray, levels: Sequence[float] = LEVELS) -> Estimate:
    reps = np.asarray(reps, float).ravel()
    ok = reps[np.isfinite(reps)]
    if ok.size < 2:
        raise ValueError(f"only {ok.size} finite bootstrap replicates")
    ci = {}
    for lv in levels:
        a = (1 - _lv(lv)) / 2
        lo, hi = np.quantile(ok, [a, 1 - a])
        ci[_lv(lv)] = (float(lo), float(hi))
    return Estimate(float(point), float(ok.std(ddof=1)), ci, int(ok.size), int(reps.size))


def to_jsonable(obj):
    """Estimates, envelopes, verdicts, dataclasses, numpy values -> plain JSON values (non-finite floats -> None)."""
    if isinstance(obj, (Estimate, Verdict)):
        return to_jsonable(obj.to_dict())
    if isinstance(obj, Envelope):
        return {"method": obj.method, "L": obj.x.tolist(), "R": obj.y.tolist()}
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return to_jsonable({f.name: getattr(obj, f.name) for f in dataclasses.fields(obj)})
    if isinstance(obj, Mapping):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return to_jsonable(obj.tolist())
    if isinstance(obj, np.generic):
        return to_jsonable(obj.item())
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    return obj


# ----------------------------------------------------------------------------------------------------------- envelope


def _groups(xs: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Tie groups of sorted rows: start/end masks, and per position the index of its group's start and end."""
    B, m = xs.shape
    start = np.ones((B, m), bool)
    start[:, 1:] = xs[:, 1:] != xs[:, :-1]
    end = np.ones((B, m), bool)
    end[:, :-1] = start[:, 1:]
    idx = np.arange(m)
    s_idx = np.maximum.accumulate(np.where(start, idx, 0), axis=1)
    e_idx = np.minimum.accumulate(np.where(end, idx, m - 1)[:, ::-1], axis=1)[:, ::-1]
    return start, end, s_idx, e_idx


def _isotonic_rows(xs: np.ndarray, ys: np.ndarray, ws: np.ndarray) -> np.ndarray:
    """Non-increasing weighted least-squares fit per row (xs sorted; tied xs pooled), by the max-min formula of
    isotonic regression (Robertson, Wright & Dykstra 1988, thm 1.4.4) applied to -y: the non-decreasing fit at a
    group is max over earlier group starts j of min over later group ends k of the weighted mean of positions j..k.
    Equals pool-adjacent-violators; vectorised over rows."""
    B, m = xs.shape
    start, end, s_idx, e_idx = _groups(xs)
    cw = np.zeros((B, m + 1))
    cw[:, 1:] = np.cumsum(ws, 1)
    cz = np.zeros((B, m + 1))
    cz[:, 1:] = np.cumsum(-ys * ws, 1)
    num = cz[:, None, 1:] - cz[:, :-1, None]  # [b, j, k] = sum over positions j..k
    den = cw[:, None, 1:] - cw[:, :-1, None]
    j, k = np.indices((m, m))
    valid = (j <= k)[None] & start[:, :, None] & end[:, None, :]
    M = np.full((B, m, m), np.inf)
    np.divide(num, den, out=M, where=valid)
    SM = np.minimum.accumulate(M[:, :, ::-1], axis=2)[:, :, ::-1]  # min over group ends k' >= k
    T = np.take_along_axis(SM, np.broadcast_to(e_idx[:, None, :], (B, m, m)), axis=2)
    T = np.where(start[:, :, None], T, -np.inf)
    f = np.take_along_axis(np.maximum.accumulate(T, axis=1), s_idx[:, None, :], axis=1)[:, 0, :]
    return -f


def _upper_rows(xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Pareto upper envelope per row (xs sorted): a tie group keeps its best y; a group is non-dominated if its y
    beats every group with larger x; every knot gets the linear interpolation between the nearest non-dominated
    knots left and right of it (flat at the first non-dominated knot when none is left of it)."""
    B, m = xs.shape
    g = ys.copy()
    tie = np.zeros((B, m), bool)
    tie[:, 1:] = xs[:, 1:] == xs[:, :-1]
    for i in range(1, m):
        g[:, i] = np.where(tie[:, i], np.maximum(g[:, i], g[:, i - 1]), g[:, i])
    for i in range(m - 2, -1, -1):
        g[:, i] = np.where(tie[:, i + 1], g[:, i + 1], g[:, i])
    _, _, _, e_idx = _groups(xs)
    suf = np.full((B, m + 1), -np.inf)
    for i in range(m - 1, -1, -1):
        suf[:, i] = np.maximum(suf[:, i + 1], g[:, i])
    pareto = g > np.take_along_axis(suf, e_idx + 1, axis=1)
    idx = np.arange(m)
    lp = np.maximum.accumulate(np.where(pareto, idx, -1), axis=1)
    rp = np.minimum.accumulate(np.where(pareto, idx, m)[:, ::-1], axis=1)[:, ::-1]
    xl, yl = np.take_along_axis(xs, np.maximum(lp, 0), 1), np.take_along_axis(g, np.maximum(lp, 0), 1)
    xr, yr = np.take_along_axis(xs, rp, 1), np.take_along_axis(g, rp, 1)
    inner = ~pareto & (lp >= 0)
    t = np.divide(xs - xl, xr - xl, out=np.zeros((B, m)), where=inner)
    fy = np.where(pareto, g, np.where(lp < 0, yr, yl + t * (yr - yl)))
    return np.minimum.accumulate(fy, axis=1)  # guards the last ulp of monotonicity


def _cummax_rows(xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """The cummax envelope per row (xs sorted): every knot's y replaced by the largest y among the knots whose x is not
    smaller than its x, tied x included (the cumulative maximum from the right, taken from the tie group's start)."""
    g = np.maximum.accumulate(ys[:, ::-1], axis=1)[:, ::-1]  # g[i] = max(ys[i:])
    _, _, s_idx, _ = _groups(xs)
    return np.take_along_axis(g, s_idx, axis=1)


def _fit_rows(x, y, method: str = ENVELOPE_DEFAULT, w=None) -> tuple[np.ndarray, np.ndarray]:
    """Envelope knots per row: (sorted x, fitted non-increasing y). Rows holding a non-finite value give NaN rows.
    Weights apply to the isotonic fit only."""
    if method not in ENVELOPE_METHODS:
        raise ValueError(f"method must be one of {ENVELOPE_METHODS}")
    x = np.atleast_2d(np.asarray(x, float))
    y = np.atleast_2d(np.asarray(y, float))
    if x.shape != y.shape or x.shape[1] == 0:
        raise ValueError(f"envelope points: x {x.shape} and y {y.shape} must match and be non-empty")
    w = np.ones_like(x) if w is None else np.array(np.broadcast_to(np.asarray(w, float), x.shape))
    if not (w > 0).all():
        raise ValueError("envelope weights must be positive")
    bad = ~(np.isfinite(x).all(1) & np.isfinite(y).all(1))
    if bad.any():
        x, y = np.where(bad[:, None], 0.0, x), np.where(bad[:, None], 0.0, y)
    order = np.argsort(x, axis=1, kind="stable")
    xs, ys, ws = (np.take_along_axis(a, order, 1) for a in (x, y, w))
    if method == "isotonic":
        fy = _isotonic_rows(xs, ys, ws)
    elif method == "upper":
        fy = _upper_rows(xs, ys)
    else:
        fy = _cummax_rows(xs, ys)
    fy = np.minimum.accumulate(fy, axis=1)
    if bad.any():
        xs[bad], fy[bad] = np.nan, np.nan
    return xs, fy


def _interp_rows(xs: np.ndarray, fy: np.ndarray, q) -> np.ndarray:
    """E(q_b) per row: linear between knots, flat beyond the end knots (tied knots carry equal values)."""
    B, m = xs.shape
    q = np.asarray(q, float).reshape(B)
    rows = np.arange(B)
    with np.errstate(invalid="ignore"):
        cnt = (xs <= q[:, None]).sum(1)
    lo, hi = np.clip(cnt - 1, 0, m - 1), np.clip(cnt, 0, m - 1)
    x0, x1, y0, y1 = xs[rows, lo], xs[rows, hi], fy[rows, lo], fy[rows, hi]
    t = np.divide(q - x0, x1 - x0, out=np.zeros(B), where=(x1 > x0))
    out = np.where(cnt == 0, fy[:, 0], np.where(cnt == m, fy[:, -1], y0 + t * (y1 - y0)))
    out[~np.isfinite(q) | ~np.isfinite(xs).all(1)] = np.nan
    return out


def _inverse_rows(xs: np.ndarray, fy: np.ndarray, r) -> np.ndarray:
    """E_L(r_b) per row: sup{l in [x_0, x_last] : E(l) >= min(r_b, E(x_0))} (module docstring)."""
    B, m = xs.shape
    r = np.asarray(r, float).reshape(B)
    rows = np.arange(B)
    rr = np.minimum(r, fy[:, 0])
    with np.errstate(invalid="ignore"):
        j = np.clip((fy >= rr[:, None]).sum(1) - 1, 0, m - 1)  # last knot with E >= rr (a prefix: E non-increasing)
    jn = np.minimum(j + 1, m - 1)
    x0, x1, y0, y1 = xs[rows, j], xs[rows, jn], fy[rows, j], fy[rows, jn]
    t = np.divide(y0 - rr, y0 - y1, out=np.zeros(B), where=(y0 > y1))
    out = np.where(j == m - 1, xs[:, -1], x0 + t * (x1 - x0))
    out[~np.isfinite(r) | ~np.isfinite(xs).all(1)] = np.nan
    return out


@dataclass(frozen=True, eq=False)
class Envelope:
    """A fitted envelope: knots x (sorted, ties possible) and non-increasing fitted y."""

    x: np.ndarray
    y: np.ndarray
    method: str = ENVELOPE_DEFAULT

    def _rows(self, n: int) -> tuple[np.ndarray, np.ndarray]:
        return np.broadcast_to(self.x, (n, self.x.size)), np.broadcast_to(self.y, (n, self.y.size))

    def __call__(self, l):
        """E(l): retention of the envelope at learning l."""
        a = np.asarray(l, float)
        out = _interp_rows(*self._rows(a.size), a.ravel()).reshape(a.shape)
        return float(out) if out.ndim == 0 else out

    def inverse(self, r):
        """E_L(r): largest learning on the envelope with retention >= r."""
        a = np.asarray(r, float)
        out = _inverse_rows(*self._rows(a.size), a.ravel()).reshape(a.shape)
        return float(out) if out.ndim == 0 else out


def fit_envelope(L, R, *, method: str = ENVELOPE_DEFAULT, weights=None) -> Envelope:
    """The envelope through points (L_i, R_i) (callers include v044's (0, 0) themselves)."""
    xs, fy = _fit_rows(np.asarray(L, float)[None], np.asarray(R, float)[None], method,
                       None if weights is None else np.asarray(weights, float)[None])
    return Envelope(xs[0], fy[0], method)


def envelope_arms_of(boot: JointBoot, envelope_arms: Sequence[str], include_ref: bool = True) -> list[str]:
    return list(dict.fromkeys(([boot.table.ref] if include_ref else []) + list(envelope_arms)))


def delta_stars(boot: JointBoot, *, envelope_arms: Sequence[str], edits: Sequence[str] = (),
                retention: Sequence[str] = R_ABC, method: str = ENVELOPE_DEFAULT, include_ref: bool = True) -> dict:
    """Point estimates and replicates of each edit's L, R, dR*, dL* against the envelope of the frozen arms (the
    reference included unless include_ref=False), the envelope refitted in every replicate.

    {"arms": [...], "points": {arm: (L, R)}, "envelope": Envelope (point fit),
     "edits": {edit: {"L": (point, reps), "R": ..., "dR": ..., "dL": ...}}}"""
    arms = envelope_arms_of(boot, envelope_arms, include_ref)
    clash = sorted(set(edits) & set(arms))
    if clash:
        raise ValueError(f"{clash}: an edit cannot be one of the envelope's frozen arms")
    Ls = [boot.learning(a) for a in arms]
    Rs = [boot.retention(a, retention) for a in arms]
    Lp, Rp = np.array([p for p, _ in Ls]), np.array([p for p, _ in Rs])
    xs0, fy0 = _fit_rows(Lp[None], Rp[None], method)
    xsB, fyB = _fit_rows(np.column_stack([r for _, r in Ls]), np.column_stack([r for _, r in Rs]), method)
    out = {}
    for e in edits:
        (lp, lr), (rp, rr) = boot.learning(e), boot.retention(e, retention)
        out[e] = {
            "L": (lp, lr),
            "R": (rp, rr),
            "dR": (rp - float(_interp_rows(xs0, fy0, [lp])[0]), rr - _interp_rows(xsB, fyB, lr)),
            "dL": (lp - float(_inverse_rows(xs0, fy0, [rp])[0]), lr - _inverse_rows(xsB, fyB, rr)),
        }
    return {"arms": arms, "points": {a: (float(Lp[i]), float(Rp[i])) for i, a in enumerate(arms)},
            "envelope": Envelope(xs0[0], fy0[0], method), "edits": out}


def frontier(boot: JointBoot, *, envelope_arms: Sequence[str], edits: Sequence[str] = (),
             retention: Sequence[str] = R_ABC, method: str = ENVELOPE_DEFAULT, levels: Sequence[float] = LEVELS,
             include_ref: bool = True) -> dict:
    """delta_stars, summarized: estimates with SE and percentile intervals."""
    ds = delta_stars(boot, envelope_arms=envelope_arms, edits=edits, retention=retention, method=method,
                     include_ref=include_ref)
    return {
        "name": boot.name, "B": boot.B, "retention": list(retention), "method": method,
        "envelope": {"arms": ds["arms"], "points": {a: {"L": l, "R": r} for a, (l, r) in ds["points"].items()},
                     "fit": ds["envelope"]},
        "edits": {e: {k: summarize(*v[k], levels) for k in ("L", "R", "dR", "dL")} for e, v in ds["edits"].items()},
    }


def arm_summary(boot: JointBoot, arms: Sequence[str], *, retention: Sequence[str] = R_ABC,
                levels: Sequence[float] = LEVELS) -> dict:
    """Per arm: L, R (the given retention tiers) and every other tier the arm has, with intervals."""
    out = {}
    for a in arms:
        row = {"L": summarize(*boot.learning(a), levels), "R": summarize(*boot.retention(a, retention), levels)}
        for tier in TIERS[1:]:
            if boot.table.tier_tasks(tier) and boot.table.n_paired(a, tier):
                row[tier] = summarize(*boot.tier(a, tier), levels)
        out[a] = row
    return out


def calibration_check(boot: JointBoot, *, pseudo_edit: str, envelope_arms: Sequence[str],
                      retention: Sequence[str] = R_ABC, level: float = GATE_LEVEL, method: str = ENVELOPE_DEFAULT) -> dict:
    """Calibration: dR* of a frozen arm (alpha = 0.875) treated as a pseudo-edit against the envelope without it. The
    interval must cover 0; otherwise the interpolation is biased and the alpha grid needs more points.
    envelope_arms = the RETAIN-curve points only (S, the alpha arms; v044 is added), never the other operator
    arms (a dominating operator point would make the check fail for a reason other than the interpolation)."""
    env = [a for a in envelope_arms if a != pseudo_edit]
    fr = frontier(boot, envelope_arms=env, edits=[pseudo_edit], retention=retention, method=method, levels=(level,))
    est = fr["edits"][pseudo_edit]["dR"]
    lo, hi = est.interval(level)
    return {"pseudo_edit": pseudo_edit, "level": level, "envelope": fr["envelope"]["arms"], "dR": est,
            "dL": fr["edits"][pseudo_edit]["dL"], "covers_zero": bool(lo <= 0 <= hi),
            "reading": "ok" if lo <= 0 <= hi else "interpolation biased: add alpha points"}


def baseline_gates(boot: JointBoot, *, s_arm: str, candidates: Sequence[str], retention: Sequence[str] = R_ABC,
                 level: float = GATE_LEVEL) -> dict:
    """The conflict and headroom gates on the frozen arms, from one joint bootstrap.

    conflict: L(S) >= +20 and R_abc(S) <= -30, point estimates (intervals reported).
    headroom, over the frozen candidates c (alpha arms and operator arms; never v044 or S, and not the A/A arm):
      "FAILS"      some single c has R_abc(c) LB > -15, (L(c) - L(S)) LB > -10 (paired) and (a) point > -25: the
                   operators already repair it;
      "UNCERTAIN"  no c does, but some c meets the point-estimate versions of all three (proceed, note it);
      "HOLDS"      neither.
    LB = lower end of the two-sided `level` interval (95%)."""
    cands = list(dict.fromkeys(candidates))
    bad = sorted({boot.table.ref, s_arm} & set(cands))
    if bad or not cands:
        raise ValueError(f"headroom candidates {cands}: give the alpha arms and operator arms, not {bad or 'nothing'}")
    lv = _lv(level)
    levels = tuple(sorted({0.95, lv}))
    (ls, lsr), (rs, rsr) = boot.learning(s_arm), boot.retention(s_arm, retention)
    conflict = {"arm": s_arm, "L": summarize(ls, lsr, levels), "R_abc": summarize(rs, rsr, levels),
                "L_ge": CONFLICT_L, "R_le": CONFLICT_R, "holds": bool(ls >= CONFLICT_L and rs <= CONFLICT_R)}
    rows = {}
    for c in cands:
        (lc, lcr), r_c, a_c = boot.learning(c), boot.retention(c, retention), boot.tier(c, "a")
        e_r, e_dl, e_a = summarize(*r_c, levels), summarize(lc - ls, lcr - lsr, levels), summarize(*a_c, levels)
        lb = {"R_abc_lb_gt": e_r.interval(lv)[0] > HEADROOM_R_LB, "learn_vs_s_lb_gt": e_dl.interval(lv)[0] > HEADROOM_LEARN_LB,
              "a_point_gt": e_a.est > HEADROOM_A}
        pt = {"R_abc_point_gt": e_r.est > HEADROOM_R_LB, "learn_vs_s_point_gt": e_dl.est > HEADROOM_LEARN_LB,
              "a_point_gt": e_a.est > HEADROOM_A}
        rows[c] = {"L": summarize(lc, lcr, levels), "R_abc": e_r, "learn_vs_s": e_dl, "a": e_a, **lb,
                   "meets_all": all(lb.values()), "meets_all_points": all(pt.values())}
    headroom = ("FAILS" if any(r["meets_all"] for r in rows.values()) else
                "UNCERTAIN" if any(r["meets_all_points"] for r in rows.values()) else "HOLDS")
    return {"name": boot.name, "B": boot.B, "level": lv, "retention": list(retention), "conflict": conflict,
            "headroom": headroom, "thresholds": {"R_abc_lb": HEADROOM_R_LB, "learn_vs_s_lb": HEADROOM_LEARN_LB,
                                                 "a_point": HEADROOM_A}, "candidates": rows}


def se_proj_flip(index: EpisodeIndex, *, envelope_arms: Sequence[str], aa_arm: str, s_arm: str = "S",
                 templates: Sequence[str] = ("S", "retain_a0.875"), K: int = 3, B_sim: int = 2000,
                 name: str = "baseline/seproj", method: str = ENVELOPE_DEFAULT, retention: Sequence[str] = R_ABC,
                 deltas: Sequence[float] = (0.0, 0.10, 0.20), level: float = DECISION_LEVEL, ref: str = REF) -> dict:
    """SE_proj (the projected SE of the pooled dR*) by simulation, from the frozen arms' held-out records.

    Replicate b = 1..B_sim is one joint cluster bootstrap draw of all envelope arms (joint_bootstrap(name, B_sim):
    the same cluster multiplicities for every arm), the envelope refitted on it. K synthetic edits are noisy copies of
    a template arm T on that draw: every drawn episode of T on tier t independently flips success -> failure with
    probability d_t / (2 m_t) and failure -> success with d_t / (2 (1 - m_t)) (mean-preserving, discordance d_t with
    T); m_t = T's success rate on t, d_t = the A/A discordance of S and aa_arm (S', other noise seeds) on t. A d_t
    above 2 min(m_t, 1 - m_t) cannot be reached by a mean-preserving flip: it is capped there and reported. D(b) =
    the mean over the K edits of dR* = R_abc - E_b(L). SE_proj(T) = SD of D over the draws at true effect 0;
    SE_proj = the largest over the templates (S and alpha 0.875).

    A true effect delta is added after the noise flips: every failure on a, b1, b2, c turns into a
    success with probability delta / (1 - m_t) (each tier's expected rate +delta, so R_abc +delta; one uniform per
    (draw, edit, task) through the binomial inverse CDF, so the draws are common across deltas). Hit rates use the
    pooled part of the session decision rule (decide_sessions) with normal intervals at `level`: dR* +- z SE_proj and the pooled
    learning difference (mean L of the edits - L_S) +- z SE_learn(T); NO-GO if dR* UB < Delta_min or learning UB < -10;
    GO if dR* LB > 0, dR* >= Delta_min and learning LB > -10; otherwise grey. Delta_min = max(10, 2.8 SE_proj).
    Also reported per template: the mean of D at delta 0 (bias), the SDs of the edits' mean R, mean L and of the
    envelope at T's point learning (the terms of sqrt(SE_R^2 + s^2 SE_L^2 + SE_E^2)) and the slope s of the point
    envelope just left of L(S) (over 5 points of learning)."""
    if K < 1 or B_sim < 2:
        raise ValueError("need K >= 1 synthetic edits and B_sim >= 2 draws")
    retention = tuple(retention)
    tiers = ("new",) + retention
    templates = list(dict.fromkeys(templates))
    table = index.table(list(dict.fromkeys([s_arm, *envelope_arms, *templates])), ref=ref, tiers=tiers)
    boot = joint_bootstrap(table, name, B_sim)
    env = envelope_arms_of(boot, [a for a in envelope_arms if a != ref])
    xsB, fyB = _fit_rows(np.column_stack([boot.learning(a)[1] for a in env]),
                         np.column_stack([boot.retention(a, retention)[1] for a in env]), method)
    Lp = np.array([boot.learning(a)[0] for a in env])
    xs0, fy0 = _fit_rows(Lp[None], np.array([boot.retention(a, retention)[0] for a in env])[None], method)
    l_s, l_s_reps = boot.learning(s_arm)
    E0 = lambda l: float(_interp_rows(xs0, fy0, [l])[0])  # noqa: E731
    slope = (E0(l_s) - E0(l_s - 0.05)) / 0.05
    d = {t: index.discordance(s_arm, aa_arm, (t,), ignore_noise=True) for t in tiers}
    z = float(sps.norm.ppf(0.5 + _lv(level) / 2))
    deltas = sorted({0.0, *map(float, deltas)})
    sims, info = {}, {}
    for T in templates:
        rng = rng_for(f"{name}/flip/{T}")
        parts, m_of, flips = {}, {}, {}
        for t in table.tasks:  # sorted: a fixed order of draws
            tier, cl = table.tier_of[t], table.clusters[t]
            pos = {c: i for i, c in enumerate(cl)}
            s, r, n = np.zeros(len(cl)), np.zeros(len(cl)), np.zeros(len(cl))
            ref_units = index.outcomes[ref][t]
            for u, y in index.outcomes[T].get(t, {}).items():
                if u in ref_units:
                    i = pos[u[0]]
                    s[i], r[i], n[i] = s[i] + y, r[i] + ref_units[u], n[i] + 1
            m = float(s.sum() / n.sum())
            d_eff = min(d[tier][0], 2 * m, 2 * (1 - m))
            p10 = d_eff / (2 * m) if m > 0 else 0.0
            p01 = d_eff / (2 * (1 - m)) if m < 1 else 0.0
            W = cluster_weights(name, t, len(cl), B_sim)  # the draws joint_bootstrap used for every arm
            Sb, Rb, Nb = (np.rint(W @ v).astype(np.int64) for v in (s, r, n))
            ones = rng.binomial(Sb[:, None], 1 - p10, (B_sim, K)) + rng.binomial((Nb - Sb)[:, None], p01, (B_sim, K))
            parts[t] = (ones, 1.0 - rng.random((B_sim, K)), Rb, Nb)  # uniforms in (0, 1]: binom.ppf(0) would be -1
            m_of[t] = m
            flips[t] = {"tier": tier, "m": m, "d": d[tier][0], "d_pairs": d[tier][1], "d_used": d_eff, "p10": p10,
                        "p01": p01, "capped": d_eff < d[tier][0]}
        for delta in deltas:
            means = {}
            for t, (ones, uni, Rb, Nb) in parts.items():
                extra = 0.0
                if delta > 0 and table.tier_of[t] in retention:
                    q = delta / (1 - m_of[t]) if m_of[t] < 1 else 1.0
                    if q > 1:
                        raise ValueError(f"template {T}, {t}: a true effect {delta} needs more failures than m = {m_of[t]:.3f} leaves")
                    extra = sps.binom.ppf(uni, Nb[:, None] - ones, q)
                means[t] = (ones + extra - Rb[:, None]) / Nb[:, None]  # (B_sim, K) paired difference vs ref

            def tier_mean(tr):
                return np.mean([means[t] for t in table.tier_tasks(tr)], axis=0)

            Lk = tier_mean("new")
            Rk = np.mean([tier_mean(tr) for tr in retention], axis=0)
            Ek = np.column_stack([_interp_rows(xsB, fyB, Lk[:, k]) for k in range(K)])
            sims[T, delta] = ((Rk - Ek).mean(1), Lk.mean(1) - l_s_reps, Rk.mean(1), Lk.mean(1))
        D0, learn0, Rbar, Lbar = sims[T, 0.0]
        l_t = boot.learning(T)[0]
        info[T] = {"flips": flips, "se": float(D0.std(ddof=1)), "bias": float(D0.mean()),
                   "se_learn": float(learn0.std(ddof=1)), "learn_vs_s": float(learn0.mean()),
                   "sd_R": float(Rbar.std(ddof=1)), "sd_L": float(Lbar.std(ddof=1)),
                   "sd_E_at_template": float(_interp_rows(xsB, fyB, np.full(B_sim, l_t)).std(ddof=1)),
                   "template_point": {"L": l_t, "R_abc": boot.retention(T, retention)[0]}}
    se_proj = max(v["se"] for v in info.values())
    dmin = delta_min(se_proj)
    # An approximation on the side: the per-session pass rule needs (L_edit - L_M) LB > -10 at `level`. With the A/A flip rate
    # of the new task as a stand-in for the edit-vs-M discordance and one unit per layout, SE ~ sqrt(d_new / n_new);
    # a session whose true learning difference is 0 then fails that condition with probability Phi(z - 0.10 / SE),
    # and at most one of K passing (a NO-GO) follows even for a large true dR*.
    n_new = table.n_paired(s_arm, "new")
    se_sess = math.sqrt(d["new"][0] / n_new) if n_new else float("nan")
    p_fail = float(sps.norm.cdf(z + LEARN_GUARD / se_sess)) if se_sess > 0 else 0.0
    session_guard = {"n_new": n_new, "d_new": d["new"][0], "se_learn_vs_m": se_sess, "p_fail_at_0": p_fail,
                     "p_at_most_one_of_K_pass": float(sps.binom.cdf(1, K, 1 - p_fail)),
                     "note": "approximate: A/A flip rate stands in for the edit-M discordance, clustering ignored"}
    for T, v in info.items():
        v["hits"] = {}
        for delta in deltas:
            D, learn = sims[T, delta][:2]
            lo, hi = D - z * se_proj, D + z * se_proj
            llo, lhi = learn - z * v["se_learn"], learn + z * v["se_learn"]
            nogo = (hi < dmin) | (lhi < LEARN_GUARD)
            go = ~nogo & (lo > 0) & (D >= dmin) & (llo > LEARN_GUARD)
            v["hits"][delta] = {"GO": float(go.mean()), "NO_GO": float(nogo.mean()), "GREY": float((~go & ~nogo).mean()),
                                "mean_dR": float(D.mean())}
    return {"name": name, "B_sim": B_sim, "K": K, "method": method, "level": _lv(level), "retention": list(retention),
            "aa": {"arms": [s_arm, aa_arm], "d": {t: {"rate": v[0], "pairs": v[1]} for t, v in d.items()}},
            "envelope": {"arms": env, "slope_left_of_S": slope}, "templates": info, "se_proj": se_proj,
            "se_proj_template": max(info, key=lambda k: info[k]["se"]), "delta_min": dmin,
            "session_learn_guard": session_guard,
            "se_proj_reading": ("SE_proj > 7 points: above the planned range" if se_proj > 0.07 else
                                "SE_proj > 5 points: enlarge every arm" if se_proj > 0.05 else
                                "SE_proj <= 5 points: standard arms")}


# ------------------------------------------------------------------------------------------------------------- pooling


def fe_pool(points, reps, levels: Sequence[float] = LEVELS) -> Estimate:
    """Fixed-effect pooled estimate over K sessions: the equal-weight mean of the sessions' estimates; its interval
    from the joint bootstrap (evaluation noise only; inference about these K sessions). points (K,), reps (B, K)."""
    points, reps = np.asarray(points, float), np.asarray(reps, float)
    if reps.ndim != 2 or reps.shape[1] != points.size:
        raise ValueError(f"reps {reps.shape} must be (B, K) with K = {points.size}")
    return summarize(float(points.mean()), reps.mean(1), levels)


def re_summary(points, reps, levels: Sequence[float] = LEVELS) -> dict:
    """Random-effects summary over K >= 2 sessions (reported, never used by the decision).

    est = mean of the K session estimates; tau^2 = max(0, s^2 - v_w): s^2 their sample variance, v_w its expectation
    under evaluation noise alone, (tr C - 1'C1/K)/(K-1) with C the bootstrap covariance of the session estimates
    (shared episodes and the shared envelope make them correlated); SE = sqrt(tau^2/K + 1'C1/K^2), interval
    est +- t(K-1) SE. Also the naive one-sample t interval on the K estimates (SE = s/sqrt K), which ignores the shared
    noise."""
    points, reps = np.asarray(points, float), np.asarray(reps, float)
    K = points.size
    if K < 2:
        raise ValueError("a random-effects summary needs at least 2 sessions")
    R = reps[np.isfinite(reps).all(1)]
    C = np.atleast_2d(np.cov(R, rowvar=False, ddof=1))
    v_fe = float(C.sum()) / K**2
    v_w = float(np.trace(C) - C.sum() / K) / (K - 1)
    s2 = float(points.var(ddof=1))
    tau2 = max(0.0, s2 - v_w)
    est, se, se_naive, df = float(points.mean()), math.sqrt(tau2 / K + v_fe), math.sqrt(s2 / K), K - 1
    out = {"est": est, "K": K, "df": df, "tau": math.sqrt(tau2), "sd_between_estimates": math.sqrt(s2),
           "se": se, "se_fixed": math.sqrt(v_fe), "se_naive": se_naive}
    for lv in levels:
        tq = float(sps.t.ppf(0.5 + _lv(lv) / 2, df))
        out[_lv_key(lv)] = [est - tq * se, est + tq * se]
        out[_lv_key(lv) + "_naive"] = [est - tq * se_naive, est + tq * se_naive]
    return out


def pool_sessions(boot: JointBoot, *, edits: Sequence[str], envelope_arms: Sequence[str],
                  retention: Sequence[str] = R_ABC, method: str = ENVELOPE_DEFAULT, levels: Sequence[float] = LEVELS,
                  include_ref: bool = True) -> dict:
    """dR* of K sessions' edits (one joint bootstrap): per session, fixed-effect pooled, random-effects summary."""
    ds = delta_stars(boot, envelope_arms=envelope_arms, edits=edits, retention=retention, method=method,
                     include_ref=include_ref)
    pts = np.array([ds["edits"][e]["dR"][0] for e in edits])
    reps = np.column_stack([ds["edits"][e]["dR"][1] for e in edits])
    return {"per_session": {e: summarize(pts[i], reps[:, i], levels) for i, e in enumerate(edits)},
            "fixed": fe_pool(pts, reps, levels),
            "random": re_summary(pts, reps, levels) if len(edits) >= 2 else None}


# ------------------------------------------------------------------------------------------------------- session decision


@dataclass(frozen=True)
class Session:
    """One editing session: its edit, its own matched random edit M and (optional) nearest-operator projection P."""

    name: str
    edit: str
    m: str
    p: str | None = None


@dataclass(frozen=True)
class Interval:
    est: float
    lo: float
    hi: float
    level: float = DECISION_LEVEL

    @classmethod
    def of(cls, e: Estimate, level: float = DECISION_LEVEL) -> "Interval":
        lo, hi = e.interval(level)
        return cls(e.est, lo, hi, level)


@dataclass(frozen=True)
class SessionStats:
    """What the per-session pass rule needs: dR* point estimate; vs its own M, the retention (R_abc) and learning
    differences with intervals at the decision level."""

    name: str
    dr_star: float
    ret_vs_m: Interval
    learn_vs_m: Interval


@dataclass(frozen=True, eq=False)
class Verdict:
    verdict: str  # GO | NO_GO | GREY | NOT_PROVEN | PENDING_AUDIT
    look: int
    k: int
    level: float
    se_proj: float
    delta_min: float
    nogo: tuple
    go: tuple
    sessions: tuple
    passes: int
    passes_needed: int
    reasons: tuple
    next_step: str

    def to_dict(self) -> dict:
        d = {f.name: getattr(self, f.name) for f in dataclasses.fields(self)}
        d["verdict_text"] = VERDICTS[self.verdict]
        return to_jsonable(d)


def delta_min(se_proj: float) -> float:
    """SESOI: Delta_min = max(+10, 2.8 x SE_proj) (fractions)."""
    if not 0 <= se_proj < 1:
        raise ValueError(f"se_proj = {se_proj}: give a fraction (0.04 = 4 points)")
    return max(DELTA_MIN_FLOOR, SESOI_SE_MULT * se_proj)


def passes_needed(k: int) -> int:
    """At least 2/3 of K sessions: ceil(2K/3)."""
    return (2 * k + 2) // 3


def decide_sessions(*, pooled_dr_star: Interval, pooled_learn_vs_s: Interval, sessions: Sequence[SessionStats],
                  se_proj: float, look: int, audit_clean: bool | None, strict_pooled_lb: float | None = None,
                  level: float = DECISION_LEVEL, check_k: bool = True) -> Verdict:
    """The decision rule over K editing sessions.

    Delta_min = max(+10, 2.8 SE_proj). Look 1 has K = 3 sessions, look 2 (after a grey look 1) K = 4; every interval
    is the two-sided `level` (97.5%) interval. pooled_* are fixed-effect pooled over the K sessions:
    pooled_dr_star the mean dR*, pooled_learn_vs_s the mean of (L_edit - L_S).
      A session passes:  dR* point >= Delta_min, and vs its own M: retention diff LB > 0 and learning diff LB > -10.
      NO-GO (checked first; wins over GO), any of:  pooled dR* UB < Delta_min;  pooled learning diff UB < -10;
                                                    at most 1 session passes.
      GO, all of:  pooled dR* LB > 0 and point >= Delta_min;  pooled learning diff LB > -10;
                   at least 2/3 of the sessions pass;  audit clean.
      Otherwise GREY: run the spare session and decide again with 4 sessions; a grey look 2 is NOT_PROVEN (stop).
    audit_clean (bit-exact rebuild, tier audit, isolation logs, strict criterion, blind video review): None while
    not done yet; when every statistical GO condition holds the verdict is then PENDING_AUDIT; False makes it GREY.
    strict_pooled_lb (optional): pooled dR* lower bound under the strict success criterion; <= 0 turns a GO
    into GREY."""
    if look not in (1, 2):
        raise ValueError("look must be 1 (3 sessions) or 2 (4 sessions)")
    k = len(sessions)
    if check_k and k != (3 if look == 1 else 4):
        raise ValueError(f"look {look} has {3 if look == 1 else 4} sessions, got {k} (check_k=False to override)")
    if k < 2:
        raise ValueError("need at least 2 sessions")
    if len({s.name for s in sessions}) != k:
        raise ValueError("session names must be distinct")
    lvl = _lv(level)
    for what, iv in [("pooled dR*", pooled_dr_star), ("pooled learning diff", pooled_learn_vs_s),
                     *[(f"{s.name} {n}", getattr(s, n)) for s in sessions for n in ("ret_vs_m", "learn_vs_m")]]:
        if _lv(iv.level) != lvl:
            raise ValueError(f"{what}: interval level {iv.level} differs from the decision level {level}")
        if not iv.lo <= iv.hi or not all(map(math.isfinite, (iv.est, iv.lo, iv.hi))):
            raise ValueError(f"{what}: bad interval {iv}")
    dmin = delta_min(se_proj)
    rows = []
    for s in sessions:
        c = {"dr_star_ge_delta_min": s.dr_star >= dmin, "ret_vs_m_lb_gt_0": s.ret_vs_m.lo > 0,
             "learn_vs_m_lb_gt_guard": s.learn_vs_m.lo > LEARN_GUARD}
        rows.append({"session": s.name, "dr_star": s.dr_star, "ret_vs_m": [s.ret_vs_m.est, s.ret_vs_m.lo, s.ret_vs_m.hi],
                     "learn_vs_m": [s.learn_vs_m.est, s.learn_vs_m.lo, s.learn_vs_m.hi], **c, "pass": all(c.values())})
    passes, need = sum(r["pass"] for r in rows), passes_needed(k)
    dr, ln = pooled_dr_star, pooled_learn_vs_s
    nogo = (
        {"rule": "pooled dR* UB < Delta_min", "value": dr.hi, "threshold": dmin, "triggered": dr.hi < dmin},
        {"rule": "pooled learning diff (edit - S) UB < -0.10", "value": ln.hi, "threshold": LEARN_GUARD,
         "triggered": ln.hi < LEARN_GUARD},
        {"rule": "at most 1 session passes", "value": passes, "threshold": 1, "triggered": passes <= 1},
    )
    go = (
        {"rule": "pooled dR* LB > 0", "value": dr.lo, "threshold": 0.0, "met": dr.lo > 0},
        {"rule": "pooled dR* point >= Delta_min", "value": dr.est, "threshold": dmin, "met": dr.est >= dmin},
        {"rule": "pooled learning diff (edit - S) LB > -0.10", "value": ln.lo, "threshold": LEARN_GUARD,
         "met": ln.lo > LEARN_GUARD},
        {"rule": f"at least 2/3 of sessions pass (>= {need} of {k})", "value": passes, "threshold": need,
         "met": passes >= need},
        {"rule": "audit clean", "value": audit_clean, "threshold": True, "met": audit_clean is True},
    )
    reasons = [f"NO-GO: {c['rule']} ({c['value']:.4g} vs {c['threshold']:.4g})" for c in nogo if c["triggered"]]
    stat_go = all(c["met"] for c in go[:4])
    if reasons:
        verdict = "NO_GO"
    elif stat_go and strict_pooled_lb is not None and strict_pooled_lb <= 0:
        verdict = "GREY"
        reasons.append(f"GO downgraded to GREY: strict-criterion pooled dR* LB {strict_pooled_lb:.4g} <= 0")
    elif stat_go and audit_clean is True:
        verdict = "GO"
    elif stat_go and audit_clean is None:
        verdict = "PENDING_AUDIT"
        reasons.append("every statistical GO condition holds; the audit is not confirmed yet")
    else:
        verdict = "GREY"
        reasons += [f"GO condition not met: {c['rule']} ({c['value']})" for c in go if not c["met"]]
    if stat_go and verdict == "GO" and strict_pooled_lb is None:
        reasons.append("note: strict-criterion sensitivity not supplied")
    if verdict == "GREY" and look == 2:
        verdict = "NOT_PROVEN"
    next_step = {
        "GO": "proceed",
        "NO_GO": "stop this line of edits; the comparisons with the operator, M and P arms decide the wording",
        "GREY": "run the spare session and decide again with 4 sessions by the same rule (look 2)",
        "NOT_PROVEN": "stop; report 'not proven within this budget'; no further sessions",
        "PENDING_AUDIT": "finish the audit: GO if it is clean, GREY if not",
    }[verdict]
    return Verdict(verdict, look, k, level, se_proj, dmin, nogo, go, tuple(rows), passes, need, tuple(reasons),
                   next_step)


def _check_sessions(sessions: Sequence[Session], envelope_arms: Sequence[str]) -> None:
    edits = [s.edit for s in sessions]
    if len(set(edits)) != len(edits) or len({s.name for s in sessions}) != len(sessions):
        raise ValueError("sessions need distinct names and distinct edit arms")
    for s in sessions:
        if s.m in edits or s.m == s.edit:
            raise ValueError(f"session {s.name}: M arm {s.m} is an edit arm")
    clash = sorted(set(edits) & set(envelope_arms))
    if clash:
        raise ValueError(f"{clash}: an edit cannot be one of the envelope's frozen arms")


def session_numbers(boot: JointBoot, *, sessions: Sequence[Session], s_arm: str, envelope_arms: Sequence[str],
                   retention: Sequence[str] = R_ABC, method: str = ENVELOPE_DEFAULT, levels: Sequence[float] = LEVELS,
                   include_ref: bool = True) -> dict:
    """Every number of the session decision from one joint bootstrap: per session dR*, dL*, L and R, learning
    difference vs S, retention and learning differences vs its M (and its P when given); fixed-effect pooled
    versions (equal-weight means over sessions); random-effects summaries of dR* and of the learning difference."""
    _check_sessions(sessions, envelope_arms)
    ds = delta_stars(boot, envelope_arms=envelope_arms, edits=[s.edit for s in sessions], retention=retention,
                     method=method, include_ref=include_ref)
    ls = boot.learning(s_arm)
    per, cols = [], {}
    for s in sessions:
        e = ds["edits"][s.edit]
        (lp, lr), (rp, rr) = e["L"], e["R"]
        vals = {"dR": e["dR"], "dL": e["dL"], "L": e["L"], "R": e["R"], "learn_vs_s": (lp - ls[0], lr - ls[1])}
        for tag, arm in (("m", s.m), ("p", s.p)):
            if arm is None:
                continue
            (ol, olr), (orp, orr) = boot.learning(arm), boot.retention(arm, retention)
            vals[f"ret_vs_{tag}"], vals[f"learn_vs_{tag}"] = (rp - orp, rr - orr), (lp - ol, lr - olr)
        per.append({"session": s.name, "edit": s.edit, "m": s.m, "p": s.p,
                    **{k: summarize(p, r, levels) for k, (p, r) in vals.items()}})
        for k, v in vals.items():
            cols.setdefault(k, []).append(v)
    pooled, random = {}, {}
    for k, v in cols.items():
        if len(v) != len(sessions):
            continue  # e.g. P given for some sessions only
        pts, reps = np.array([p for p, _ in v]), np.column_stack([r for _, r in v])
        pooled[k] = fe_pool(pts, reps, levels)
        if k in ("dR", "learn_vs_s", "dL") and len(sessions) >= 2:
            random[k] = re_summary(pts, reps, levels)
    return {"name": boot.name, "B": boot.B, "retention": list(retention), "method": method,
            "envelope": {"arms": ds["arms"], "points": ds["points"], "fit": ds["envelope"]},
            "sessions": per, "pooled": pooled, "random_effects": random}


def confirmatory_sequence(boot: JointBoot, *, sessions: Sequence[Session], s_arm: str, envelope_arms: Sequence[str],
                          level: float = DECISION_LEVEL, method: str = ENVELOPE_DEFAULT, include_ref: bool = True,
                          numbers_abc: dict | None = None) -> list[dict]:
    """The confirmatory sequence, fixed order; once a step is not established, the later ones are estimates only (tested=False):
      1. pooled dR* (R_abc) LB > 0, intersected with the learning guard (pooled edit - S LB > -10);
      2. pooled dR* with retention = hidden (b1, b2, c) only, envelope refitted on that retention, LB > 0;
      3. pooled dR* with retention = (a) only, LB > 0;
      4. vs P (every session needs its P): pooled retention diff (edit - P) LB > 0 and learning diff LB > -10
         (read like the M comparison)."""
    kw = dict(sessions=sessions, s_arm=s_arm, envelope_arms=envelope_arms, method=method,
              levels=(_lv(level),), include_ref=include_ref)
    n_abc = numbers_abc or session_numbers(boot, retention=R_ABC, **kw)
    n_bc = session_numbers(boot, retention=R_BC, **kw)
    n_a = session_numbers(boot, retention=R_A, **kw)

    def lb(n, k):
        return n["pooled"][k].interval(level)[0] if k in n["pooled"] else None

    steps = [
        {"step": 1, "test": "dR*(abc) LB > 0 and learning diff vs S LB > -0.10",
         "values": {"dR": n_abc["pooled"]["dR"], "learn_vs_s": n_abc["pooled"]["learn_vs_s"]},
         "holds": lb(n_abc, "dR") > 0 and lb(n_abc, "learn_vs_s") > LEARN_GUARD},
        {"step": 2, "test": "dR*(hidden b1, b2, c) LB > 0", "values": {"dR": n_bc["pooled"]["dR"]},
         "holds": lb(n_bc, "dR") > 0},
        {"step": 3, "test": "dR*(a) LB > 0", "values": {"dR": n_a["pooled"]["dR"]}, "holds": lb(n_a, "dR") > 0},
    ]
    if "ret_vs_p" in n_abc["pooled"]:
        steps.append({"step": 4, "test": "vs P: retention diff LB > 0 and learning diff LB > -0.10",
                      "values": {"ret_vs_p": n_abc["pooled"]["ret_vs_p"], "learn_vs_p": n_abc["pooled"]["learn_vs_p"]},
                      "holds": lb(n_abc, "ret_vs_p") > 0 and lb(n_abc, "learn_vs_p") > LEARN_GUARD})
    else:
        steps.append({"step": 4, "test": "vs P", "values": {}, "holds": None, "note": "no P arm for every session"})
    tested = True
    for s in steps:
        s["tested"] = tested and s["holds"] is not None
        s["established"] = bool(s["holds"]) if s["tested"] else None
        if s["tested"] and not s["holds"]:
            tested = False
    return steps


def analyze_sessions(boot: JointBoot, *, sessions: Sequence[Session], s_arm: str, envelope_arms: Sequence[str],
                   se_proj: float, look: int, audit_clean: bool | None, strict_boot: JointBoot | None = None,
                   level: float = DECISION_LEVEL, method: str = ENVELOPE_DEFAULT, include_ref: bool = True,
                   check_k: bool = True, confirmatory: bool = True) -> dict:
    """session_numbers + decide_sessions (+ the confirmatory sequence). strict_boot: the same comparison on the strict
    success field (EpisodeIndex(field="success_strict"), same name), for the strict-criterion downgrade."""
    levels = tuple(sorted({0.95, _lv(level)}))
    kw = dict(sessions=sessions, s_arm=s_arm, envelope_arms=envelope_arms, method=method, include_ref=include_ref)
    nums = session_numbers(boot, levels=levels, **kw)
    stats = [SessionStats(r["session"], r["dR"].est, Interval.of(r["ret_vs_m"], level), Interval.of(r["learn_vs_m"], level))
             for r in nums["sessions"]]
    strict_lb = None
    if strict_boot is not None:
        strict_lb = session_numbers(strict_boot, levels=levels, **kw)["pooled"]["dR"].interval(level)[0]
    verdict = decide_sessions(pooled_dr_star=Interval.of(nums["pooled"]["dR"], level),
                            pooled_learn_vs_s=Interval.of(nums["pooled"]["learn_vs_s"], level), sessions=stats,
                            se_proj=se_proj, look=look, audit_clean=audit_clean, strict_pooled_lb=strict_lb,
                            level=level, check_k=check_k)
    out = {"verdict": verdict, "numbers": nums, "strict_pooled_dr_lb": strict_lb}
    if confirmatory:
        out["confirmatory"] = confirmatory_sequence(boot, level=level, numbers_abc=nums, **kw)
    return out


# --------------------------------------------------------------------------------------------------- other quantities


def sample_size_rule(d_ret: float, d_new: float) -> dict:
    """Sample-size rule: n_R = max(200, ceil(d/0.035^2)) retention episodes per arm (over the R_abc tiers),
    n_L = max(300, ceil(d_L/0.029^2)) new-task episodes; d = paired S vs alpha=0.75 discordance on the held-out
    retention episodes, d_L on the new task. (1e-9 slack so that an exact integer quotient is not rounded up.)"""
    for d in (d_ret, d_new):
        if not 0 <= d <= 1:
            raise ValueError(f"discordance {d} is not in [0, 1]")
    return {"d_ret": d_ret, "d_new": d_new,
            "n_R": max(200, math.ceil(d_ret / 0.035**2 - 1e-9)), "n_L": max(300, math.ceil(d_new / 0.029**2 - 1e-9))}


def sample_sizes_from_data(index: EpisodeIndex, a: str = "S", b: str = "retain_a0.75",
                           ret_tiers: Sequence[str] = R_ABC) -> dict:
    d_ret, n_ret = index.discordance(a, b, ret_tiers)
    d_new, n_new = index.discordance(a, b, ("new",))
    return {**sample_size_rule(d_ret, d_new), "pair": [a, b], "units_ret": n_ret, "units_new": n_new}


def mcnemar(index: EpisodeIndex, a: str, b: str, task: str) -> dict:
    """Exact McNemar test of two arms on one task's paired units (binomial test of the discordant pairs)."""
    ua, ub = index.outcomes.get(a, {}).get(task, {}), index.outcomes.get(b, {}).get(task, {})
    common = [u for u in ua if u in ub]
    a_only = sum(ua[u] == 1 and ub[u] == 0 for u in common)
    b_only = sum(ua[u] == 0 and ub[u] == 1 for u in common)
    n = a_only + b_only
    p = 1.0 if n == 0 else float(sps.binomtest(a_only, n, 0.5).pvalue)
    return {"task": task, "a": a, "b": b, "pairs": len(common), "a_only": a_only, "b_only": b_only, "p": p}


def holm(ps: Sequence[float]) -> list[float]:
    """Holm's step-down adjusted p-values in input order."""
    adj, run = [1.0] * len(ps), 0.0
    for k, i in enumerate(sorted(range(len(ps)), key=lambda i: (ps[i], i))):
        run = max(run, min(1.0, ps[i] * (len(ps) - k)))
        adj[i] = run
    return adj


def guard_hidden_gap(boot: JointBoot, *, edit: str, op: str, s_arm: str, guard: Sequence[str] = R_A,
                     hidden: Sequence[str] = R_BC, levels: Sequence[float] = LEVELS) -> dict:
    """Overfitting index: rec_t = (R_arm,t - R_S,t) / (0 - R_S,t) on the guard and on the hidden tiers;
    index = (rec_guard - rec_hidden)_edit - (rec_guard - rec_hidden)_op, with its joint-bootstrap interval. Unstable
    when S barely forgets a tier (the ratio's denominator is near 0)."""
    def rec(arm, tiers):
        (ap, ar), (sp, sr) = boot.retention(arm, tiers), boot.retention(s_arm, tiers)
        with np.errstate(invalid="ignore", divide="ignore"):
            return (ap - sp) / (0 - sp), (ar - sr) / (0 - sr)

    gaps = {}
    for arm in (edit, op):
        (gp, gr), (hp, hr) = rec(arm, guard), rec(arm, hidden)
        gaps[arm] = (gp - hp, gr - hr)
    did = (gaps[edit][0] - gaps[op][0], gaps[edit][1] - gaps[op][1])
    return {"gap": {a: summarize(*g, levels) for a, g in gaps.items()}, "did": summarize(*did, levels)}


# ------------------------------------------------------------------------------------- generative model (simulation)


@dataclass(frozen=True)
class TaskModel:
    """One task of the simulation model. Unit u of cluster c, arm j succeeds iff
        sqrt(icc) eta_c + sqrt(rho - icc) z_u + sqrt(1 - rho) e_ju <= Phi^-1(p_j),   all N(0, 1),
    eta shared by the cluster's units, z by every arm on the unit (same layout or state, noise and episode seeds),
    e per arm and unit. So P(success) = p_j; two arms on one unit have latent correlation rho, two units of one
    cluster icc (any arms)."""

    task: str
    tier: str
    n_clusters: int
    per_cluster: int = 1
    rho: float = 0.6
    icc: float = 0.5

    def __post_init__(self):
        if self.tier not in TIERS:
            raise ValueError(f"tier {self.tier!r}")
        if not 0 <= self.icc <= self.rho <= 1:
            raise ValueError(f"need 0 <= icc <= rho <= 1, got icc {self.icc}, rho {self.rho}")
        if self.n_clusters < 1 or self.per_cluster < 1:
            raise ValueError("n_clusters and per_cluster must be positive")


def simulate_outcomes(model: TaskModel, probs, rng: np.random.Generator) -> np.ndarray:
    """(A, C, n) boolean outcomes of A arms with success probabilities `probs` on one task."""
    p = np.asarray(probs, float)
    if ((p < 0) | (p > 1)).any():
        raise ValueError(f"probabilities {p} outside [0, 1]")
    C, n = model.n_clusters, model.per_cluster
    shared = math.sqrt(model.icc) * rng.standard_normal((C, 1)) + math.sqrt(model.rho - model.icc) * rng.standard_normal((C, n))
    lat = shared[None] + math.sqrt(1 - model.rho) * rng.standard_normal((p.size, C, n))
    return lat <= special.ndtri(p)[:, None, None]


def simulate_table(models: Sequence[TaskModel], arms: Sequence[str], probs: Mapping[str, Sequence[float]],
                   rng: np.random.Generator) -> PairedTable:
    """A PairedTable drawn from the model; arms[0] is the reference, probs[task] are aligned with arms."""
    arms = tuple(arms)
    if len(set(arms)) != len(arms):
        raise ValueError("arm names must be distinct")
    by = {m.task: m for m in models}
    if len(by) != len(models):
        raise ValueError("one model per task")
    tasks = tuple(sorted(by))
    clusters, sums, counts = {}, {}, {}
    for t in tasks:
        m = by[t]
        if len(probs[t]) != len(arms):
            raise ValueError(f"task {t}: {len(probs[t])} probabilities for {len(arms)} arms")
        y = simulate_outcomes(m, probs[t], rng).astype(np.int8)
        sums[t] = (y - y[0]).sum(-1).astype(float)
        counts[t] = np.full(sums[t].shape, float(m.per_cluster))
        clusters[t] = tuple(f"{c:05d}" for c in range(m.n_clusters))
    return PairedTable(arms[0], arms, tasks, {m.task: m.tier for m in models}, clusters, sums, counts, {})


def bvn_cdf(h: float, k: float, rho: float) -> float:
    """P(X <= h, Y <= k) for a standard bivariate normal with correlation rho, by Owen's T function (deterministic):
    Phi2 = (Phi(h) + Phi(k))/2 - T(h, a_h) - T(k, a_k) - [hk < 0 or (hk = 0 and h + k < 0)]/2,
    a_h = (k - rho h)/(h sqrt(1 - rho^2)), a_k = (h - rho k)/(k sqrt(1 - rho^2))."""
    h, k, rho = float(h), float(k), float(rho)
    if not -1 <= rho <= 1:
        raise ValueError(f"rho {rho} is not in [-1, 1]")
    if rho >= 1 - 1e-12:
        return float(special.ndtr(min(h, k)))
    if rho <= -1 + 1e-12:
        return float(max(0.0, special.ndtr(h) + special.ndtr(k) - 1))
    if h == -math.inf or k == -math.inf:
        return 0.0
    if h == math.inf or k == math.inf:
        return float(special.ndtr(min(h, k)))
    h = h if abs(h) > 1e-12 else 1e-12  # the formula divides by h and k; the CDF is continuous there
    k = k if abs(k) > 1e-12 else 1e-12
    s = math.sqrt(1 - rho * rho)
    beta = 0.5 if h * k < 0 else 0.0
    return float(0.5 * (special.ndtr(h) + special.ndtr(k)) - special.owens_t(h, (k - rho * h) / (h * s))
                 - special.owens_t(k, (h - rho * k) / (k * s)) - beta)


def latent_discordance(p1: float, p2: float, rho: float) -> float:
    """P(outcomes differ) for two units with success probabilities p1, p2 whose latents have correlation rho:
    p1 + p2 - 2 P(both succeed)."""
    if not (0 <= p1 <= 1 and 0 <= p2 <= 1):
        raise ValueError(f"probabilities {p1}, {p2} outside [0, 1]")
    both = bvn_cdf(float(special.ndtri(p1)), float(special.ndtri(p2)), rho)
    return float(p1 + p2 - 2 * both)
