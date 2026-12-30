"""Append an interrupt channel to the frozen 0.1B Android ACT decoder."""
import argparse
from hashlib import sha256
from pathlib import Path
import base64
import json
import math
import numpy as np

from . import action_extract as ax, physical_actions as a
from .scale_replay import require, program_for
from .scale_visit_dense import dense_history

HERE = Path(__file__).resolve().parent
SCALE = "0.1B"
INDEX = a.ROLES.index("android")
TENSOR = "blocks.0.drive.weight"
FEATURES = ("boundary", "availability", "spectrum", "no_target", "screen_move",
            "open_app", "repeatable", "same_target", "loading")
CAP = (100, 100, 100, 1, 1, 1, 1, 1, 1)
LAW = (5, 5, 6, 120, 80, 120, -2048, -100, 90)
THRESHOLD = 225
START = len(a.WEIGHTS)
END = START + len(LAW)


def event(row):
    if len(row) != len(LAW) or any(type(v) is not int or not 0 <= v <= cap
                                  for v,cap in zip(row, CAP, strict=True)):
        raise ValueError("interrupt field out of profile")
    x = np.zeros(32)
    x[START:END] = np.asarray(row)/(np.asarray(CAP)*5)
    x[-1] = math.sqrt(1.-x@x)
    return x.astype("<f4")


def readonly_hash(w):
    h = sha256()
    for name in sorted(w):
        if name == TENSOR:
            h.update(w[name][:INDEX])
            h.update(w[name][INDEX+1:])
        else:
            h.update(w[name])
    return h.hexdigest()


def write(w, cfg):
    proj = w["input_projection.weight"].astype("<f8")
    target = np.zeros(32)
    target[START:END] = np.asarray(LAW)*np.asarray(CAP)*5
    target *= a.GAIN*math.sqrt(1./64+cfg.rms_eps)
    # min ||delta||_2 subject to P.T @ delta == target
    delta = proj@np.linalg.solve(proj.T@proj, target)
    require(np.linalg.norm(proj.T@delta-target,np.inf)<1e-13, "inverse")
    old = w[TENSOR][INDEX].copy()
    new = (old.astype(float) + delta).astype("<f4")
    drift = (new.astype(float)-old)@proj-target
    w[TENSOR][INDEX] = new
    protected = np.r_[drift[:START],drift[END:]]
    return old, new, float(np.linalg.norm(protected)), float(np.linalg.norm(drift))


def read(compact, events):
    rms = np.sqrt(((events@compact.gram)*events).sum(1)+compact.eps)
    u = (events@compact.drivers[INDEX])/rms+compact.bias[INDEX]
    q = u.reshape(-1,1,1)
    y = (ax.flow(q, np.zeros_like(q)).ravel()-.375)*compact.gain[INDEX]
    return a.decode(y)


def score(compact, row):
    y, _ = read(compact, event(row).astype("<f8")[None])
    return int(y[0])


def model():
    path = HERE/"interrupt_fields.json"
    obj = json.loads(path.read_bytes())
    require(tuple(obj["law"]) == LAW and tuple(obj["cap"]) == CAP and
            tuple(obj["features"]) == FEATURES and obj["threshold"] == THRESHOLD, "decision law")
    bank = ax.open_model(SCALE)
    require(obj["parent"] == json.loads((HERE/"action_fields.json").read_bytes())
            ["fields"][SCALE]["trunk"], "wrong parent")
    changed = np.frombuffer(base64.b64decode(obj["reduced_drive"], validate=True), dtype="<f8")
    require(changed.shape == (32,) and np.isfinite(changed).all(), "drive")
    drivers = bank.drivers.copy()
    drivers[INDEX] = changed
    drivers.flags.writeable = False
    bank.drivers = drivers
    return bank


def panel():
    import itertools
    # The gate uses all binary context patterns at four recurrent histories.
    pulses = [(0,0,0), (11,17,5), (20,29,9), (100,100,100)]
    auxiliary = [p+bits for p in pulses for bits in itertools.product((0,1), repeat=6)]
    rng = np.random.default_rng(8449)
    for _ in range(256):
        auxiliary.append(tuple(rng.integers(0,np.array(CAP)+1).tolist()))
    old = [tuple(rng.integers(0,a.NORMS[INDEX,:START].astype(int)+1).tolist()) for _ in range(512)]
    return auxiliary, old


def qualify(root):
    report = json.loads((HERE/"scale_results.json").read_bytes())
    w, heads, cfg, info = a.build(root, report, SCALE)
    program = program_for(SCALE)
    parent = info["template_sha256"]
    require(parent == json.loads((HERE/"physical_ui_results.json").read_bytes())
            ["scales"][SCALE]["template_sha256"], "parent")
    before = readonly_hash(w)
    orig = ax.Compact(ax.extract(w, heads, cfg))
    aux, old = panel()
    examples = np.stack([event(f) for f in aux]+[a.event("android",f) for f in old])
    targets = np.r_[np.asarray(aux)@LAW, np.asarray(old)@a.WEIGHTS]
    require(np.array_equal(read(orig, examples.astype(float))[0], np.r_[np.zeros(len(aux)),
            targets[len(aux):]]), "unexpected old outputs")
    physical = []
    def run():
        latent = []
        for x in np.array_split(examples, 8):
            y = dense_history(w,cfg,x[:,None])[:,0]@heads.T
            latent.append(y)
        scores, err = a.decode(np.concatenate(latent)[:,INDEX])
        physical.append(dict(outputs=sha256(np.concatenate(latent)).hexdigest(),
                             worst_gap_fraction=float(err.max()/a.SEP)))
        return scores, np.delete(np.concatenate(latent), INDEX, axis=1)
    base, others = run()
    old_row, new_row, protected_drift, drift = write(w,cfg)
    after = readonly_hash(w)
    require(before == after, "unrelated rows")
    child = a.digest(w, program)
    matrix = ax.Compact(ax.extract(w,heads,cfg))
    actual, unchanged = run()
    compact, _ = read(matrix, examples.astype(float))
    require(np.array_equal(compact,targets) and np.array_equal(actual, targets), "incorrect edit")
    require(np.array_equal(base[len(aux):],actual[len(aux):]) and
            not base[:len(aux)].any(), "unexpected base")
    require(np.array_equal(others,unchanged), "other six heads")
    w[TENSOR][INDEX] = old_row
    require(a.digest(w, program) == parent, "rollback")
    return dict(parent=parent, child=child, restored=parent, readonly=before, tensor=TENSOR, index=INDEX,
                changed=int(np.count_nonzero(old_row != new_row)), row_bytes=new_row.nbytes,
                row_f32=base64.b64encode(new_row).decode(),
                reduced_drive=base64.b64encode(matrix.drivers[INDEX]).decode(),
                features=FEATURES, cap=CAP, law=LAW, threshold=THRESHOLD,
                protected_projection_l2=protected_drift, projection_error_l2=drift, full_passes=physical,
                new_cases=len(aux), old_cases=len(old), changed_decisions=int(np.sum(actual>=THRESHOLD)-
                    np.sum(base>=THRESHOLD)), unchanged_other_head_values=int(unchanged.size),
                dense_mismatch=0, reduced_mismatch=0, layers=cfg.layers)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("weights",type=Path)
    print(json.dumps(qualify(parser.parse_args().weights), indent=2, sort_keys=True, allow_nan=False))
