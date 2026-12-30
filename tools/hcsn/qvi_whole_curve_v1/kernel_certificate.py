"""Exact rational primitive bounds; never evaluate a model, exp, or square root."""
from __future__ import annotations
from dataclasses import dataclass
from fractions import Fraction as F
import math
import struct

NATIVE_SHA = "dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28"


def exact_hex(value):
    number = float.fromhex(value)
    if not math.isfinite(number):
        raise ValueError("nonfinite frozen field")
    return F.from_float(number)


@dataclass(frozen=True)
class Kernel:
    kind: str
    low: F
    span: F
    relax: F
    dt: F
    spacing: F
    diffusion: F
    mu: F
    reset: F
    length: F
    call: tuple
    risk: tuple

    @property
    def boundary_abs(self):
        return max(abs(self.low), abs(self.low + self.span))

    @property
    def normalization_slope(self):
        return 2 / self.span

    @property
    def relax_fraction(self):
        return self.dt * self.relax

    @property
    def transition_v(self):
        return self.dt / self.spacing

    @property
    def event_coefficient(self):
        return self.dt * 2 * self.diffusion / self.spacing ** 2

    @property
    def deposit_first(self):
        return F(3, 2) / self.spacing

    @property
    def deposit_second(self):
        return 4 / self.spacing ** 2

    def validate(self):
        if not (self.span > 0 and self.relax > 0 and self.dt > 0
                and self.spacing > 0 and self.diffusion > 0 and self.length > 0):
            raise ValueError("invalid physical constants")
        if not 0 < self.relax_fraction < 1:
            raise ValueError("boundary update is not a strict convex combination")
        gap_lo = self.reset - self.low - self.span
        gap_hi = self.reset - self.low
        if not (2 * self.spacing < gap_lo <= gap_hi < self.length - 2 * self.spacing):
            raise ValueError("full B3 four-slot support not certified")
        # The actual 40-slot grid, not just a positive physical length.
        if not (2 * self.spacing < gap_lo and gap_hi < F(38) * self.spacing):
            raise ValueError("B3 support may leave the 40-coordinate vector")
        vmax = self.relax * self.span
        base = self.diffusion / self.spacing ** 2
        right_min = base + (self.mu - vmax) / (2 * self.spacing)
        right_max = base + (self.mu + vmax) / (2 * self.spacing)
        left_min = base - (self.mu + vmax) / (2 * self.spacing)
        left_max = base - (self.mu - vmax) / (2 * self.spacing)
        kill = 2 * base
        stays = [1 - self.dt * 2 * base,
                 1 - self.dt * (kill + right_max),
                 1 - self.dt * (kill + left_max)]
        if min(right_min, left_min, *stays) <= 0:
            raise ValueError("whole-range transition positivity not certified")
        if any(c < 0 for c in self.call + self.risk):
            raise ValueError("negative derivative upper bound")
        return self


def intended_rational_spec():
    """Analytic real specification only; not a floating/libm error certificate."""
    return Kernel(
        kind="INTENDED_RATIONAL_NATIVE_REAL_SPEC",
        low=F(-9, 20), span=F(2, 5), relax=F(3, 2), dt=F(1, 80),
        spacing=F(1, 20), diffusion=F(1, 32), mu=F(-1, 2),
        reset=F(1, 5), length=F(2),
        call=(F(1), F(15, 14), F(15, 14)),
        risk=(F(1), F(21, 2), F(252)),
    ).validate()


def pinned_field_real_lift(data, header_bytes):
    """The caller must supply Root-collected, externally pinned native fields.
    This verifies rational inequalities, not the provenance of a self-written
    snapshot. Floating execution accuracy remains a separate certificate.
    """
    if data["schema"] != "hepta.qvi.native-frozen-fields.v1":
        raise ValueError("wrong frozen-field schema")
    if data["native_forward_sha256"] != NATIVE_SHA:
        raise ValueError("wrong native forward identity")
    names = ["mu", "sigma", "rate", "q", "reset", "tau", "low", "high",
             "relax", "length", "spacing"]
    raw = data["physical_f64_hex"]
    packed = b"".join(struct.pack("<d", float.fromhex(raw[name])) for name in names)
    if packed != header_bytes or len(header_bytes) != 88:
        raise ValueError("snapshot physical constants do not match frozen model bytes")
    p = {name: exact_hex(raw[name]) for name in names}
    span, dt = exact_hex(data["span_f64_hex"]), exact_hex(data["dt_f64_hex"])
    if dt * 8 != p["tau"]:
        raise ValueError("snapshot dt does not match the eight-age source formula")
    if float(span) != float(p["high"]) - float(p["low"]):
        raise ValueError("snapshot span does not match native constant subtraction")
    if p["low"] + span > p["high"] + F.from_float(2e-14):
        raise ValueError("lifted boundary upper endpoint leaves native validation tolerance")
    velocity_guard = F.from_float(float(p["relax"]) * float(span) + 2e-14)
    if p["relax"] * span > velocity_guard:
        raise ValueError("lifted velocity range leaves native validation tolerance")
    k, scale = exact_hex(data["k_f64_hex"]), exact_hex(data["call_scale_f64_hex"])
    delta, missing = exact_hex(data["delta_f64_hex"]), exact_hex(data["missing_f64_hex"])
    call = [exact_hex(x) for x in data["call_f64_hex"]]
    psi = [exact_hex(x) for x in data["psi_f64_hex"]]
    wait = [exact_hex(x) for x in data["waiting_f64_hex"]]
    if len(call) != 40 or len(psi) != 40 or len(wait) != 8:
        raise ValueError("snapshot field shape")
    if not (k > 0 and scale > 0 and missing > 0 and 0 <= delta < 1
            and p["rate"] > 0 and p["q"] > 0 and p["sigma"] > 0
            and min(wait) >= 0):
        raise ValueError("snapshot denominator/sign contract")
    den = 1 - delta
    psi1, psi2 = k / 2, 2 * k * k
    amp0 = missing / den
    amp1 = missing * delta * psi1 / den ** 2
    amp2 = missing * delta * psi2 / den ** 2 + 2 * missing * delta ** 2 * psi1 ** 2 / den ** 3
    reset1 = missing * psi1 / den ** 2
    reset2 = missing * psi2 / den ** 2 + 2 * missing * delta * psi1 ** 2 / den ** 3
    wmax, psimax = max(wait), max(abs(x) for x in psi)
    risk_bounds = (amp0 * max(psimax, wmax),
                   max(amp1 * psimax, wmax * reset1),
                   max(amp2 * psimax, wmax * reset2))
    slope = p["q"] / p["rate"]
    shift = p["sigma"] ** 2 * k / (2 * p["rate"])
    ilo = slope * (p["low"] + shift)
    ihi = slope * (p["low"] + span + shift)
    i0 = max(abs(ilo), abs(ihi))
    supper = slope * (p["reset"] + shift)
    s0 = max(abs(ilo), abs(supper))
    call_bounds = (max(max(abs(x) for x in call), (wmax * s0 + i0) / scale),
                   slope * max(F(1), abs(wmax - 1)) / scale,
                   slope * k * wmax / scale)
    return Kernel(
        kind="PINNED_FIELD_REAL_LIFT_NUMERIC_GAP_OPEN",
        low=p["low"], span=span, relax=p["relax"], dt=dt,
        spacing=p["spacing"], diffusion=p["sigma"] ** 2 / 2, mu=p["mu"],
        reset=p["reset"], length=p["length"], call=call_bounds, risk=risk_bounds,
    ).validate()
