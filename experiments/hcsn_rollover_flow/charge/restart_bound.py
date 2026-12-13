"""Restart the controlled sum from the entire quiet ellipse using one priming step."""
from fractions import Fraction as Q
from pathlib import Path
import json
import sys

from charge import bound as C, return_bound as RT
from graded.refine import decimal
from implicit import finite as F, tube as T
from implicit.certify import bern
from reset import plan_bound as P


ROOT = Path(__file__).resolve().parent
OFFSET = Q("3e-12")
ITEM = Q(".05072")
BITS = 19
SEAM = Q("1e-5")
WINDOW = Q(".03")


def up(x):
    return decimal(x, places=24)


def prepare():
    # The primer uses the high-precision controlled-cell model: an effective
    # actuator perturbation and a slow residual, no separate fast-state jump.
    assert F.LOCAL == Q("1e-11") and T.NOISE == Q("5e-7")
    assert T.REST_S == Q(".0003") and T.REST_H == Q(".000055")
    assert Q("1e-12") < T.NOISE and Q("1e-13") < F.LOCAL
    F.quiet()
    q0 = T.REST_S/C.DT + C.RATIO*T.REST_H
    assert q0 < Q(".00071") and T.REST_H < C.H
    return q0


def invariant():
    # Check all unchanged table/cell constants, then rerun the inequalities
    # affected by the changed prefix size and the larger first drive.
    base, _ = C.proof()
    q0 = prepare()
    q = C.CAP+C.N*C.LOCAL+OFFSET
    assert C.N == 1024 and C.CAP == Q(".05") and q0 < q
    peak = C.DT*q
    fast = peak+C.BETA*C.H
    assert fast < Q(".02917") < WINDOW
    local = C.pieces(WINDOW)
    kmax = max(max(map(abs, bern(k))) for k, _, _, _ in local)
    rmax = max(abs(v-T.R0) for _, r, _, _ in local for v in bern(r))
    drlo = min(min(bern(dr)) for _, _, _, dr in local)
    drhi = max(max(bern(dr)) for _, _, _, dr in local)
    assert drhi < 0 and 1+C.B-C.B*C.BETA*drlo < 2
    high = T.field(-peak+C.BETA*C.H)[1]-T.R0
    low = T.field(peak-C.BETA*C.H)[1]-T.R0
    assert 0 < high < Q(".017164") and 0 > low > Q("-.01534")
    assert C.B*min(C.H-high, C.H+low) > (1+C.B)*C.SLOW/2
    pmin = min(1+C.A*min(bern(dc))+C.MU*min(bern(dr)) for _, _, dc, dr in local)
    assert pmin > Q(".9419") and fast+C.A*C.RAW/C.SLOPE_MIN+C.SENSOR < WINDOW
    sensitivity = (1-C.K*C.MU*drlo)/pmin
    assert sensitivity < Q("1.065")
    obs = C.observer(local, fast, peak, sensitivity)
    assert obs["actuator"] == str(Q("1e-12")) and obs["slow_update"] == str(Q("1e-13"))
    assert obs["arithmetic"] == str(Q("1e-13")) and C.SENSOR == Q("1e-13")
    eh = Q(obs["slow_estimate"])  # outward upper enclosure
    q_math, subtract = Q("1e-13"), Q("1e-12")
    q_error = C.SENSOR/C.DT + C.RATIO*eh + q_math
    assert q_error < Q("2e-12") and q_error+subtract < OFFSET
    first = C.CAP+q0+q_error+subtract
    assert first < ITEM
    main = (ITEM+WINDOW*kmax+(1+C.K)*(rmax+C.H)/(1+C.B)
            +max(C.RAW, C.LOCAL+C.RATIO*C.SLOW))
    assert main < Q(".136")
    terminal = C.RATIO*C.H+(peak+C.BETA*C.H/2)*kmax+(rmax+C.H)/(1+C.B)+C.RAW
    end_s = peak+C.DT*C.RAW/C.SLOPE_MIN
    assert terminal < Q(".096") and end_s+C.SENSOR < C.SINGLE
    assert peak+C.BETA*C.H/2+C.A*C.RAW/C.SLOPE_MIN < Q(".04")
    last_r = max(abs(v-T.R0) for _, r, _, _ in C.pieces(Q(".04")) for v in bern(r))
    end_g = C.H+C.EPS*(last_r+C.H)/(1+C.B)+C.SLOW
    assert end_s < Q(".023") and end_g < Q(".021")
    out = dict(table=base["table"], observer=obs, primer_charge=up(q0),
               charge_arithmetic=str(q_math), estimate_error=up(q_error),
               subtraction_error=str(subtract), prefix_extra=str(OFFSET),
               first_abs_input=up(first), prefix_charge=up(q), fast=up(fast),
               slow_offset=str(C.H), high_r=up(high), abs_low_r=up(-low),
               main_drive=up(main), tail_drive=up(terminal), tail_s=up(end_s),
               tail_abs_g=up(end_g))
    return out


