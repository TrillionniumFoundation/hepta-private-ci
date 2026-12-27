"""Rational invariant-set and endpoint readout checks for one controlled HX slot."""
import json
from fractions import Fraction as Q
from pathlib import Path
import sys

from graded.refine import decimal
from implicit import tube as T
from implicit.certify import bern, grid
from onset.margin import RATE, ERR


ROOT = Path(__file__).resolve().parent
N = 1024
A, B, MU = T.A, T.B, T.MU
DT, EPS = 2*A, 2*B
K = Q(".01")
RATIO = K/EPS
BETA = RATIO*DT
CAP = Q(".05")
H = Q(".02")
LOCAL = Q("1e-11")       # TOTAL error per effective charge increment
SLOW = Q("1e-11")        # independently check the slow-state residual
RAW = Q("9.3e-12")       # raw drive if the update is otherwise exact
SENSOR = Q("1e-13")      # absolute log-quote error before quantization
DECODE = Q("1e-11")      # remaining endpoint arithmetic in charge units
SCALE_ERR = Q("1e-15")
SLOPE_MIN = Q(".895")
PAIR = Q(".125")
SMALL_PAIR = Q(".05")
SINGLE = Q(".025")
PAIR_LIP = (1+2*RATIO*(1+B))/DT


def pieces(radius):
    return [row for i, row in enumerate(T.POLY)
            if grid(i) <= radius and -radius <= grid(i+1)]


def observer(local, s, peak, sensitivity):
    """Sufficient physical budgets using only two local s readings and last command."""
    dc = max(abs(v) for _, _, p, _ in local for v in bern(p))
    dr = max(abs(v) for _, _, _, p in local for v in bern(p))
    bias = Q("1e-12")       # actual actuator minus recorded command
    steer = Q("1e-12")      # recorded command minus controller(estimated state)
    slow = Q("1e-13")       # additive slow update residual
    numerical = Q("1e-13")  # aggregate observer arithmetic
    # Re-estimate h_next afresh from the two fast reads, without using h_hat.
    err = (dr+(1-B)*dc)*SENSOR + (1-B)*(2*SENSOR/DT+bias) + slow + numerical
    assert err < Q("2e-12")
    shift = SENSOR + K*MU*err
    assert s+shift < Q(".03")
    command = (dc+(1+K)*dr/(1+B))*shift+(1+K)*err/(1+B)
    main = command+steer+bias
    assert main < RAW and sensitivity*main+RATIO*slow < LOCAL
    tail_shift = SENSOR+BETA*err/2
    assert peak+BETA*H/2+tail_shift < Q(".03")
    terminal = (RATIO+1/(1+B))*err+(dc+dr/(1+B))*tail_shift+steer+bias
    assert terminal < RAW
    return dict(actuator=str(bias), controller=str(steer), slow_update=str(slow),
                arithmetic=str(numerical), slow_estimate=decimal(err, places=24),
                main_drive_error=decimal(main, places=24),
                terminal_drive_error=decimal(terminal, places=24))


def proof():
    digest = T.certificate()["sha256"]
    T.smooth()
    assert DT == Q(".45") and EPS == Q(".0135") and BETA == Q(1, 3)
    assert MU == A/(1+B) and RATE == 2**27 and ERR == Q(32, 2*RATE)
    assert min(1-MU*K*max(bern(dr)) for _, _, _, dr in T.POLY) > Q(".99")
    q = CAP + N*LOCAL
    peak = DT*q
    s = peak+BETA*H
    window = Q(".03")
    local = pieces(window)
    kmax = max(max(map(abs, bern(k))) for k, _, _, _ in local)
    rmax = max(abs(r-T.R0) for _, risk, _, _ in local for r in bern(risk))
    rlo = min(min(bern(dr)) for _, _, _, dr in local)
    rhi = max(max(bern(dr)) for _, _, _, dr in local)
    assert s < Q(".02917") < window
    assert rhi < 0 and 1+B-B*BETA*rlo < 2
    # t in [-peak,peak], G in [-H,H]. Monotone scalar equation, then
    # g_next = 2 G - g is increasing in g, decreasing in t.
    high_r = T.field(-peak+BETA*H)[1]-T.R0
    low_r = T.field(peak-BETA*H)[1]-T.R0
    drift = (1+B)*SLOW/2
    assert B*(H-high_r) > drift and B*(H+low_r) > drift
    assert 0 < high_r < Q(".017164") and 0 > low_r > Q("-.01534")
    # Recover the actual fast-equation drive even in the effective-error model.
    control = CAP+window*kmax+(1+K)*(rmax+H)/(1+B)+max(RAW, LOCAL+RATIO*SLOW)
    assert control < Q(".14")
    # A raw actuator error shifts the true implicit midpoint. Its effect on
    # the charge includes the concomitant slow-state change.
    dmin = min(1+A*min(bern(dc))+MU*min(bern(dr)) for _, _, dc, dr in local)
    assert dmin > Q(".9419") and s+A*RAW/SLOPE_MIN < window
    sensitivity = (1-K*MU*rlo)/dmin
    assert sensitivity < Q("1.065") and sensitivity*RAW < LOCAL
    assert sensitivity*Q("8e-12")+RATIO*Q("1e-12") < LOCAL
    # Terminal step with nominal zero drive, secant of the physical P.
    tail_m = (s+MU*H+A*RAW)/SLOPE_MIN
    tail_s = (2/SLOPE_MIN-1)*s+2*(MU*H+A*RAW)/SLOPE_MIN
    assert tail_m < Q(".038") and tail_s < Q(".046")
    assert max(tail_s, s)+SENSOR < SMALL_PAIR < PAIR
    # Optional local feedback: u chosen to enforce s' = DT*Q.
    terminal = RATIO*H+(peak+BETA*H/2)*kmax+(rmax+H)/(1+B)+RAW
    end_s = peak+DT*RAW/SLOPE_MIN
    assert terminal < Q(".1") and end_s+SENSOR < SINGLE
    # Endpoint slow state is not needed. Check it too, using a broader strip.
    assert max(tail_m, s+A*RAW/SLOPE_MIN) < Q(".04")
    last_r = max(abs(r-T.R0) for _, risk, _, _ in pieces(Q(".04")) for r in bern(risk))
    end_g = H+EPS*(last_r+H)/(1+B)+SLOW
    assert end_g < Q(".021")
    # On every possible pair of decoded log readings, the partials have
    # opposite signs. Their absolute sum is exactly PAIR_LIP.
    coeffs = [1/DT+RATIO*((1+B)/DT-(r+(1+B)*c)/2)
              for _, _, dc, dr in pieces(PAIR) for r, c in zip(bern(dr), bern(dc))]
    lo, hi = min(coeffs), max(coeffs)
    assert 0 < lo <= hi < PAIR_LIP
    return dict(table=digest, effective_error=str(LOCAL), slow_residual=str(SLOW),
                observer=observer(local, s, peak, sensitivity),
                raw_drive=str(RAW), log_read_error=str(SENSOR), decoding_error=str(DECODE),
                scale_radius=str(SCALE_ERR), charge=decimal(q), slow_offset=str(H),
                fast=decimal(s), high_r=decimal(high_r), abs_low_r=decimal(-low_r),
                main_drive=decimal(control), raw_sensitivity=decimal(sensitivity),
                zero_tail_fast=decimal(tail_s), zero_tail_mid=decimal(tail_m),
                controlled_tail_drive=decimal(terminal), controlled_tail_fast=decimal(end_s),
                tail_slow_offset=decimal(end_g), pair_lipschitz=decimal(PAIR_LIP),
                pair_first_lower=decimal(lo, True), pair_first_upper=decimal(hi)), (lo, hi)


