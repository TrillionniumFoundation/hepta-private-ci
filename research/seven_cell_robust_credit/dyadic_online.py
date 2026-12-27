"""Online stopping on frozen T7 training worlds, using the original journaled updater."""
import ctypes
from fractions import Fraction as F
from hashlib import sha256
import inspect
import itertools
import json
import os
from pathlib import Path
import sys
import time

from archive_gap import weights
from catalog_prior import check, L, S
from dyadic_stop import engine, floor, UNIT

LOCK = "ea21c37960d4b595e0fd6a12d4932763a63b022d72e11fe86e669d6019b38a86"
LIB = "e0cd779244707f392c5f4f7ca08b055df55aa0482da5e7f0d44ecd892ea0188d"
HERE = Path(__file__).resolve().parent


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def load(root, lib):
    folder = root/"t7"
    check(digest(folder/"SOURCE_LOCK.json") == LOCK)
    pins = json.loads((folder/"SOURCE_LOCK.json").read_bytes())["files"]
    check(len(pins) == 35)
    for name, expected in pins.items():
        src = (folder/name).resolve()
        check(src.is_relative_to(root.resolve()) and digest(src) == expected)
    check(digest(lib) == LIB)
    check(digest(folder/"rules.py") == "87adfff158db5366b2e2fc959339b749ae9d3d9beb82fff3ed47b0bdea5d3325")
    sys.path.insert(0, str(folder.resolve()))
    from run_interior_ndu import catalog, worlds, validate, JournaledNativeUpdates
    import rules

    config = json.loads((folder/"PROTOCOL.json").read_bytes())
    validate(config)
    gate = ctypes.CDLL(str(lib.resolve())).dyadic_exclude
    gate.argtypes = [ctypes.c_uint64, ctypes.c_uint64]
    gate.restype = ctypes.c_uint64
    return rules, config, catalog, worlds, JournaledNativeUpdates, gate


def guarded_fit(rules, decide):
    # The locked, reviewed fit function is the only transformed code. Insert
    # the pre-proposal test without modifying any files in the T7 tree.
    text = inspect.getsource(rules.fit)
    header = "    for index in range(1, limit+1):\n"
    check(text.count(header) == 1)
    added = ("        if (index == 1 or take) and stop(raw, step, current_bound):\n"
             "            stop_reason = 'all_remaining_steps_excluded'\n"
             "            break\n")
    scope = dict(vars(rules), stop=decide)
    exec(compile(text.replace(header, header+added), "<locked-t7-fit-with-guard>", "exec"), scope)
    return scope["fit"]


def decision(spec, training, gate, mode, counters):
    coeff = dict(r=spec["center_numerator"], den=spec["q_denominator"], gamma=spec["gamma"])
    count = weights(training, coeff, 12)
    point = engine(coeff, count, 176)

    def decide(params, step, current):
        x = params[0]
        check(params[1] == x and abs(x)+step <= L and step>0 and step & (step-1) == 0)
        gradient = (point(x)[1] if mode == "exact" else
                    tuple(F.from_float(y) for y in current["tied_derivative"]))
        strength = max(map(abs, gradient))
        radius = F(step, S)
        ell = -point(x, step)[2][1]/2
        check(ell > 0)
        a = -floor(-F(3,4)*strength*radius*UNIT)
        b = floor(ell*radius*radius*UNIT)
        check(0 <= min(a,b) <= max(a,b) <= 1 << 60)
        y = gate(a,b)
        check(y in (0,1))
        counters.append([x,step,a,b,y])
        return y == 1
    return decide