def data():
    assert C.SINGLE == Q(".025") and C.RATE == 2**27 and C.ERR == Q(1, 2**23)
    delta = C.error("single", BITS, None)+OFFSET
    assert delta == (C.N*C.LOCAL+C.DECODE+OFFSET+C.RAW/C.SLOPE_MIN
                     +(C.SENSOR+C.SINGLE/(2**BITS-1))/C.DT)
    rows = json.loads((ROOT.parent/"onset"/"margin.json").read_text())
    result = []
    for row in rows:
        x, w = row["x_units"], row["w_units"]
        assert 0 < 2*x*w < 2**63 and Q(x, C.RATE)+C.ERR <= 5
        scale = Q(*row["scale_ratio"])*Q(50, 17)
        amin, amax = scale-C.SCALE_ERR, scale+C.SCALE_ERR
        assert amin > 0 and 5*amax*(Q(w, C.RATE)+C.ERR) < C.CAP
        gap = Q(row["grid_margin"], C.RATE**2)-2*((x+w)*C.ERR/C.RATE+C.ERR**2)
        remain = gap-2*delta/amin
        assert remain > Q(".00002874") > SEAM
        result.append(dict(task=row["task"], rows=row["rows"],
                           score_error=up(delta/amin), gap_lower=decimal(gap, True),
                           remaining_gap=decimal(remain, True)))
    assert [(r["task"], r["rows"]) for r in result] == [
        ("av", 540), ("har", 2947), ("digits", 360)]
    return dict(bits=BITS, charge_error=up(delta), seam=str(SEAM), tasks=result)


def closure(out, full):
    # Recompute the large rectangle return, including observation budgets.
    common, eta, es = RT.shared()
    mode, = (m for m in RT.MODES if m.n == 13)
    quiet = RT.certify(mode, eta, es)
    assert Q(out["tail_s"]) < mode.s and Q(out["tail_abs_g"]) < mode.g
    assert Q(out["observer"]["slow_estimate"]) < RT.OBS
    assert Q(quiet["quiet_norm"]) < T.REST_S
    assert Q(common["observer_upper"]) < RT.OBS and Q(quiet["peak_drive"]) < Q(".53")
    assert Q("-.52") <= -Q(".5")-T.WRITE_ERROR <= -Q(".5")+T.WRITE_ERROR <= Q("-.48")
    assert T.WRITE_ERROR < T.NOISE
    # Stored launch and 67-step results are separate theorems. --full
    # rederives the complete 20-strip return and all 3,144 phase enclosures.
    phase = json.loads((ROOT.parent/"implicit"/"finite.json").read_text())
    reset = json.loads((ROOT.parent/"reset"/"plan_bound.json").read_text())
    if full:
        assert F.run() == phase
        assert P.check() == reset
    assert phase["source"] == F.identify()
    assert len(phase["steps"]) == 20 and set(phase["steps"]) == {150, 151}
    assert reset["horizon"] == 67 and reset["initial_boxes"] == 3144
    assert P.finish() == reset["track"]
    assert Q(str(reset["track"]["norm_upper"])) < T.REST_S
    # A local fast pair and the last recorded drive suffice for reset. Include
    # both additive coordinate errors when recovering h after an arbitrary hold.
    slope = max(abs(r+(1-T.B)*c) for _, _, dc, dr in T.POLY
                for c, r in zip(bern(dc), bern(dr)))
    gain = (1-T.B)/C.DT
    assert slope < Q("1.29") < 2*gain
    slow_error = (2*gain*P.DS+(1-T.B)*P.DU
                  +(1+gain+slope/2)*F.LOCAL+Q("1e-9"))
    assert slow_error < P.DH
    ticks = 1+C.N+1+mode.n+reset["horizon"]
    assert ticks == 1106
    return dict(return_ticks=mode.n, return_norm=quiet["quiet_norm"],
                reset_ticks=reset["horizon"], reset_norm=reset["track"]["norm_upper"],
                reset_observer_error=up(slow_error), ticks_excluding_memory=ticks,
                ticks_with_139_tick_memory=ticks+139)


def verify(full=False):
    out = invariant()
    return dict(restart=out, quantized=data(), cycle=closure(out, full))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable the rational inequalities")
    values = verify("--full" in sys.argv)
    file = Path(__file__).with_suffix(".json")
    if "--write" in sys.argv:
        file.write_text(json.dumps(values, indent=2)+"\n")
    assert values == json.loads(file.read_text())
    print(json.dumps(values, indent=2))
