"""Read-only recomputation of existing native transcripts; never loads a native library."""

import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import shutil
import struct
import sys
import traceback

import mpmath as mp

S = 16777216
EXPECTED_LIBRARY = "d3147671163fc34e17f01646d11fc86b1c4702577c0654951e647fa52ef5d9e3"
EXPECTED_GENERATED = "a9e74e318b19f5c6c8ee0367184856069dc51935781194e6713c212ac009eba2"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def lines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def state_bytes(states):
    return b"".join(struct.pack("<ii", *row) for row in states)


def workspace_bytes(ticks, parameters):
    return struct.pack("<QQ", ticks, len(parameters)) + b"".join(struct.pack("<Hhhh", *row) for row in parameters)


def solve_real(state, ticks, row):
    """Exact inverse in physical units, independently of the original elimination checker."""
    dt, lam, omega = F(ticks, 256), F(row[0], 256), F(row[1], 256)
    diagonal, off_diagonal = 1 + dt*lam, dt*omega
    rhs = [state[j] + dt*F(row[j+2], 4096) for j in range(2)]
    determinant = diagonal**2 + off_diagonal**2
    return [(diagonal*rhs[0]-off_diagonal*rhs[1])/determinant,
            (off_diagonal*rhs[0]+diagonal*rhs[1])/determinant]


def decode(buffers):
    source, output, workspace = buffers
    if len(workspace) < 16:
        return None
    ticks, width = struct.unpack_from("<QQ", workspace)
    if not 0 <= ticks <= 512 or not 1 <= width <= 512:
        return None
    if (len(source), len(output), len(workspace)) != (8*width, 8*width, 16+8*width):
        return None
    states = list(struct.iter_unpack("<ii", source))
    parameters = list(struct.iter_unpack("<Hhhh", workspace[16:]))
    if any(sum(value**2 for value in row) > (8*S)**2 for row in states):
        return None
    if any(not 64 <= row[0] <= 512 or not -768 <= row[1] <= 768
           or any(not -4096 <= value <= 4096 for value in row[2:]) for row in parameters):
        return None
    return states, ticks, parameters


