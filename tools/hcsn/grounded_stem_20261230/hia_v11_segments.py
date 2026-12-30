"""Test HIA Full166 continuation without changing the original VM budget."""
import argparse
from hashlib import sha256
import json
import math
import multiprocessing
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from time import perf_counter_ns as now

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from hia_v11_full166 import HEPTA, PRIVATE, MANIFEST, setup, check, digest
from hia_v11_resume import TAG, PAUSE, BAD_SEGMENT, derived_source, machine, owners, borrowed, resume, stamp
sys.path.pop(0)


def accounting(original, revised, raw):
    """Count the repeated prefix using the original VM, including nested calls."""
    from hepta.hia_program_runtime import _Owner, _View
    vm = machine(original)
    view = _View(_Owner(-1, bytearray(raw)), False)
    check(vm.invoke(vm.functions["q_checkpoint"], [view]) == [0], "checkpoint prefix")
    check(vm.invoke(vm.functions["q_all_finite"], [view, 230, 166]) == [True], "finite prefix")

    def cost(checked):
        # _Machine.invoke ticks once on entry, once per operation and once per terminator.
        return {b["id"]: 1+len(b["ops"]) for b in checked.as_dict()["functions"][0]["blocks"]}
    old, new = cost(original), cost(revised)
    pre = ("b0", "b_header", "b_extents", "b_codec", "b_finite")
    return dict(original_prefix=1+vm.steps+sum(old[k] for k in pre),
                new_per_call=sum(new[k]-old[k] for k in pre)
                             +sum(new[k] for k in ("b_segment", "b_span", "b_choose")),
                new_per_row=new["b_step_complete"]-old["b_step_complete"],
                new_per_pause=new["b_pause"])


def compare(output, rust):
    check(len(output) == len(rust) and output[:32] == rust[:32], "frame shape")
    def floats(buf, lo, hi):
        return struct.unpack_from(f"<{(hi-lo)//8}d", buf, lo)
    diff = {}
    for key, start, stop in (("state",32,3232), ("features",3232,3296), ("logits",3296,3376),
                             ("events",3376,3440), ("diagnostics",3440,3456), ("trace",3456,len(output))):
        a, b = floats(output,start,stop), floats(rust,start,stop)
        check(all(map(math.isfinite,a+b)), "finite " + key)
        diff[key] = max((abs(x-y) for x,y in zip(a,b)), default=0.0)
    check(max(diff.values()) <= 2e-11, "numeric agreement")
    indices = []
    for data in (output, rust):
        mass, low = floats(data,3440,3456)
        check(mass < 1e-12 and low >= -2e-14, "mass or probability")
        logits = floats(data,3296,3376)
        indices.append(max(range(10), key=logits.__getitem__))
    check(indices[0] == indices[1], "argmax")
    return dict(max_abs=diff, argmax=indices[0], rust_sha256=digest(rust),
                unequal_words=sum(output[i:i+8] != rust[i:i+8] for i in range(32,len(output),8)))


def run_case(job):
    from tests.test_hia_hcsn_full166_sequence import integration_fixture, frame, reference_sequence, word
    label, schedule, model_name, varied = job
    n, k = sum(schedule), len(schedule)
    model, rows = integration_fixture(n)
    if model_name != "fixture":
        model = TRAINED[model_name]
    if varied:
        # Deterministic, distinct exact dyadics. Exercise row ordering and both signs.
        rows = [[word((((i+1)*(j+3)*5 + 7*j) % 37 - 18)/16) for j in range(5)] for i in range(n)]
        check(len(set(map(tuple, rows))) == n, "distinct rows")
    results = {}
    for retain in (False, True):
        packet = frame(model, rows, retain)
        output, states, measured = resume(REVISED, packet, schedule)
        rust = subprocess.check_output([BINARY], input=packet)
        check(output == reference_sequence(packet)["output"], "all fields vs continuous host")
        delta = (k*COST["new_per_call"] + n*COST["new_per_row"]
                 + (k-1)*(COST["original_prefix"] + COST["new_per_pause"]))
        total = sum(measured["vm_steps"])
        info = dict(**measured, output_sha256=digest(output), output_bytes=len(output),
                    vm_total_steps=total, extra_vm_steps=delta,
                    input_sha256=digest(packet), rust=compare(output,rust))
        if n <= 3:
            from hepta.hia_program_runtime import _Owner
            roots = owners(packet, len(output), measured["external_bytes"][2])
            roots[0] = _Owner(-1, bytearray(packet))
            vm = machine(ORIGINAL)
            check(borrowed(vm, roots) == 0 and bytes(roots[1].data) == output, "original VM comparison")
            check(vm.steps + delta == total, "exact overhead check")
            info["original_one_call_steps"] = vm.steps
        if not retain:
            fixed, checkpoints = output, states
        else:
            check(output[:24]+output[32:3456] == fixed[:24]+fixed[32:], "omit/retain final")
            check(checkpoints == states, "mode-dependent continuation")
        results["retain" if retain else "omit"] = info
    return label, dict(model=model_name, rows=n, unique_rows=len(set(map(tuple,rows))),
                       schedule=schedule, prefix_state_sha256=digest(b"".join(checkpoints)),
                       full_host_byte_match=True, mode_consistency=True, **results)


