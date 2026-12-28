"""Independently verify a fixed local-field fit artifact; never fit or call a model."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np

PINS = {
    "parent": "cf5231e13ba4278741b7c5550474f36a302eaf1730f5a8f2084aa1b46450d3bc",
    "candidate": "14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c",
    "result": "dd658e7898789dbd41f9520c68f911b0485ebe6a642b16a10bf782dc0ed2f256",
    "platform": "5e1a32cdb2feefdd8ac5b40b5f118cfd8a10a6714974375c730062ba7f86eda1",
    "task": "fa86ee8d9bedd3a8d5cbf8d82d848ea52d42ed0e4ce3423aa89079ac3378e6c4",
    "manifest": "118e4014a0d96d51007aab43ed102ee9e7e319fe228af03e118159ecb996c4da",
}
MEMBERS = ("centers", "radii2", "labels", "amplitudes", "ideal_amplitudes",
    "norms2", "margins", "old_targets", "prompt", "targets",
    "teacher_nearest_d2_lower", "protection_nearest_d2_lower")
PARENT_MEMBERS = ("teacher_hidden", "protection_hidden", "teacher_selected_logits",
    "teacher_frozen_logmass", "teacher_labels", "writable", "prompt", "targets")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_record(x):
    return dict(shape=list(x.shape), dtype=str(x.dtype),
                sha256=hashlib.sha256(x.tobytes(order="C")).hexdigest())


def exact_rows(a):
    result = []
    for row in a:
        values = []
        for x in row:
            numerator, denominator = float(x).as_integer_ratio()
            assert (1 << 149) % denominator == 0
            values.append(numerator*((1 << 149)//denominator))
        result.append(values)
    return result


def squared_distance(a, b):
    return sum((x-y)*(x-y) for x, y in zip(a, b))


def lse(values):
    values = [float(x) for x in values]
    maximum = max(values)
    return maximum + math.log(math.fsum(math.exp(x-maximum) for x in values))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--study-root", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    start = time.monotonic()
    study = args.study_root
    local = study/"local_parameter_field_v1"
    cloud = local/"cloud_fit_v1/run_v1"
    paths = dict(parent=study/"fresh64/actual_v1/PARENT_STATISTICS.npz",
        candidate=cloud/"FIELD.npz", result=cloud/"RESULTS.json",
        platform=cloud/"PLATFORM_RECEIPT.json", task=cloud/"TASK_RECEIPT.json",
        manifest=local/"SOURCE_MANIFEST.json")
    checks = []
    def check(name, value):
        checks.append(dict(name=name, passed=bool(value)))
        if not value:
            raise ValueError("independent fit check failed: "+name)
    def close(name, a, b):
        check(name, np.allclose(a, b, rtol=2e-12, atol=5e-12))
    identities = {}
    for key, path in paths.items():
        identities[key] = dict(bytes=path.stat().st_size, sha256=sha(path))
        check(key+".sha256", identities[key]["sha256"] == PINS[key])
    report = json.loads(paths["result"].read_text())
    platform = json.loads(paths["platform"].read_text())
    task = json.loads(paths["task"].read_text())
    manifest = json.loads(paths["manifest"].read_text())
    for name, expected in manifest["source_sha256"].items():
        check("source."+name, sha(local/name) == expected)
    protocol = json.loads((local/"PROTOCOL.json").read_text())
    with np.load(paths["candidate"], allow_pickle=False) as a:
        check("candidate.member_set", set(a.files) == set(MEMBERS))
        field = {name:a[name].copy() for name in MEMBERS}
    with np.load(paths["parent"], allow_pickle=False) as a:
        parent = {name:a[name].copy() for name in PARENT_MEMBERS}
    for name, value in field.items():
        check("candidate."+name+".finite", np.isfinite(value).all())
    for name, other in (("centers","teacher_hidden"), ("labels","teacher_labels"),
                        ("prompt","prompt"), ("targets","targets")):
        check("candidate."+name+".parent_identity",
              array_record(field[name]) == array_record(parent[other]))
    check("shape.centers", field["centers"].shape == (33,128) and field["centers"].dtype == np.float32)
    check("shape.protection", parent["protection_hidden"].shape == (16,128) and parent["protection_hidden"].dtype == np.float32)
    for name in MEMBERS:
        if name not in ("centers", "prompt"):
            check("shape."+name, field[name].shape == (33,))
    for name in ("radii2", "amplitudes", "ideal_amplitudes", "norms2", "margins",
                 "old_targets", "teacher_nearest_d2_lower", "protection_nearest_d2_lower"):
        check("dtype."+name, field[name].dtype == np.float64)
    check("positive_parameters", np.all(field["radii2"]>0) and np.all(field["amplitudes"]>=0)
          and np.all(field["ideal_amplitudes"]>=0) and np.all(field["norms2"]>0))
    ec, ep = exact_rows(field["centers"]), exact_rows(parent["protection_hidden"])
    geo = []
    for i, center in enumerate(ec):
        td = min(squared_distance(center, row) for j,row in enumerate(ec) if j != i)
        pd = min(squared_distance(center, row) for row in ep)
        check("geometry.noncollision."+str(i), td > 0 and pd > 0)
        exact_radius = min(Fraction(td, 9*(1<<298)), Fraction(pd, 4*(1<<298)))
        for key, exact in (("radii2", exact_radius),
                          ("teacher_nearest_d2_lower", Fraction(td,1<<298)),
                          ("protection_nearest_d2_lower", Fraction(pd,1<<298))):
            value = float(field[key][i])
            check("geometry.downward_floor."+key+"."+str(i),
                Fraction.from_float(value) <= exact < Fraction.from_float(math.nextafter(value, math.inf)))
        geo.append(dict(center=i, exact_nearest_teacher_numerator=str(td),
            exact_nearest_protection_numerator=str(pd), squared_distance_denominator_power=298))
    c = field["centers"].astype(np.float64)
    q = np.sum(c*c, axis=1, dtype=np.float64)
    close("norms2.recomputed", q, field["norms2"])
    q = field["norms2"]
    writable = parent["writable"]
    positions = np.searchsorted(writable, parent["teacher_labels"])
    check("teacher.labels_writable", np.array_equal(writable[positions], parent["teacher_labels"]))
    selected = parent["teacher_selected_logits"].astype(np.float64)
    target = selected[np.arange(33),positions]
    check("target_logits.identity", np.array_equal(target,field["old_targets"]))
    margins = np.array([lse([selected[i,j] for j in range(len(writable)) if j != positions[i]]
        + [parent["teacher_frozen_logmass"][i]])-target[i] for i in range(33)])
    close("margins.full_vocabulary_recomputed", margins, field["margins"])
    ideal, rounded = field["ideal_amplitudes"], field["amplitudes"]
    desired = target+ideal
    ceil32 = desired.astype(np.float32)
    for i in range(33):
        if float(ceil32[i]) < desired[i]:
            ceil32[i] = np.nextafter(ceil32[i], np.float32(np.inf))
    expected = ceil32.astype(np.float64)-target
    check("rounding.deployed_amplitudes", array_record(expected) == array_record(rounded))
    check("rounding.upward", np.all(rounded >= ideal))
    loss = float(np.logaddexp(0., margins-rounded).sum())
    ideal_loss = float(np.logaddexp(0., margins-ideal).sum())
    alpha = -math.log(protocol["design_path_probability"])-protocol["loss_reserve"]
    check("rounded_primal.reserved_alpha", loss <= alpha)
    check("rounded_primal.design_probability", math.exp(-loss) >= protocol["design_path_probability"])
    multiplier = float(report["multiplier"])
    check("dual.multiplier_nonnegative_finite", math.isfinite(multiplier) and multiplier >= 0)
    sigmoid = np.array([1/(1+math.exp(-x)) if x >= 0 else
                       math.exp(x)/(1+math.exp(x)) for x in margins-ideal])
    residual = ideal/q-multiplier*sigmoid
    energy = .5*math.fsum(float(a*a/b) for a,b in zip(ideal,q))
    deployed_energy = .5*math.fsum(float(a*a/b) for a,b in zip(rounded,q))
    residual_term = .5*math.fsum(float(b*r*r) for b,r in zip(q,residual))
    lower = energy+multiplier*(ideal_loss-alpha)-residual_term
    gap, deployed_gap = energy-lower, deployed_energy-lower
    check("dual.stationarity_tolerance", np.max(np.abs(residual)) <= 1e-10)
    check("dual.ideal_gap_tolerance", -1e-12 <= gap <= 1e-10)
    for key,value in (("alpha",alpha), ("rounded_loss",loss), ("ideal_loss",ideal_loss),
        ("cached_path_probability",math.exp(-loss)), ("ideal_coefficient_energy",energy),
        ("rounded_coefficient_energy",deployed_energy), ("floating_dual_lower",lower),
        ("floating_dual_gap",gap), ("max_stationarity_residual",float(np.max(np.abs(residual)))),
        ("max_upward_logit_rounding",float(np.max(rounded-ideal))),
        ("radii2_min",float(field["radii2"].min())), ("radii2_max",float(field["radii2"].max()))):
        close("reported."+key,value,report[key])
    for prefix,h in (("teacher",c), ("protection",parent["protection_hidden"].astype(np.float64))):
        d2 = np.sum((h[:,None,:]-c[None,:,:])**2,axis=2,dtype=np.float64)
        active = d2 < field["radii2"][None,:]
        check(prefix+".support", np.array_equal(active,np.eye(33,dtype=bool)) if prefix=="teacher" else not active.any())
    diag_ratios = np.sum(c*c,axis=1,dtype=np.float64)/np.sum(c*c,axis=1,dtype=np.float64)
    check("center.correction_exact_amplitude", np.array_equal(rounded*diag_ratios,rounded))
    actual_selected = parent["teacher_selected_logits"].copy()
    actual_selected[np.arange(33),positions] = (target+rounded).astype(np.float32)
    full_losses = np.array([lse(list(actual_selected[i].astype(float))
        +[parent["teacher_frozen_logmass"][i]])-float(actual_selected[i,positions[i]]) for i in range(33)])
    close("actual_center_F32.full_vocab_loss", float(full_losses.sum()), loss)
    check("cached_check_flags", report["all_cached_checks"] is True and all(report["checks"].values()))
    check("task.one_fit_no_model", task["fit_attempts"]==1 and task["model_calls"]==0 and task["third_panel_reads"]==0)
    check("provider_failure_preserved", platform["outcome"]["provider_terminal_state"]=="failed"
          and platform["cloud_provider_success_claimed"] is False
          and platform["after_input_bytes_unchanged"] is None
          and platform["input_verification"]["state"]=="not_confirmed")
    check("inputs_unchanged_during_this_review", all(sha(paths[k])==v["sha256"] for k,v in identities.items()))
    result = dict(schema="pft.local-field.independent-fixed-fit-review.v1",
        verification_passed=all(c["passed"] for c in checks), checks=checks, check_count=len(checks),
        input_identities=identities, candidate_arrays={k:array_record(v) for k,v in field.items()},
        exact_geometry=geo, exact_geometry_scope="Stored F32 real geometry and exact downward F64 radii; not a uniform floating runtime proof.",
        recomputed=dict(ideal_energy=energy, rounded_energy=deployed_energy,
            ideal_loss=ideal_loss, rounded_loss=loss, reserved_alpha=alpha,
            cached_probability=math.exp(-loss), floating_dual_lower=lower,
            ideal_primal_minus_lower=gap, rounded_primal_minus_lower=deployed_gap,
            rounded_gap_over_lower=deployed_gap/lower,
            max_stationarity_residual=float(np.max(np.abs(residual))),
            maximum_upward_amplitude=float(np.max(rounded-ideal))),
        provider_state=platform["outcome"], provider_success_claimed=False,
        post_input_identity=platform["input_verification"],
        missing_expected_artifacts=platform["missing_expected_artifacts"],
        failure_cause_confirmed=platform["postcondition_failure_cause_confirmed"],
        source_manifest_sha256=PINS["manifest"],
        model_calls=0, candidate_fits=0, changed_candidate_arrays=0, third_panel_reads=0,
        arithmetic_scope="Ordinary F64 primal/dual diagnostic without interval enclosure; only dyadic geometry is exact.",
        wall_seconds=time.monotonic()-start)
    raw=json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        with args.output.open("x",encoding="utf-8") as stream:stream.write(raw)
    print(raw)


if __name__ == "__main__":
    main()
