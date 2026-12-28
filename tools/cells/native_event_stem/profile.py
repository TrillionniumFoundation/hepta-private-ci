"""Frozen v2 numerical and byte ABI profile, before any native measurement."""
from fractions import Fraction

PROFILE = "hcsn-event-smoke-q40-wide-rms-v2"
SOURCE_COMMIT = "a09f6a410113eea200c5d4651d1c61d8dc7e0fea"
COMPILER_COMMIT = "e8e4620c38ddad64a57a8fc54aed027fb85b82b7"
VERSION = 2
EPS80 = round(Fraction(1e-6) * (1 << 80))
EMPIRICAL_ABSOLUTE_TARGET = 1e-6
BITS, D, L, INPUT, HEADS, MAX_EVENTS = 40, 64, 2, 32, 28, 16
Q = 1 << BITS
PARAMETERS = 37212
STATE_WORDS = 2 * L * D
HEADER_WORDS = 8
ROW_WORDS = INPUT + 1
PARAM_START = HEADER_WORDS
STATE_START = PARAM_START + PARAMETERS
EVENT_START = STATE_START + STATE_WORDS
STATIONS = ("normalized", "drive", "time", "gate_pre", "dt", "call", "put",
            "hit", "db", "g", "rb", "da", "ra", "b", "ready", "boundary",
            "gate", "mix", "out_linear", "output")
TRACE_WORDS = L * D * len(STATIONS) + D + HEADS
OUTPUT_WORDS = HEADER_WORDS + MAX_EVENTS * TRACE_WORDS + STATE_WORDS
WORK_WORDS = OUTPUT_WORDS + 12 * D + STATE_WORDS
ABI_LIMIT = 1 << 20
FAMILIES = ("PERC", "MEM", "PRED", "CTRL", "VERIFY", "ACT", "LEARN")


def quantize(value):
    """Nearest integer, ties to even; floats mean their exact binary value."""
    return round(Fraction(value) * Q)


def layout():
    result, offset = {}, PARAM_START
    def add(name, rows, cols):
        nonlocal offset
        result[name] = (offset, rows, cols)
        offset += rows * cols
        result[name + ".bias"] = (offset, rows, 1)
        offset += rows
    add("input", D, INPUT)
    for layer in range(L):
        for kind in ("drive", "time", "gate", "out"):
            add(f"layer{layer}.{kind}", D, D)
    for family in FAMILIES:
        add(f"head.{family}", 4, D)
    assert offset == STATE_START
    return result


def error_budget(events):
    """A-priori bounds vs real arithmetic on original F32 parameters.

    Constants come from NUMERICAL_PROTOCOL.md, never measured outputs.
    Input/weight rounding included. RMS uses exact Q80 accumulation; epsilon gives a positive denominator.
    """
    q = 1 / Q
    previous = [q / 2] * L
    result = []
    for _ in range(events):
        ex = 51 * q
        layers = []
        for layer in range(L):
            en = 9001 * ex + 8192 * q
            ed = 2.1 * en + 321 * q
            et = 1.1 * en + 321 * q
            edt = .95 * (.25 * et + 2308 * q) + 3 * q
            ec = 6 * (ed + q) + 200000 * q
            ep, eh = 3 * (ed + q) + 140000 * q, ed + 30001 * q
            eeq = 2 * eh + 3 * q
            es = (3 * ec + 9 * ep + 4 * (eeq + eh)) / 16 + 16 * q
            edb = .75 * edt + 2305 * q
            eda = 1.5 * edt + eh + 2305 * q
            ephi = .75 * edt + eh + 130 * q
            ei = 2 * (edt + edb + ephi) + 8 * q
            eg = .25 * eh + .2 * ei + 10 * q
            erb = es + edb + eg + .25 * eeq + 10 * q
            era = eda + eeq + 4 * q
            eb = .98 * previous[layer] + edb + eg + erb + 4 * q
            er = .98 * previous[layer] + eda + era + 3 * q
            previous[layer] = max(eb, er)
            eboundary, egate = 6 * eb + q, .25 * et + 2308 * q
            emix = eboundary + 4 * egate + 2 * q
            eout = .009 * emix + 193 * q
            ex += .708 * eout + 2 * q
            values = (en, ed, et, et, edt, ec, ep, eh, edb, eg, erb, eda,
                      era, eb, er, eboundary, egate, emix, eout, ex)
            layers.append(dict(zip(STATIONS, values)))
        result.append({"layers": layers, "hidden": ex, "heads": 7 * ex + 270 * q})
    return result
