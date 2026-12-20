"""Given-context equivalence and cold recovery using the frozen native LMS kernel."""

import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import random
import subprocess
import sys
import time
import traceback

SOURCE = Path(__file__).resolve().parent
LOCAL = SOURCE.parent / "hia_local_update"
sys.path.insert(0, str(LOCAL))
from build import SOURCES, require, sha
from check import Native, Q, S


def write(path, value):
    with path.open("x") as file:
        json.dump(value, file, sort_keys=True, indent=2)


def identity(build):
    receipt = json.loads((build / "BUILD_RESULT.json").read_bytes())
    return dict(runner=sha(SOURCE / "run.py"), protocol=sha(SOURCE / "PROTOCOL.json"),
                native_sources={name: sha(LOCAL / name) for name in SOURCES},
                library=sha(build / receipt["library"]))


def observations(plan):
    rng = random.Random(plan["sample_seed"])
    rows = []
    for stage in plan["stages"]:
        context = stage["context"]
        sign = 1 if context == "A" else -1
        for _ in range(stage["steps"]):
            xs = [rng.choice(plan["train_x_q12"]) for _ in plan["teacher_a_numerators"]]
            ys = [F(sign*a*x, plan["teacher_denominator"])
                  for a, x in zip(plan["teacher_a_numerators"], xs, strict=True)]
            require(all(y.denominator == 1 for y in ys), "exact Q12 teacher targets")
            rows.append(dict(context=context, x=xs, y=[int(y) for y in ys], k=plan["learning_shift"]))
    return rows


def loss(weights, context, plan):
    sign = 1 if context == "A" else -1
    teacher = [F(sign*a, plan["teacher_denominator"]) for a in plan["teacher_a_numerators"]]
    xs = plan["evaluation_x_q12"]
    return sum((F(w, S)-a)**2 * F(x, Q)**2 / 2
               for w, a in zip(weights, teacher, strict=True) for x in xs) / (len(weights)*len(xs))


class Cells:
    def __init__(self, dimensions, state=None):
        self.dimensions = dimensions
        self.weights = state["weights"] if state else {c: [0]*dimensions for c in ("A", "B")}
        self.cursors = state["cursors"] if state else {"A": 0, "B": 0}

    def predict(self, context, xs):
        return [F(w*x, S*Q) for w, x in zip(self.weights[context], xs, strict=True)]

    def step(self, native, context, xs, ys, k):
        weights, inputs, targets = [], [], []
        for name in ("A", "B"):
            weights.extend(self.weights[name])
            inputs.extend(xs if name == context else [0]*self.dimensions)
            targets.extend(ys if name == context else [0]*self.dimensions)
        updated = native.step(weights, inputs, targets, k)
        for index, name in enumerate(("A", "B")):
            values = updated[index*self.dimensions:(index+1)*self.dimensions]
            require(name == context or values == self.weights[name], "inactive cell unchanged")
            self.weights[name] = values
        self.cursors[context] += 1

    def snapshot(self):
        return dict(weights={c: list(w) for c, w in self.weights.items()}, cursors=dict(self.cursors))


class ConditionedLinear:
    def __init__(self, dimensions, state=None):
        self.dimensions = dimensions
        self.weights = state["weights"] if state else [0]*(2*dimensions)
        self.cursors = state["cursors"] if state else {"A": 0, "B": 0}

    def block(self, context):
        offset = 0 if context == "A" else self.dimensions
        return self.weights[offset:offset+self.dimensions]

    def predict(self, context, xs):
        return [F(w, S)*F(x, Q) for w, x in zip(self.block(context), xs, strict=True)]

    def step(self, native, context, xs, ys, k):
        offset = 0 if context == "A" else self.dimensions
        inputs, targets = [0]*len(self.weights), [0]*len(self.weights)
        inputs[offset:offset+self.dimensions] = xs
        targets[offset:offset+self.dimensions] = ys
        updated = native.step(self.weights, inputs, targets, k)
        inactive = range(self.dimensions, 2*self.dimensions) if offset == 0 else range(self.dimensions)
        require(all(updated[j] == self.weights[j] for j in inactive), "inactive baseline unchanged")
        self.weights = updated
        self.cursors[context] += 1

    def snapshot(self):
        return dict(weights=list(self.weights), cursors=dict(self.cursors))


