"""Replay fixed HIA v11 HCSN tests and compare the 166-word model to original Rust."""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
HEPTA = "da1756d9ee9a7b60e6418c8b63ab43edc07a093d"
PRIVATE = "cd79f5edd17f6e50c24c00702c6d1b12644d28ad"
MANIFEST = "110f993f33aafa85cc1108ee44204253820cf668ed65288ff9e7857d5607054f"
NEURON = {
    "src/hcsn_qvi.rs": "dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28",
    "fixtures/hcsn_qvi/trained_raw.hcsnq": "143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299",
    "fixtures/hcsn_qvi/trained_anchored_folded.hcsnq": "0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26",
}
SUITES = {"full166_sequence": 17, "projection_subset": 10, "phase_fields": 10,
          "law_step": 7, "finite_nonlinear": 12}
FIELDS = {"state": (32, 3232), "features": (3232, 3296), "logits": (3296, 3376),
          "events": (3376, 3440), "diagnostics": (3440, 3456), "trace": (3456, 14208)}


def check(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return sha256(data).hexdigest()


def verified(path, pin):
    data = path.read_bytes()
    check(digest(data) == pin, "unexpected file " + str(path))
    return data


def setup(hepta, neuron, tmp):
    manifest = verified(HERE / "hia_v11_sources.sha256", MANIFEST)
    pins = {}
    for line in manifest.decode().splitlines():
        pin, path = line.split("  ")
        dest = tmp / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(verified(hepta / path, pin))
        pins[path] = pin
    check(len(pins) == 49, "incomplete VM profile")
    reference = {Path(p).stem: verified(neuron / p, pin) for p, pin in NEURON.items()}
    (tmp / "hcsn_qvi.rs").write_bytes(reference.pop("hcsn_qvi"))
    adapter = (HERE / "hia_v11_reference.rs").read_bytes()
    (tmp / "adapter.rs").write_bytes(adapter)
    binary = tmp / "rust-reference"
    subprocess.run(["rustc", "--edition=2024", "-O", "adapter.rs", "-o", binary], cwd=tmp, check=True)
    sys.path.insert(0, str(tmp))
    return binary, reference, pins, digest(adapter)


def test_upstream():
    results = {}
    for name, count in SUITES.items():
        suite = unittest.TestLoader().loadTestsFromName("tests.test_hia_hcsn_" + name)
        ids = [test.id() for group in suite for test in group]
        result = unittest.TextTestRunner(verbosity=0).run(suite)
        check(result.wasSuccessful() and not result.skipped and not result.expectedFailures and
              len(ids) == result.testsRun == count, "original regression suite " + name)
        results[name] = dict(passed=count, method_ids_sha256=digest("\n".join(ids).encode()))
    return results


def changed(a, b):
    return {key: sum(a[i:i+8] != b[i:i+8] for i in range(lo, hi, 8))
            for key, (lo, hi) in FIELDS.items()}


def compare(output, rust):
    check(len(output) == len(rust) == 14208 and output[:32] == rust[:32], "frame")
    def floats(buf, lo, hi):
        return struct.unpack_from(f"<{(hi-lo)//8}d", buf, lo)
    errors = {}
    for key, (lo, hi) in FIELDS.items():
        a, b = floats(output, lo, hi), floats(rust, lo, hi)
        check(all(map(math.isfinite, a+b)), "nonfinite " + key)
        errors[key] = max(abs(x-y) for x, y in zip(a, b))
    check(max(errors.values()) <= 2e-11, "numerical discrepancy")
    winners = []
    for buf in (output, rust):
        mass, low = floats(buf, *FIELDS["diagnostics"])
        check(mass < 1e-12 and low >= -2e-14, "mass or probability")
        logits = floats(buf, *FIELDS["logits"])
        winners.append(max(range(10), key=logits.__getitem__))
    check(winners[0] == winners[1], "argmax")
    return dict(rust_sha256=digest(rust), argmax=winners[0], max_abs=errors,
                differing_words=changed(output, rust), diagnostic_values=floats(output, 3440, 3456))


def intervention(model, index, replacement):
    offset = 198+8*index
    new = model[:offset] + replacement + model[offset+8:]
    check(len(new) == 1526 and new != model, "one distinct binary64 parameter")
    return new


def probes(binary, trained):
    from tests.test_hia_hcsn_full166_sequence import (
        SOURCE, VM_STEPS, VM_HEAP, VM_DEPTH, assemble_program, integration_fixture,
        frame, sizes, reference_sequence, _Machine, _Owner, _View,
    )
    checked = assemble_program(SOURCE.read_bytes())
    core = checked.as_dict()
    check(core["schema"] == "hepta.hia.program.v11" and core["module"] == "selfhost_elf", "Core")
    blocks = [b for f in core["functions"] for b in f["blocks"]]
    shape = {"functions": len(core["functions"]), "blocks": len(blocks),
             "operations": sum(len(b["ops"]) for b in blocks)}
    model, rows = integration_fixture(3)
    bias = intervention(model, 156, struct.pack("<d", 0.5))
    projected = intervention(model, 0, struct.pack("<d", 0.5))
    restored = intervention(projected, 0, model[198:206])
    check(restored == model, "restore checkpoint")
    runs, outputs = {}, {}
    for label, data in [("fixture", model), ("bias156", bias), ("projection0", projected),
                        ("restored", restored), *trained.items()]:
        packet = frame(data, rows, True)
        size, out_size, scratch = sizes(len(rows), True)
        check(len(packet) == size and packet[32:1558] == data, "wire")
        vm = _Machine(checked, VM_STEPS, VM_HEAP, None, VM_DEPTH)
        roots = [_Owner(-1, bytearray(packet)), _Owner(-2, bytearray(b"\xa5"*out_size)),
                 _Owner(-3, bytearray(b"\xcc"*scratch))]
        result = vm.invoke(core["functions"][0], [_View(root, i != 0) for i, root in enumerate(roots)])
        check(result[0] == 0 and bytes(roots[0].data) == packet, "ordinary return and immutable input")
        output = bytes(roots[1].data)
        check(output == reference_sequence(packet)["output"], "host word reference")
        resources = vm.resources()
        check(resources["live_bytes"] == resources["live_owners"] == resources["live_local_loans"] == 0
              and resources["owners_created"] == resources["owners_dropped"] == 57
              and resources["allocations"] == resources["frees"] == 56
              and resources["peak_bytes"] == 10144, "VM resource accounting")
        rust = subprocess.check_output([binary], input=packet)
        runs[label] = dict(model_sha256=digest(data), input_sha256=digest(packet),
                           vm_sha256=digest(output), vm_steps=vm.steps, vm_host_exact=True,
                           rust_comparison=compare(output, rust))
        outputs[label] = output
    impact = {k: changed(outputs["fixture"], outputs[k]) for k in ("bias156", "projection0", "restored")}
    check(sum(impact["bias156"].values()) == impact["bias156"]["logits"] == 1 and
          outputs["fixture"][3296:3304] != outputs["bias156"][3296:3304], "bias locality")
    check(all(impact["projection0"][key] for key in ("trace", "state", "features", "logits")),
          "no measured internal projection effect")
    check(outputs["restored"] == outputs["fixture"], "restore complete output")
    return dict(schema=core["schema"], module=core["module"], core_sha256=checked.sha256,
                **shape, steps_limit=VM_STEPS, heap_limit=VM_HEAP, depth_limit=VM_DEPTH,
                output_bytes=out_size, rows=len(rows), unique_rows=len({tuple(row) for row in rows}),
                unmodified_trained_exports=sorted(trained), model_parameters=166, runs=runs,
                changed_words_vs_fixture=impact, owners_created_per_run=57,
                live_owners_after_return=0, peak_owner_bytes_per_run=10144)


def main(hepta, neuron):
    check(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "use python -ISB")
    check(not any(k.startswith("HEPTA_HIA") for k in os.environ), "unexpected external HIA selectors")
    with tempfile.TemporaryDirectory(prefix="hia-v11-") as folder:
        tmp = Path(folder).resolve()
        binary, models, pins, adapter = setup(hepta, neuron, tmp)
        tests = test_upstream()
        observed = probes(binary, models)
        loaded = []
        for name, module in sys.modules.items():
            if name.split(".")[0] in ("hepta", "tools", "tests") and getattr(module, "__file__", None):
                path = str(Path(module.__file__).resolve().relative_to(tmp))
                verified(tmp / path, pins[path])
                loaded.append(path)
        check("hepta/hia_program_runtime.py" in loaded, "missing pinned VM")
    return dict(schema="research.hcsn.full166-v11-replay.1", hepta=HEPTA, hepta_private_ci=PRIVATE,
                source_list_sha256=MANIFEST, rust_reference_sha256=NEURON, adapter_sha256=adapter,
                python=sys.version.split()[0], rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
                loaded_project_modules=len(set(loaded)), upstream_tests=tests,
                passed=sum(r["passed"] for r in tests.values()), skipped=0, errors=0,
                observations=observed, hia_native_elf=False, full_golden_gate=False,
                trained_1495_gate=False, device_actions=0, publication=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hepta", type=Path)
    parser.add_argument("neuron", type=Path, help="the fixed hepta-private-ci/codex-rs/hepta-neuron directory")
    args = parser.parse_args()
    print(json.dumps(main(args.hepta, args.neuron), indent=2, sort_keys=True, allow_nan=False))
