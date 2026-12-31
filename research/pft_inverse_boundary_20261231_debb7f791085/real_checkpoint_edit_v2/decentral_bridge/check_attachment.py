"""Six small attachment checks; no model, cloud, or upstream qualification run."""
import argparse
import dataclasses
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys


def run(typed_source, output):
    root = Path(__file__).resolve().parent
    pins = json.loads((root/"references/SOURCE_MANIFEST.json").read_text())
    for item in pins:
        if item["path"].startswith("typed/"):
            raw = (typed_source/Path(item["path"]).name).read_bytes()
            if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
                raise ValueError("Typed source differs from the audited commit")
    sys.path[:0] = [str(root), str(typed_source)]
    import numpy as np
    from row_to_typed_data import array_digest, raw_reference, attach_data_stat
    from records import SharedBindings, DataPartition, DataContext
    from contexts import context_bytes
    from data_axis import verify_data_stat_source
    digest = lambda value: hashlib.sha256(value.encode()).hexdigest()
    binding = SharedBindings(**{
        field.name: 1 if field.name == "version" else digest("admitted-"+field.name)
        for field in dataclasses.fields(SharedBindings)})
    observation = np.array([[1., 0.], [0., 1.]], dtype=np.float64)
    target, weights = np.array([2., 3.]), np.array([.25, .25])
    identities = {name: array_digest(value) for name, value in
                  (("observation", observation), ("target", target), ("global_weights", weights))}
    raw_trace = {}
    raw = raw_reference(observation, target, weights, identities, raw_trace)
    context = DataContext(binding, ("z.0", "z.1"),
                          (DataPartition("worker.0.micro.0", ("obs.0", "obs.1"), raw[3]),),
                          Fraction(2), ((Fraction(1), Fraction(0)), (Fraction(0), Fraction(1))),
                          (Fraction(0), Fraction(0)))
    context_digest = hashlib.sha256(context_bytes(context, {})).hexdigest()
    stat_trace = {}
    stat = attach_data_stat(context, "worker.0.micro.0", raw, binding,
                            context_digest, ("obs.0", "obs.1"), stat_trace)
    verify_trace = {}
    verify_data_stat_source(context, stat, *raw[:3], verify_trace)
    assert stat.normal_matrix == ((Fraction(1, 4), Fraction(0)), (Fraction(0), Fraction(1, 4)))
    assert stat.normal_vector == (Fraction(1, 2), Fraction(3, 4)) and stat.constant == Fraction(13, 4)
    checks = [{"case": "exact_raw_attachment_and_source_recomputation", "passed": True}]

    def reject(name, call):
        try:
            call()
        except ValueError as error:
            checks.append({"case": name, "passed": True, "reason": str(error)})
            return
        raise AssertionError(name+" unexpectedly accepted")

    reject("unadmitted_global_weight_change", lambda: raw_reference(observation, target, 2*weights, identities, {}))
    changed = dataclasses.replace(context, binding=dataclasses.replace(binding, variable_metric=digest("different")))
    reject("shared_variable_metric_change", lambda: attach_data_stat(changed, "worker.0.micro.0", raw, binding, context_digest, ("obs.0", "obs.1"), {}))
    reject("observation_order_change", lambda: attach_data_stat(context, "worker.0.micro.0", raw, binding, context_digest, ("obs.1", "obs.0"), {}))
    wide, zero, one = np.zeros((1, 33)), np.zeros(1), np.ones(1)
    wide_ids = {name: array_digest(value) for name, value in
                (("observation", wide), ("target", zero), ("global_weights", one))}
    reject("primal_over_reference_limit", lambda: raw_reference(wide, zero, one, wide_ids, {}))
    reject("statistic_not_raw_source", lambda: attach_data_stat(context, "worker.0.micro.0", stat, binding, context_digest, ("obs.0", "obs.1"), {}))
    result = {"schema": "pft.row-typed-attachment-boundary-checks.v1",
              "scope": "six small new attachment checks; not upstream qualification, model or network benchmark",
              "checks": checks, "physical_workers_executed": 0, "model_calls": 0,
              "hia_binding_completed": False, "recreated_after_temporary_environment_reset": True,
              "trace": {"raw_conversion": raw_trace, "statistic_builder": stat_trace,
                        "independent_source_recomputation": verify_trace},
              "source_sha256": hashlib.sha256((root/"row_to_typed_data.py").read_bytes()).hexdigest()}
    output.write_text(json.dumps(result, indent=2)+"\n")
    return {"checks_passed": len(checks), "model_calls": 0, "physical_workers_executed": 0,
            "source_sha256": result["source_sha256"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--typed-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.typed_source.resolve(strict=True), args.output), indent=2))