def trial(work, mode, loaded):
    rules, config, catalog, worlds, journal, gate = loaded
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    work.mkdir(mode=0o700)
    native = journal(dict(learning_rate_q32=config["initial_step_q32"],
                          delta_bound_q32=config["delta_bound_q32"],
                          gradient_absolute_limit=config["gradient_absolute_limit"],
                          native_image_sha256=config["native_image_sha256"]), work/"updates")
    observations, choices = [], []
    try:
        with (work/"curves").open("x") as c, (work/"fits").open("x") as f:
            for seed, spec in catalog(config).items():
                training = worlds(spec, seed + config["training_seed_offset"], 12, config)
                all_checks = []
                current = rules.fit
                if mode != "base":
                    current = guarded_fit(rules, decision(spec, training, gate, mode, all_checks))
                fit = current("constructed_interior_families",seed,"monotone_backtracking",
                              training,config,native,c)
                f.write(json.dumps(fit, sort_keys=True, allow_nan=False)+"\n")
                f.flush()
                os.fsync(f.fileno())
                observations.append([seed,fit["parameters_q32"],fit["native_calls"],
                                     fit["accepted_proposals"],all_checks])
        receipt = native.receipt()
    finally:
        native.close()
    spent = time.monotonic_ns() - start
    used = time.process_time_ns() - cpu
    check(receipt["journal"]["all_intents_completed"] and receipt["mismatches"] == 0)
    lines = [json.loads(x) for x in (work/"updates").read_text().splitlines()]
    check(len(lines) == 2 * receipt["calls"] and digest(work/"updates") == receipt["journal"]["sha256"])
    for j, (u,v) in enumerate(zip(lines[::2],lines[1::2],strict=True)):
        check(u["phase"]=="intent" and v["phase"]=="returned")
        check(u["sequence"]==j+1==v["sequence"] and u["expected"]==v["value"])
    for line in (work/"curves").read_text().splitlines():
        row = json.loads(line)
        # Sequence numbers are local to the journal. All other fields in a
        # retained step must be exactly equal across both implementations.
        row.pop("native_sequence_start")
        row.pop("native_sequence_end")
        choices.append(row)
    return observations, choices, dict(mode=mode, wall_ns=spent, cpu_ns=used,
        calls=receipt["calls"], trace=receipt["trace_sha256"], updates=digest(work/"updates"),
        journal_bytes=receipt["journal"]["bytes"], proposals=len(choices),
        accepted=sum(v["accepted"] for v in choices),
        checks=sum(len(v[-1]) for v in observations), stops=sum(q[-1] for v in observations for q in v[-1]))


def main(root, library, path, order):
    loaded = load(root, library)
    path.mkdir(mode=0o700)
    modes = ["base","exact","reuse"]
    check(0 <= order < 6)
    observations = {}
    all_steps = {}
    stats = []
    for mode in tuple(itertools.permutations(modes))[order]:
        obs, steps, result = trial(path/mode, mode, loaded)
        observations[mode], all_steps[mode] = obs, steps
        stats.append(result)
    reference = json.loads((HERE/"dyadic_stop.json").read_bytes())
    for row, item in zip(observations["base"], reference["families"], strict=True):
        seed, params, used, accepted, _ = row
        check(seed == item["seed"] and params == [item["target"]]*2 and used==2*item["original"])
        original = [v for v in all_steps["base"] if v["seed"] == seed]
        check(used == 2*len(original))
        for mode in modes[1:]:
            outgoing = [v for v in all_steps[mode] if v["seed"]==seed]
            check(outgoing == original[:len(outgoing)])
            check(not any(v["accepted"] for v in original[len(outgoing):]))
            fit, = [v for v in observations[mode] if v[0] == seed]
            check(fit[1]==params and fit[2]==2*len(outgoing) and fit[3]==accepted)
            if mode == "exact":
                check(fit[2] == item["calls"]["rounding"])
                columns = ["x","step","linear","quadratic","rounding"]
                exp = [[v[reference["fields"].index(k)] for k in columns] for v in item["jobs"]]
                check(fit[4]==exp)
    summary = {m:sha256(json.dumps(observations[m],separators=(",",":")).encode()).hexdigest()
               for m in modes}
    return dict(checks=summary, order=order, runs=stats)


if __name__ == "__main__":
    report = main(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]),int(sys.argv[4]))
    print(json.dumps(report,sort_keys=True,separators=(",",":")))