def replay(path):
    raw = lines(path / "NATIVE_CALLS.jsonl")
    need(len(raw) % 2 == 0, "complete before/after journal")
    calls, summary = [], dict(calls=0, coordinates=0, rejections=0, native_elapsed_ns=0,
                             positive_half_ties=0, negative_half_ties=0, zero_time_calls=0)
    for index in range(len(raw)//2):
        before, after = raw[2*index:2*index+2]
        need(before["event"] == "before" and after["event"] == "after"
             and before["call"] == after["call"] == index+1, "journal order")
        inputs = tuple(bytes.fromhex(value) for value in before["buffers_hex"])
        outputs = tuple(bytes.fromhex(value) for value in after["buffers_hex"])
        need(after["guards_intact"] is True, "recorded guard observation")
        need(inputs[0] == outputs[0] and inputs[2] == outputs[2], "immutable input bytes")
        decoded = decode(inputs)
        need(before["rejection"] is (decoded is None), "independent input classification")
        if decoded is None:
            need(after["status"] == 0xFFFFFFFF and inputs == outputs, "rejected zero-write frame")
            summary["rejections"] += 1
            states = None
        else:
            old, ticks, parameters = decoded
            need(after["status"] == len(inputs[1]), "success length")
            expected = []
            for state, row in zip(old, parameters, strict=True):
                real = solve_real([F(value, S) for value in state], ticks, row)
                rounded = [math.floor(value*S+F(1, 2)) for value in real]
                need(sum(value**2 for value in rounded) <= (8*S)**2, "output state ball")
                need(sum((F(value, S)-ref)**2 for value, ref in zip(rounded, real, strict=True)) <= F(1, 2*S*S),
                     "single-step vector rounding")
                for value in real:
                    scaled = value*S
                    if scaled.denominator == 2:
                        summary["positive_half_ties" if scaled > 0 else "negative_half_ties"] += 1
                expected.append(rounded)
            need(state_bytes(expected) == outputs[1], "every coordinate equals independent Fraction inverse")
            if ticks == 0:
                need(outputs[1] == inputs[0], "zero-time identity bytes")
                summary["zero_time_calls"] += 1
            summary["coordinates"] += 2*len(old)
            states = expected
        summary["calls"] += 1
        summary["native_elapsed_ns"] += after["elapsed_ns"]
        calls.append(dict(label=before["label"], before=inputs, after=outputs, states=states))
    result = read(path / "RESULT.json")
    need(result["status"] == "PASS", "original result status")
    for observed, original in (("calls", "native_calls"), ("coordinates", "native_coordinates"),
                               ("rejections", "native_rejections"), ("native_elapsed_ns", "native_elapsed_ns")):
        need(summary[observed] == result[original], "original report count: " + original)
    return calls, summary


def pins(evidence, source):
    manifest = read(evidence / "ARTIFACT_MANIFEST.json")["files"]
    for name, value in manifest.items():
        path = evidence / name
        need(path.stat().st_size == value["bytes"] and sha(path) == value["sha256"], "artifact pin: " + name)
    for name in ("build-v1", "one-step-v1", "trajectory-v1", "trajectory-v1/cold-suffix"):
        path = evidence / name
        result = read(path / ("BUILD_RESULT.json" if name == "build-v1" else "RESULT.json"))
        need(result["status"] == "PASS", "original status: " + name)
        for filename, digest in result["source_files"].items():
            need(sha(source / filename) == digest and sha(path/"source_snapshot"/filename) == digest,
                 "live and frozen source: " + name + "/" + filename)
    build = read(evidence / "build-v1/BUILD_RESULT.json")
    generated = evidence / "build-v1/temporal_be_q24.hepta"
    need(build["library_sha256"] == EXPECTED_LIBRARY
         and sha(evidence/"build-v1"/build["library"]) == EXPECTED_LIBRARY, "library bytes")
    need(build["generated_sha256"] == sha(generated) == sha(source/generated.name) == EXPECTED_GENERATED,
         "original and mechanically copied generated source")
    prepared = b"hia-asm.v1 hepta.hia.program.v9 selfhost_elf\n" + generated.read_bytes().split(b"\n", 1)[1]
    receipt = build["compiler_receipt"]
    need(receipt["input_sha256"] == hashlib.sha256(prepared).hexdigest()
         and receipt["forbidden_compiler_modules_loaded"] == [] and receipt["source_unchanged"] is True,
         "original B3 input/receipt")
    need(sha(evidence/"build-v1/temporal_be_q24.o") == build["object"]["object_sha256"], "object bytes")
    return dict(artifact_files=len(manifest), original_sources_and_snapshots=True,
                library_sha256=EXPECTED_LIBRARY, generated_sha256=EXPECTED_GENERATED)


def check_plan(calls, plan):
    expected = []
    for case in plan["valid"]:
        expected.append((case["label"], (state_bytes(case["states"]), b"\x6d"*(8*len(case["states"])),
                                        workspace_bytes(case["ticks"], case["parameters"]))))
    for case in plan["rejected"]:
        expected.append((case["label"], tuple(bytes.fromhex(value) for value in case["buffers_hex"])))
    need(len(expected) == len(calls), "one-step plan length")
    for call, (label, inputs) in zip(calls, expected, strict=True):
        need(call["label"] == label and call["before"] == inputs, "original one-step plan bytes")


def verify_trajectory(evidence, calls, cold):
    directory = evidence / "trajectory-v1"
    plan, report = read(directory/"FROZEN_PLAN.json"), read(directory/"RESULT.json")["trajectory"]
    state = plan["initial"]
    real, bounds = [[F(value, S) for value in row] for row in state], [F(0)]*len(state)
    clock, maximum_squared, maximum_bound = 0, F(0), F(0)
    rows = []
    for index, (call, item) in enumerate(zip(calls[:len(plan["rows"])], plan["rows"], strict=True)):
        need(call["label"] == f"irregular-{index}" and call["before"][0] == state_bytes(state)
             and call["before"][2] == workspace_bytes(item["ticks"], item["parameters"]), "original irregular plan chain")
        state = call["states"]
        for lane, parameter in enumerate(item["parameters"]):
            real[lane] = solve_real(real[lane], item["ticks"], parameter)
            contraction = 1/(1+F(parameter[0], 256)*F(item["ticks"], 256))
            bounds[lane] = contraction*bounds[lane] + (F(1, S) if item["ticks"] else 0)
            squared = sum((F(value, S)-ref)**2 for value, ref in zip(state[lane], real[lane], strict=True))
            need(squared <= bounds[lane]**2 and bounds[lane] <= F(1025, S), "exact accumulated error bounds")
            maximum_squared, maximum_bound = max(maximum_squared, squared), max(maximum_bound, bounds[lane])
        clock += item["ticks"]
        rows.append(dict(cursor=index+1, clock_ticks=clock, state_hex=state_bytes(state).hex()))
    need(rows == lines(directory/"STATE_TRANSCRIPT.jsonl"), "all original states/cursors/clocks")
    checkpoint, cursor = read(directory/"CHECKPOINT.json"), plan["cold_cursor"]
    need(checkpoint["cursor"] == cursor and checkpoint["clock_ticks"] == rows[cursor-1]["clock_ticks"]
         and state_bytes(checkpoint["states"]).hex() == rows[cursor-1]["state_hex"]
         and checkpoint["plan_sha256"] == sha(directory/"FROZEN_PLAN.json")
         and checkpoint["library_sha256"] == EXPECTED_LIBRARY, "checkpoint bytes/identities")
    child_input = read(directory/"cold-suffix/RUN_INPUT.json")
    need(child_input["checkpoint_sha256"] == sha(directory/"CHECKPOINT.json"), "cold checkpoint input identity")
    parent_suffix = calls[cursor:len(plan["rows"])]
    need(len(cold) == len(parent_suffix), "cold suffix length")
    for index, (left, right) in enumerate(zip(cold, parent_suffix, strict=True), start=cursor):
        need(left["label"] == f"cold-{index}" and left["before"] == right["before"]
             and left["after"] == right["after"], "cold native input/output byte equality")
    need(rows[cursor:] == lines(directory/"cold-suffix/STATE_TRANSCRIPT.jsonl"), "cold clocks/cursors")
    maximum_error = math.sqrt(float(maximum_squared))
    need(maximum_error == report["maximum_vector_error"] and float(maximum_bound) == report["maximum_recurrence_bound"],
         "reported maxima")
    need(clock == report["final_clock_ticks"] and len(rows)*len(state) == report["exact_squared_error_checks"],
         "reported trajectory counters")
    return dict(vector_checks=len(rows)*len(state), maximum_vector_error=maximum_error,
                maximum_recurrence_bound=float(maximum_bound), cold_steps=len(cold),
                all_cold_buffers_equal=True, final_clock_ticks=clock)


def mp_fraction(value):
    return mp.mpf(value.numerator)/value.denominator


def verify_ode(evidence, calls):
    directory = evidence/"trajectory-v1"
    fixture = read(directory/"FROZEN_PLAN.json")["ode"]
    report = read(directory/"RESULT.json")["ode_refinement"]
    mp.mp.dps = 90
    lam, omega, ux, uy = fixture["parameters"]
    lam, omega, vx, vy = F(lam, 256), F(omega, 256), F(ux, 4096), F(uy, 4096)
    equilibrium = [(lam*vx-omega*vy)/(lam*lam+omega*omega), (omega*vx+lam*vy)/(lam*lam+omega*omega)]
    initial = [F(value, S) for value in fixture["state"]]
    delta = [mp_fraction(initial[j]-equilibrium[j]) for j in range(2)]
    horizon = F(fixture["horizon_ticks"], 256)
    decay, angle = mp.exp(-mp_fraction(lam*horizon)), mp_fraction(omega*horizon)
    cosine, sine = mp.cos(angle), mp.sin(angle)
    ode = [mp_fraction(equilibrium[0])+decay*(cosine*delta[0]-sine*delta[1]),
           mp_fraction(equilibrium[1])+decay*(sine*delta[0]+cosine*delta[1])]
    need([mp.nstr(value, 60) for value in ode] == report["exact_ode"], "independent real sin/cos ODE")
    offset, errors, metrics = 256, [], []
    for count, recorded in zip(fixture["step_counts"], report["rows"], strict=True):
        ticks = fixture["horizon_ticks"]//count
        state, real = [fixture["state"]], initial
        for index in range(count):
            call = calls[offset]
            need(call["label"] == f"ode-n{count}-i{index}" and call["before"][0] == state_bytes(state)
                 and call["before"][2] == workspace_bytes(ticks, [fixture["parameters"]]), "ODE original state chain")
            state, real = call["states"], solve_real(real, ticks, fixture["parameters"])
            offset += 1
        squared = sum((F(value, S)-ref)**2 for value, ref in zip(state[0], real, strict=True))
        numerical = mp.sqrt(mp_fraction(squared))
        be_error = mp.sqrt(sum((mp_fraction(real[j])-ode[j])**2 for j in range(2)))
        native_error = mp.sqrt(sum((mp.mpf(state[0][j])/S-ode[j])**2 for j in range(2)))
        contraction = 1/(1+lam*F(ticks, 256))
        bound = F(1, S)*(1-contraction**count)/(1-contraction)
        need(squared <= bound**2 and F(recorded["rounding_bound"]) == bound, "ODE exact rounding envelope")
        need(state[0] == recorded["native_end"] and [mp.nstr(mp_fraction(value), 60) for value in real] == recorded["exact_be"],
             "ODE endpoint exact Fraction recurrence")
        for value, key in ((numerical, "native_vs_be"), (be_error, "be_vs_ode"), (native_error, "native_vs_ode")):
            need(mp.nstr(value, 50) == recorded[key], "ODE reported numerical value: " + key)
        errors.append(be_error)
        metrics.append(dict(steps=count, native_vs_be=mp.nstr(numerical, 50), be_vs_ode=mp.nstr(be_error, 50)))
    ratios = [errors[index-1]/errors[index] for index in range(len(errors)-3, len(errors))]
    need([mp.nstr(value, 40) for value in ratios] == report["final_three_error_ratios"], "reported refinement ratios")
    need(offset == len(calls), "all parent native calls consumed")
    return dict(decimal_precision=90, levels=metrics, final_three_error_ratios=[mp.nstr(value, 40) for value in ratios])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    script = Path(__file__).resolve()
    shutil.copyfile(script, args.output/script.name)
    inputs = {str(path.relative_to(args.evidence)): sha(path) for path in sorted(args.evidence.rglob("*")) if path.is_file()}
    with (args.output/"REVIEW_INPUT.json").open("x") as stream:
        json.dump(dict(argv=sys.argv, script_sha256=sha(script), original_files=inputs,
                       mpmath_version=mp.__version__, native_executions=0), stream, indent=2, sort_keys=True)
    result = dict(schema="hepta.native-transcript-offline-review.v1", status="FAIL", native_executions=0,
                  new_samples=0, scope="Independent implementation by original kernel author; not an independent investigator or new experiment")
    try:
        result["pins"] = pins(args.evidence, args.source)
        one, one_summary = replay(args.evidence/"one-step-v1")
        parent, parent_summary = replay(args.evidence/"trajectory-v1")
        cold, cold_summary = replay(args.evidence/"trajectory-v1/cold-suffix")
        check_plan(one, read(args.evidence/"one-step-v1/FROZEN_PLAN.json"))
        result["trajectory"] = verify_trajectory(args.evidence, parent, cold)
        result["ode"] = verify_ode(args.evidence, parent)
        result["runs"] = dict(one_step=one_summary, parent=parent_summary, cold=cold_summary)
        result["totals"] = {key: sum(row[key] for row in (one_summary, parent_summary, cold_summary)) for key in one_summary}
        need(inputs == {str(path.relative_to(args.evidence)): sha(path)
                        for path in sorted(args.evidence.rglob("*")) if path.is_file()}, "original evidence unchanged during review")
        result["original_evidence_unchanged"] = True
        result["status"] = "PASS"
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        with (args.output/"REVIEW_RESULT.json").open("x") as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write("\n")
        print(json.dumps({"status": result["status"], "totals": result.get("totals")}))


if __name__ == "__main__":
    main()