def snapshot(cells, baseline, clock):
    return dict(global_tick=clock, cells=cells.snapshot(), baseline=baseline.snapshot())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--resume", type=Path)
    args = parser.parse_args()
    args.build, args.output = args.build.resolve(), args.output.resolve()
    require(SOURCE not in args.output.parents and SOURCE != args.output, "output outside source")
    args.output.mkdir(parents=True, exist_ok=False)
    started, natives = time.perf_counter_ns(), {}
    result = dict(schema="hepta.hia-given-context-result.v1", status="FAIL", learned_routing=False,
                  production_owner_recovery=False, full_scientific_confirmation=False)
    try:
        plan = json.loads((SOURCE / "PROTOCOL.json").read_bytes())
        frozen = identity(args.build)
        require(frozen["library"] == plan["library_sha256"], "same qualified native kernel")
        require(not set(plan["train_x_q12"]) & set(plan["evaluation_x_q12"]), "disjoint input grids")
        write(args.output / "SOURCE_IDENTITY.json", frozen)
        (args.output / "PROTOCOL.json").write_bytes((SOURCE / "PROTOCOL.json").read_bytes())
        resume = json.loads(args.resume.read_bytes()) if args.resume else None
        require(resume is None or resume["source_identity"] == frozen, "restored code identities")
        rows = resume["remaining_events"] if resume else observations(plan)
        write(args.output / "FROZEN_STREAM.json", rows)
        dimensions = plan["dimensions_per_context"]
        cells = Cells(dimensions, resume["models"]["cells"] if resume else None)
        baseline = ConditionedLinear(dimensions, resume["models"]["baseline"] if resume else None)
        clock = resume["models"]["global_tick"] if resume else 0
        for name in ("cells", "baseline"):
            destination = args.output / name
            destination.mkdir()
            natives[name] = Native(args.build, destination)
        initial = {c: float(loss([0]*dimensions, c, plan)) for c in ("A", "B")}
        metrics, expected_suffix = [], []
        checkpoint_clock = plan["cold_checkpoint_after_global_tick"]
        stage_ends, end = [], 0
        for stage in plan["stages"]:
            end += stage["steps"]
            stage_ends.append(end)
        with (args.output / "STATES.jsonl").open("x") as states:
            for index, row in enumerate(rows):
                context, xs = row["context"], row["x"]
                require(context in ("A", "B"), "public context field")
                predicted = cells.predict(context, xs)
                require(predicted == baseline.predict(context, xs), "pre-target prediction equivalence")
                ys, k = row["y"], row["k"]
                cells.step(natives["cells"], context, xs, ys, k)
                baseline.step(natives["baseline"], context, xs, ys, k)
                require(cells.weights["A"]+cells.weights["B"] == baseline.weights
                        and cells.cursors == baseline.cursors, "all weight and clock equivalence")
                clock += 1
                require(sum(cells.cursors.values()) == clock, "context clocks add to global clock")
                state = snapshot(cells, baseline, clock)
                state.update(context=context, preupdate_predictions=[str(v) for v in predicted])
                states.write(json.dumps(state, sort_keys=True)+"\n")
                if not resume and clock == checkpoint_clock:
                    write(args.output / "CHECKPOINT.json", dict(models=snapshot(cells, baseline, clock),
                          source_identity=frozen, remaining_events=rows[index+1:]))
                if not resume and clock > checkpoint_clock:
                    expected_suffix.append(state)
                if clock in stage_ends:
                    cells_loss = {c: float(loss(cells.weights[c], c, plan)) for c in ("A", "B")}
                    baseline_loss = {c: float(loss(baseline.block(c), c, plan)) for c in ("A", "B")}
                    require(cells_loss == baseline_loss, "evaluation equivalence")
                    metrics.append(dict(global_tick=clock, cells=cells_loss, baseline=baseline_loss))
        result.update(initial_losses=initial, stage_losses=metrics, final=snapshot(cells, baseline, clock))
        if not resume:
            require(metrics[0]["cells"]["A"] < initial["A"] and metrics[1]["cells"]["B"] < initial["B"],
                    "both context acquisitions")
            require(metrics[1]["cells"]["A"] == metrics[0]["cells"]["A"]
                    and metrics[2]["cells"]["B"] == metrics[1]["cells"]["B"], "retained context loss")
            argv = [sys.executable, "-B", str(SOURCE / "run.py"), "--build", str(args.build),
                    "--output", str(args.output / "cold-suffix"), "--resume", str(args.output / "CHECKPOINT.json")]
            write(args.output / "CHILD_COMMAND.json", dict(argv=argv, automatic_restart=False))
            child = subprocess.run(argv, capture_output=True, timeout=45)
            (args.output / "CHILD_STDOUT").write_bytes(child.stdout)
            (args.output / "CHILD_STDERR").write_bytes(child.stderr)
            write(args.output / "CHILD_RESULT.json", dict(exit_code=child.returncode, relaunched=False))
            require(child.returncode == 0, "original cold child failed")
            suffix = [json.loads(line) for line in (args.output / "cold-suffix/STATES.jsonl").read_text().splitlines()]
            require(suffix == expected_suffix and len(suffix) == plan["cold_remaining_ticks"], "all cold states exact")
            require({row["context"] for row in suffix} == {"A", "B"}, "both restored contexts exercised")
            child_result = json.loads((args.output / "cold-suffix/RESULT.json").read_bytes())
            require(child_result["status"] == "PASS", "cold child result")
            result.update(cold_suffix_ticks=len(suffix), cold_native_calls=child_result["native_calls"])
        require(identity(args.build) == frozen, "source and native library unchanged")
        result.update(status="PASS", source_identity=frozen, states_sha256=sha(args.output / "STATES.jsonl"),
                      inference="Given routing is equivalent to the matched ordinary conditioned baseline; no differentiation advantage measured")
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        for native in natives.values():
            native.trace.close()
        result.update(native_calls=sum(n.calls for n in natives.values()),
                      coordinates=sum(n.coordinates for n in natives.values()),
                      native_span_ns=sum(n.native_ns for n in natives.values()),
                      per_model={name: dict(calls=n.calls, coordinates=n.coordinates,
                                          trace_sha256=sha(args.output / name / "NATIVE_CALLS.jsonl"))
                                 for name, n in natives.items()},
                      wall_elapsed_ns=time.perf_counter_ns()-started)
        write(args.output / "RESULT.json", result)
        print(json.dumps({key: result[key] for key in ("status", "native_calls", "wall_elapsed_ns")}))


if __name__ == "__main__":
    main()