def sensor(width, bits):
    assert bits >= 1
    return width/(2**bits-1)+SENSOR


def error(mode, bits, interval, second=None):
    """Absolute error in Q units, before the final division by alpha."""
    base = N*LOCAL+DECODE
    if mode == "single":
        return base + RAW/SLOPE_MIN + sensor(SINGLE, bits)/DT
    assert mode in ("pair", "narrow_pair")
    width = PAIR if mode == "pair" else SMALL_PAIR
    e = sensor(width, bits)
    f = sensor(width, second if second is not None else bits)
    read = max(a*e+(PAIR_LIP-a)*f for a in interval)
    return base + RATIO*(1+B)*RAW + read


def first_pass(mode, gap, scale, interval):
    q = gap*scale/2
    bits = next(b for b in range(1, 65) if error(mode, b, interval) < q)
    value = error(mode, bits, interval)
    assert error(mode, bits-1, interval) >= q
    result = dict(bits_each=bits, total=bits*(1 if mode == "single" else 2),
                  charge_error=decimal(value, places=24),
                  score_error=decimal(value/scale),
                  remaining_gap=decimal(gap-2*value/scale, True))
    if mode != "single":
        # Minimum total under this same bound, allowing unequal widths.
        for count in range(2, 2*bits+1):
            a = min(range(1, count),
                    key=lambda i: error(mode, i, interval, count-i))
            best = error(mode, a, interval, count-a)
            if best < q:
                result["split"] = [a, count-a]
                result["split_score_error"] = decimal(best/scale)
                break
        assert "split" in result
    return result


def data_bound(row, interval):
    x, w = row["x_units"], row["w_units"]
    assert 0 < 2*x*w < 2**63
    nominal = Q(*row["scale_ratio"])*Q(50, 17)
    low, high = nominal-SCALE_ERR, nominal+SCALE_ERR
    assert low > 0 and Q(x, RATE)+ERR <= 5
    strength = high*5*(Q(w, RATE)+ERR)
    assert strength < CAP
    gap = Q(row["grid_margin"], RATE**2)-2*((x+w)*ERR/RATE+ERR**2)
    assert gap > 0
    item = dict(task=row["task"], rows=row["rows"], scale_nominal=str(nominal),
                strength=decimal(strength), margin_lower=decimal(gap, True),
                allowed_charge_error=decimal(gap*low/2, True, 24))
    for mode in ("pair", "narrow_pair", "single"):
        item[mode] = first_pass(mode, gap, low, interval)
    return item


def verify():
    assert __debug__
    invariant, interval = proof()
    rows = json.loads((ROOT.parent/"onset"/"margin.json").read_text())
    records = [data_bound(row, interval) for row in rows]
    assert [(r["task"], r["rows"]) for r in records] == [
        ("av", 540), ("har", 2947), ("digits", 360)]
    assert [r["pair"]["bits_each"] for r in records] == [23, 20, 18]
    assert [r["single"]["bits_each"] for r in records] == [19, 17, 14]
    return dict(invariant=invariant, rows=records)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run Python without -O to enable rational checks")
    result = verify()
    path = ROOT/"bound.json"
    if "--write" in sys.argv:
        path.write_text(json.dumps(result, indent=2)+"\n")
    assert json.loads(path.read_text()) == result
    print(json.dumps(result, indent=2))
