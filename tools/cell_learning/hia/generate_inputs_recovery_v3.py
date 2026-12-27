"""Recovery v3: rebuild fixed HIA Core and recheck immutable rows with transport.py.

The original generate_inputs.py was lost with the ephemeral workspace. This is
new source, not a claimed byte-for-byte recovery of that original generator.
It never regenerates or rewrites the original 62-case workload fixture.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import sys

Q = 1 << 24
L = 8 * Q
U64 = 1 << 64
REFERENCE_SHA256 = "0ae903bfe7e09b018c714a9d5f1dcd9869c8d5811151f10b8de37ca35c0556ce"
ORIGINAL_SOURCE_SHA256 = "a3c34f2523160d00be33b55792123b5854ea1a9f6ad24604b3196ae4bdd581d2"
ORIGINAL_WORKLOAD_SHA256 = "6aa3fb69886a242698934b25a6a9b3a4707a75d4ef67d35237c0f373b865e885"


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def create(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("refuse to replace different evidence: " + str(path))
    else:
        with path.open("xb") as stream:
            stream.write(raw)


def load_reference(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != REFERENCE_SHA256:
        raise ValueError("frozen transport source SHA256 mismatch")
    spec = importlib.util.spec_from_file_location("hia_frozen_transport_v3", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def make_core():
    operations = []
    def op(name, opcode, arguments=(), value=None, kind="u64"):
        operations.append(dict(op=opcode, args=list(arguments),
                               attrs={} if value is None else dict(value=value),
                               out=[dict(name=name, type=kind)]))
    for name, value in (("wire_max", 2*L), ("limit", L), ("c0", 3*Q//2),
                        ("c1", Q//4), ("offset", (3*Q//2-Q//4)*L-Q*Q//8),
                        ("shift", 24)):
        op(name, "const", value=value)
    op("guard_x", "int.sub.checked", ("wire_max", "ux"))
    op("guard_y", "int.sub.checked", ("wire_max", "uy"))
    op("positive", "int.mul.checked", ("c0", "ux"))
    op("negative_term", "int.mul.checked", ("c1", "uy"))
    op("negative", "int.add.checked", ("negative_term", "offset"))
    op("nonnegative", "compare.ge", ("positive", "negative"), kind="bool")
    op("positive_difference", "int.sub.wrap", ("positive", "negative"))
    op("negative_difference", "int.sub.wrap", ("negative", "positive"))
    op("magnitude", "select", ("nonnegative", "positive_difference", "negative_difference"))
    op("truncated_magnitude", "int.shr.checked", ("magnitude", "shift"))
    op("guard_output", "int.sub.checked", ("limit", "truncated_magnitude"))
    op("positive_result", "int.add.wrap", ("limit", "truncated_magnitude"))
    op("negative_result", "int.sub.wrap", ("limit", "truncated_magnitude"))
    op("wire_result", "select", ("nonnegative", "positive_result", "negative_result"))
    parameters = [dict(name=name, type="u64") for name in ("ux", "uy")]
    block = dict(id="entry", params=parameters, ops=operations,
                 term=dict(op="ret", values=["wire_result"]))
    function = dict(name="affine_row", params=parameters, returns=["u64"],
                    effects=["trap"], entry="entry", blocks=[block])
    return dict(schema="hepta.hia.program.v8", module="cell_q24_affine_row_v1",
                functions=[function])


def integer_oracle(arguments):
    if len(arguments) != 2 or any(type(v) is not int or not 0 <= v < U64 for v in arguments):
        raise ValueError("two exact u64 wire integers required")
    if any(value > 2*L for value in arguments):
        return dict(status="trapped")
    x, y = (value-L for value in arguments)
    dot = (3*Q//2)*x - (Q//4)*y + Q*Q//8
    magnitude = abs(dot)//Q
    result = magnitude if dot >= 0 else -magnitude
    if abs(result) > L:
        return dict(status="trapped")
    return dict(status="returned", values=[result+L])


def reference_oracle(module, adapter, arguments):
    signed_wire = [v if v < (1 << 63) else v-U64 for v in arguments]
    row = ("probe", tuple(v-L for v in signed_wire), (0,))
    try:
        output = module.transform_rows_q24((row,), adapter)
    except ValueError:
        return dict(status="trapped")
    return dict(status="returned", values=[output[0][1][0]+L])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--transport", type=Path)
    args = parser.parse_args()
    root = args.root
    src = root/"tools/cell_learning/hia"
    evidence = root/"research/cell_federation/hia_transport/recovery_v3"
    transport_path = args.transport or root/"tools/cell_learning/transport.py"
    module = load_reference(transport_path)
    fields = dict(schema="fixed-two-scalar", normalization="Q24",
                  target_units="oracle", objective="squared-error",
                  action_ids=("oracle",), generation=0)
    source = module.FeatureContract(encoder="hia-fixed-source-v1", width=2, **fields)
    target = module.FeatureContract(encoder="hia-fixed-target-v1", width=1, **fields)
    adapter = module.AffineAdapter(source, target,
        ((3*Q//2, 0), (-Q//4, 0), (Q//8, Q)), "explicit-known-affine-map")
    core = (src/"affine_row.core.json").read_bytes()
    original = (src/"workload.json").read_bytes()
    assert hashlib.sha256(core).hexdigest() == ORIGINAL_SOURCE_SHA256
    assert hashlib.sha256(original).hexdigest() == ORIGINAL_WORKLOAD_SHA256
    assert canonical(make_core()) == core
    workload = json.loads(original)
    assert len(workload["cases"]) == 62
    counts = dict(returned=0, trapped=0)
    maximum_wire_indices = []
    rows = []
    for index, case in enumerate(workload["cases"]):
        assert case["function"] == "affine_row"
        raw = case["arguments"]
        expected = integer_oracle(raw)
        assert reference_oracle(module, adapter, raw) == expected == case["expected"]
        counts[expected["status"]] += 1
        if U64-1 in raw:
            maximum_wire_indices.append(index)
            assert expected["status"] == "trapped"
        rows.append(dict(index=index, arguments=raw, expected=expected))
    assert counts == dict(returned=46, trapped=16)
    assert len(maximum_wire_indices) == 2

    extra = []
    labels = []
    for label, x in (("positive-both-inputs-out-of-range", L+1),
                     ("negative-both-inputs-out-of-range", -L-1),
                     ("valid-cancellation-control", Q)):
        y = 6*x
        wire = [(x+L) % U64, (y+L) % U64]
        expected = integer_oracle(wire)
        assert reference_oracle(module, adapter, wire) == expected
        dot_without_guards = (3*Q//2)*x - (Q//4)*y + Q*Q//8
        assert dot_without_guards//Q == Q//8
        extra.append(dict(function="affine_row", arguments=wire, expected=expected))
        labels.append(dict(label=label, x_q24=x, y_q24=y, arguments=wire,
                           output_without_input_guards_q24=Q//8,
                           expected=expected))
    assert [case["expected"]["status"] for case in extra] == ["trapped", "trapped", "returned"]
    extra_workload = dict(schema=workload["schema"], warmup_iterations=0, repetitions=1, cases=extra)
    extra_raw = canonical(extra_workload)
    create(src/"cancellation_workload.v3.json", extra_raw)
    report = dict(schema="hepta.cell-affine.recovery-oracle.v3",
        recovery_generator="new source after ephemeral-workspace loss",
        original_generator_recovered=False,
        transport_source_sha256=REFERENCE_SHA256,
        original_source_sha256=ORIGINAL_SOURCE_SHA256,
        original_workload_sha256=ORIGINAL_WORKLOAD_SHA256,
        original_counts=counts, original_rows=rows,
        u64_max_wire_indices=maximum_wire_indices,
        regenerated_core_exact_match=True,
        cancellation_workload_sha256=hashlib.sha256(extra_raw).hexdigest(),
        cancellation_cases=labels, native_execution_in_this_script=False)
    create(evidence/"ORACLE_RECHECK.json", canonical(report))
    print(json.dumps(dict(original_counts=counts, u64_max_wire_indices=maximum_wire_indices,
        original_core_exact_match=True, reference_sha256=REFERENCE_SHA256,
        extra_workload_sha256=report["cancellation_workload_sha256"],
        extra_workload_utf8=extra_raw.decode()), sort_keys=True))


if __name__ == "__main__":
    main()