def negative():
    from tests.test_hia_hcsn_full166_sequence import integration_fixture, frame, sizes, word
    model, rows = integration_fixture(4)
    rows[-1][2] = word(float("nan"))
    packet = frame(model,rows,True)
    size, out, work = sizes(4,True)
    roots = owners(packet,out,work)
    dst = bytes(roots[1].data)
    logs = {}

    def call(label, start, stop, expected):
        struct.pack_into("<QQ", roots[0].data, size, start, stop)
        before = stamp(roots)
        status = borrowed(machine(REVISED),roots)
        check(status == expected and bytes(roots[1].data) == dst, "refusal " + label)
        if expected == BAD_SEGMENT:
            check(before == stamp(roots), "bad cursor changed scratch")
        logs[label] = status

    call("empty", 0, 0, BAD_SEGMENT)
    call("too_long", 0, 4, BAD_SEGMENT)
    call("skip", 1, 3, BAD_SEGMENT)
    call("past_end", 0, 5, BAD_SEGMENT)
    call("regular_pause", 0, 3, PAUSE)
    seal = stamp(roots)
    roots[2].data[0] ^= 1
    check(stamp(roots) != seal, "altered state")
    roots[2].data[0] ^= 1
    call("stale", 0, 3, BAD_SEGMENT)
    call("late_nonfinite", 3, 4, 12)
    return logs


def run(hepta, neuron, jobs):
    global ORIGINAL, REVISED, BINARY, TRAINED, COST
    from hia_v11_resume import SOURCE_SHA
    check(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "use python -ISB")
    check(not any(k.startswith("HEPTA_HIA") for k in os.environ), "external HIA selectors")
    with tempfile.TemporaryDirectory(prefix="hia-segments-") as folder:
        BINARY, TRAINED, pins, _ = setup(hepta, neuron, Path(folder).resolve())
        from tests.test_hia_hcsn_full166_sequence import SOURCE, assemble_program, integration_fixture, frame
        before = now()
        source = SOURCE.read_bytes()
        ORIGINAL = assemble_program(source)
        middle = now()
        revised = derived_source(source)
        REVISED = assemble_program(revised)
        after = now()
        old, new = [c.as_dict() for c in (ORIGINAL, REVISED)]
        check(old["functions"][1:] == new["functions"][1:] and len(new["functions"]) == 50,
              "changed numerical components")
        COST = accounting(ORIGINAL, REVISED, frame(*integration_fixture(3)))
        cases = [("control3", [1,2], "fixture", False), ("repeat4", [3,1], "fixture", False),
                 ("varied8", [3,3,2], "fixture", True), ("varied16", [3,3,3,3,3,1], "fixture", True),
                 ("folded16", [3,3,3,3,3,1], "trained_anchored_folded", True)]
        cases.reverse()
        if jobs == 1:
            results = dict(map(run_case,cases))
        else:
            with multiprocessing.get_context("fork").Pool(jobs) as pool:
                results = dict(pool.map(run_case,cases))
        rejected = negative()
        for name, module in sys.modules.items():
            if name.split(".")[0] in ("hepta", "tools", "tests") and getattr(module, "__file__", None):
                path = Path(module.__file__).resolve()
                check(digest(path.read_bytes()) == pins[str(path.relative_to(Path(folder).resolve()))],
                      "source mismatch")
        return dict(schema="research.hcsn.hia-segments.v1", hepta=HEPTA, hepta_private_ci=PRIVATE,
                    manifest_sha256=MANIFEST, original_sha256=SOURCE_SHA, original_core=ORIGINAL.sha256,
                    derived_sha256=digest(revised), derived_core=REVISED.sha256, same_helpers=49,
                    original_assembly_ns=middle-before, derived_assembly_ns=after-middle, workers=jobs,
                    cost_ticks=COST, status_probes=rejected, state_bit_flip_detected=True,
                    max_steps_per_call=1000000, max_heap_per_call=16384, max_depth=8,
                    cases=results, hia_native_elf=False, production_resume=False, device_actions=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hepta", type=Path)
    parser.add_argument("neuron", type=Path)
    parser.add_argument("--jobs", type=int, choices=[1,2,3,4], default=1)
    args = parser.parse_args()
    print(json.dumps(run(args.hepta, args.neuron, args.jobs), indent=2, sort_keys=True, allow_nan=False))
