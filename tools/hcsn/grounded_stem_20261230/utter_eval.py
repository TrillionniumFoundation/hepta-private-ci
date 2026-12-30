"""Frozen digit emitter -> classification -> aggregate reverse composition. No WAV I/O."""
from pathlib import Path
from hashlib import sha256
import json
import numpy as np

from utter_cell import P, FS, render, coefficients, resonator
from utter_probe import fundamental, pair_choices
from voice_cell import MAIN, classify
from voice_eval import lock as voice_lock

HERE = Path(__file__).resolve().parent
ARMS = (MAIN, "raw_dp", "raw_unordered", "linear")
CONTROLS = ("source", "linear_fade", "backward", "phase_shuffle")


def frozen():
    vm = voice_lock()
    pin = HERE/"utter_frozen.sha256"
    for line in pin.read_text().splitlines():
        expected, name = line.split()
        if sha256((HERE/name).read_bytes()).hexdigest() != expected:
            raise ValueError("pin changed: "+name)
    return {"utter": sha256(pin.read_bytes()).hexdigest(), "reader": vm}


def physics():
    n = 2048
    freq = np.fft.rfftfreq(n, 1/FS)
    radius, magnitude_error, root_error = [], [], []
    for f, bw in [tuple(pair) for tract in P["tracts"].values() for pair in zip(*tract)] + list(P["turbulence"].values()):
        poles = np.roots(coefficients(f, bw))
        r = abs(poles[0])
        radius.append(float(r))
        root_error.append(abs(float(np.angle(poles[0]) * FS/(2*np.pi))-f))
        def measure_at(z):
            return np.abs(1-np.exp(-np.pi*bw/FS+2j*np.pi*(freq-z)/FS))
        inv = measure_at(f)*measure_at(-f)
        oracle = inv[0]/inv
        response = abs(np.fft.rfft(resonator(np.r_[1., np.zeros(n-1)], f, bw)))
        magnitude_error.append(float(max(abs(response-oracle))))
    return {"sections": len(radius), "max_pole_radius": max(radius),
            "max_pole_frequency_error_hz": max(root_error),
            "max_abs_impulse_spectrum_error": max(magnitude_error)}


def shuffled(y):
    a = np.fft.rfft(y)
    end = len(a)-(len(y)%2 == 0)
    theta = np.random.default_rng(193).uniform(0, 2*np.pi, end-1)
    a[1:end] *= np.exp(1j*theta)
    return np.fft.irfft(a, n=len(y))


def matrix(labels, guesses):
    m = np.zeros((11, 11), dtype=int)
    np.add.at(m, (labels, guesses), 1)
    return m


def run():
    pins = frozen()
    old = json.loads((HERE/"voice_results.json").read_text())
    if pins["reader"] != old["freeze_sha256"]:
        raise ValueError("mismatched observation generation")
    history = {k: np.asarray(old["official_test"][k]["true_by_pred_then_reject"])
               for k in ARMS}
    observed, probe = [], []
    digest = sha256()
    for hz in P["base_hz"]:
        for speed in P["tempo"]:
            for digit in range(10):
                x = render(digit, hz, speed)
                blend = render(digit, hz, speed, linear=True)
                scram = shuffled(x)
                est = fundamental(x)
                ms = sum(seg[1] for seg in P["words"][digit])
                probe.append((digit, hz, speed, *pair_choices(x), abs(est/hz-1),
                              abs(len(x)-ms*8/speed), max(abs(x)), np.mean((x-blend)**2)**.5,
                              np.max(abs(abs(np.fft.rfft(x))-abs(np.fft.rfft(scram))))))
                for control, clip in zip(CONTROLS, (x, blend, x[::-1], scram), strict=True):
                    decision, receipt = classify(clip)
                    digest.update(np.asarray(receipt["values"], dtype="<i8").tobytes())
                    observed.append((control, digit, hz, speed, decision))
    grid, scores = {}, {}
    for control in CONTROLS:
        rows = [r for r in observed if r[0] == control]
        grid[control] = {}
        scores[control] = {}
        for k in ARMS:
            m = matrix([v[1] for v in rows], [v[4][k] for v in rows])
            scores[control][k] = {
                "correct": int(np.trace(m)), "n": len(rows),
                "rejects": int(m[:, 10].sum()), "truth_by_pred_then_reject": m[:10].tolist(),
            }
            grid[control][k] = [[sum(int(v[4][k] == v[1]) for v in rows
                                     if v[2] == t and v[3] == u)
                                  for u in P["tempo"]] for t in P["base_hz"]]
    # Every source intent has the identical condition set. This is a
    # deterministic matrix composition, not additional observed recordings.
    runs = len(P["tempo"])*len(P["base_hz"])
    reverse = {}
    for first, m in history.items():
        reverse[first] = {}
        for second in ARMS:
            table = scores["source"][second]["truth_by_pred_then_reject"]
            a = np.asarray(table + [[0]*10+[runs]])
            counts = m @ a
            reverse[first][second] = {
                "initial_correct": int(np.trace(m)), "initial_n": int(m.sum()),
                "correct": int(np.trace(counts)), "n": int(counts.sum()),
                "composition": counts.tolist(),
            }
    p = np.array(probe)
    check = {"duration_max_abs_samples": float(p[:, 6].max()), "peak_max": float(p[:, 7].max()),
             "median_rel_pitch_error": float(np.median(p[:, 5])),
             "max_rel_pitch_error": float(p[:, 5].max()),
             "pitch_within_10pct": int((p[:, 5] <= .1).sum()),
             "n": len(p), "linear_diff_rms_min": float(p[:, 8].min()),
             "linear_diff_rms_max": float(p[:, 8].max()),
             "shuffle_max_spectrum_diff": float(p[:, 9].max())}
    for j, digits in enumerate(((2, 3), (6, 7))):
        z = p[np.isin(p[:, 0], digits)]
        check[str(digits)] = [int(((z[:, 0] == a) & (z[:, 3+j] == a)).sum()) for a in digits]
    return {"freeze": pins, "pitch_hz": P["base_hz"], "rate": P["tempo"],
            "physical": physics(), "probe": check, "grid": grid, "direct": scores,
            "composition": reverse, "hia_calls": len(observed),
            "hia_values_sha256": digest.hexdigest()}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False))
