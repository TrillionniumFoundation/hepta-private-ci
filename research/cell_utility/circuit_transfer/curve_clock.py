"""Time each selected stop from scratch without scoring intermediate steps."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from curve_trial import NAMESPACES, TARGETS, crossings, evidence
from edit_pack import Compiled
from fit_path import LIMITS, inputs, train
from speed_trial import digest, dump
from teachers import HERE, NAMES, prepare, require


def checked(path, pin):
    body = path.read_bytes()
    require(sha256(body).hexdigest() == pin, "dependency")
    return json.loads(body)


def roster():
    raw = (HERE/"curve_gates.json").read_bytes()
    result = json.loads(raw)
    lock = checked(HERE/"curve_lock.json", result["lock"])
    require(lock["inputs"] == evidence(), "implementation drift")
    goals = json.loads((HERE/"speed_score.json").read_bytes())["gates"]
    selected = set()
    for name in LIMITS:
        path = checked(HERE/("curve_"+name+".json"), result["paths"][name])
        for gate in TARGETS:
            row = result["thresholds"][name][gate]
            require(crossings(path, goals[gate]["target"]) == row, "early stop")
            for key in ("first", "three"):
                if row[key] is not None:
                    selected.add((name, row[key]))
    return sorted(selected), lock["folds"], sha256(raw).hexdigest()


def run(folder, output, runs=5):
    arms, names, index = roster()
    require(runs >= 5, "process repetitions")
    times = []
    with TemporaryDirectory() as temp:
        kernel = Compiled(temp)
        values = {}
        for domain in NAMESPACES:
            study = prepare(folder, domain)
            for new in NAMES:
                key = domain+"_"+new
                values[key] = inputs(study, new), checked(HERE/("curve_"+key+".json"), names[key])
        for step in range(runs):
            round_data = {}
            for k, tag in enumerate(sorted(values, reverse=step % 2 == 1)):
                (x, y, prior), expected = values[tag]
                offset = (3*k+5*step) % len(arms)
                ordering = arms[offset:]+arms[:offset]
                out = {}
                for arm, j in ordering:
                    w0 = perf_counter_ns()
                    c0 = process_time_ns()
                    model, evaluations = train(x, y, prior, kernel, arm, j)
                    cpu = process_time_ns()-c0
                    wall = perf_counter_ns()-w0
                    require(digest(model) == expected[arm]["models"][j], "early-stop model")
                    out[f"{arm}/{j}"] = [wall, cpu, int(evaluations)]
                round_data[tag] = out
            times.append(round_data)
            print("verified", step+1, "of", runs, flush=True)
    dump(output, dict(columns=["wall_ns", "cpu_ns", "evaluations_or_steps"], compile_ns=kernel.elapsed,
                      steps=arms, repeats=times, input=index, source=sha256(Path(__file__).read_bytes()).hexdigest()))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
