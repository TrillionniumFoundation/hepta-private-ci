"""Read-only saved-result audit: independent Fraction moments and sqrt containment.

No model, Torch, native ELF, gradient, or new scientific candidate is executed.
The private rational vector is checked for norm and its declared loss bound.
The actual W v equality was executed by the frozen matrix; this auditor does
not claim to recompute W v without having the actual W bytes locally.
"""
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
BETA = Fraction.from_float(.1)
TOL = 2.0 ** -40
ORDER = ["original_cached", "zero_output", "original_kernel_interface", "zero_kernel_interface", "identity_source"]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def rat(record):
    return Fraction(int(record["numerator"]), int(record["denominator"]))


def bits(values):
    return struct.pack("<%sd" % len(values), *values)


def quality(record, parent):
    left, right = map(rat, record["rounded_terminal_objective"]["interval"])
    pleft, pright = map(rat, parent["rounded_terminal_objective"]["interval"])
    return left - pright, right - pleft


def main():
    raw = (HERE / "RESULT.original.json").read_bytes()
    assert digest(raw) == "a579da207348ac2d86e8af1c209370f3f3fdd23b7e37d6b51f2536428dd89a1d"
    result = json.loads(raw)
    protocol_raw = (HERE / "PROTOCOL.declared.public.json").read_bytes()
    protocol = json.loads(protocol_raw)
    assert digest(protocol_raw) == result["protocol_sha256"]
    for name, pin in protocol["sources"].items():
        value = (HERE / name).read_bytes()
        assert len(value) == pin["bytes"] and digest(value) == pin["sha256"]
    c_raw = (HERE.parent / "speech_stage_c/RESULT.original.json").read_bytes()
    assert digest(c_raw) == result["stage_C_result"]["sha256"]
    c = json.loads(c_raw)
    assert result["status"] == "COMPLETED_FIXED_FIVE_REPRESENTATION_CONTROLS"
    assert all(result[k] for k in ["all_before_after_identities_pass", "all_projection_controls_pass", "execution_completed", "global_Torch_RNG_unchanged", "matrix_completed", "self_reconstruction_source_equals_target"])
    assert result["identities_before"] == result["identities_after"] and len(result["identities_before"]) == 66
    assert all(result[k] == 0 for k in ["gradient_calls", "new_Predictor_calls", "new_samples", "original_checkpoint_files_written", "parameter_writes"])
    assert result["validation_or_test_used"] is False and result["weight_learning_claimed"] is False
    assert result["counts"] == {"cached_Tanh_batches": 32, "capture_loads": 4, "checkpoint_loads": 4,
        "context_SVDs": 2, "exact_kernel_certificates": 4, "floating_pair_projection_calls": 4,
        "frame_projection_SVDs": 152, "hidden_SVDs": 4, "quality_evaluations": 20, "terminal_batches": 160}
    readbacks = json.loads((HERE / "IMAGE_Y_READBACK.private.json").read_bytes())
    rows = []
    for arm, old_arm, image_receipt in zip(result["arms"], c["arms"], readbacks):
        assert arm["arm"] == old_arm["arm"] == image_receipt["arm"]
        assert arm["original_generation"] == old_arm["original_generation"]
        assert all(arm[k] for k in ["all_originals_unchanged", "all_projection_controls_pass", "baseline_full_model_bits_verified", "identity_source_MSE_exact_zero"])
        assert [m["method"] for m in arm["methods"]] == ORDER
        methods = {m["method"]: m for m in arm["methods"]}
        for key, old_key in [("original_cached", "unchanged"), ("zero_output", "zero_endpoint")]:
            previous = next(m for m in old_arm["methods"] if m["method"] == old_key)
            for field in ("MSE", "Y", "MSE_identity", "Y_identity", "rounded_terminal_objective"):
                assert methods[key][field] == previous[field]
        assert methods["original_cached"]["reconstruction"] == old_arm["methods"][0]["reconstruction"]
        image_raw = (HERE / "private" / ("IMAGE_Y." + arm["arm"] + ".f64le")).read_bytes()
        assert len(image_raw) == 512 and digest(image_raw) == image_receipt["read"]["chunk_sha256"]
        image_values = [Fraction.from_float(v) for v in struct.unpack("<64d", image_raw)]
        for method in arm["methods"]:
            assert len(method["MSE"]) == len(method["Y"]) == 64
            assert all(math.isfinite(v) and v >= 0 for v in method["MSE"])
            assert bits([-.25 - .5 * v for v in method["MSE"]]) == bits(method["Y"])
            for key in ("MSE", "Y"):
                assert digest(bits(method[key])) == method[key + "_identity"]["sha256"]
            assert abs(math.fsum(method["MSE"]) / 64 - method["mean_MSE"]) < 1e-17
            values = image_values + [Fraction.from_float(v) for v in method["Y"]]
            mean = sum(values) / 128
            variance = sum(v * v for v in values) / 128 - mean * mean
            objective = method["rounded_terminal_objective"]
            assert mean == rat(objective["mean"]) and variance == rat(objective["variance"])
            assert digest(image_raw + bits(method["Y"])) == objective["terminal_bytes_sha256"]
            lower, upper = map(rat, objective["interval"])
            assert lower <= upper
            # Invert the recorded F interval into a root interval, then square.
            # This does not reuse the production isqrt/floor algorithm.
            root_low, root_high = (mean + BETA - upper) / BETA, (mean + BETA - lower) / BETA
            assert 1 <= root_low <= root_high
            assert root_low ** 2 <= 1 + variance <= root_high ** 2
            assert root_high - root_low <= Fraction(1, 1 << 128)
            if method["method"] != "original_cached":
                expected = quality(method, methods["original_cached"])
                assert tuple(map(rat, method["quality_vs_original"]["interval"])) == expected
                assert expected[0] > 0 and method["quality_vs_original"]["decision"] == "NONDEGRADING"
        assert all(v == 0 for v in methods["identity_source"]["MSE"])
        for control in arm["numerical_interface_controls"]:
            candidate, parent = (methods[control[k]] for k in ("candidate", "parent"))
            increases = [x - y for x, y in zip(candidate["MSE"], parent["MSE"])]
            assert max(increases) == control["max_MSE_increase"] < 0
            assert tuple(map(rat, control["rounded_NDU_difference"]["interval"])) == quality(candidate, parent)
            assert quality(candidate, parent)[0] > 0
        energy = arm["energy_decomposition"]
        t, p, cross = (energy[key] for key in ("target_energy_by_row", "prediction_energy_by_row", "cross_by_row"))
        assert t == methods["zero_output"]["MSE"]
        residual = max(abs(a + b - 2*c - d) for a,b,c,d in zip(t,p,cross,methods["original_cached"]["MSE"]))
        assert residual <= TOL
        assert energy["mean_prediction_energy"] > 2 * energy["mean_cross_term"]
        projections = arm["interface"]["projections"]
        assert len(projections) == 38
        for declaration in projections:
            n = declaration["valid_frame_samples"]
            tau = max(32,n) * (2.0 ** -52) * declaration["singular_values"][0]
            assert tau == declaration["rank_threshold"]
            assert sum(s > tau for s in declaration["singular_values"]) == declaration["rank"] == min(32,n)
            assert not any(tau/16 <= s <= tau*16 for s in declaration["singular_values"])
            assert declaration["nullity"] == n - declaration["rank"]
            assert max(declaration[k] for k in ("symmetry_inf","idempotence_inf","normalized_kernel_inf")) <= TOL
        assert arm["interface"]["padding_excluded_from_every_projection"]
        assert arm["interface"]["null_source_clipped_coordinates"] == arm["interface"]["repaired_clipped_coordinates"] == 0
        witness_pin = arm["exact_kernel_witness_file"]
        witness_raw = (HERE / "private" / witness_pin["file"]).read_bytes()
        assert len(witness_raw) == witness_pin["bytes"] and digest(witness_raw) == witness_pin["sha256"]
        witness = json.loads(witness_raw)
        assert {k:v for k,v in witness.items() if k != "vector"} == arm["exact_kernel_witness"]
        vector = list(map(rat, witness["vector"]))
        assert len(vector) == 64 and max(map(abs, vector)) == Fraction(1,4)
        assert all(v == 0 for v in vector[33:])
        lower_bound = sum(v*v for v in vector) / 64
        assert lower_bound == rat(witness["average_pair_MSE_lower_bound"]) > 0
        assert digest(bits([float(v) for v in vector])) == witness["rounded_vector_sha256"]
        assert witness["floating_pair_projection_equal_bits"] is False
        assert witness["complete_Predictor_called_for_constructed_pair"] is False
        assert witness["PCM_grid_membership_checked"] is False
        assert witness["weight_sha256"] == old_arm["original_parameter_ids"]["speech.stem.input_projection.weight"]["sha256"]
        m = {key:value["mean_MSE"] for key,value in methods.items()}
        rows.append({"arm":arm["arm"],"mean_MSE":m,"original_interface_relative_MSE_reduction":1-m["original_kernel_interface"]/m["original_cached"],
            "zero_interface_relative_MSE_reduction_vs_zero":1-m["zero_kernel_interface"]/m["zero_output"],
            "zero_interface_relative_MSE_reduction_vs_original":1-m["zero_kernel_interface"]/m["original_cached"],
            "output_target_cosine":energy["aggregate_output_target_cosine"],"vector_pair_bound":float(lower_bound),
            "new_learned_semantics_claimed":False})
    review = {"schema":"hepta.speech-representation.saved-result-review.v1","status":"PASSED",
        "result_sha256":digest(raw),"source_and_C_bits_checked":True,"original_identity_records_unchanged":66,
        "independent_joint_128_row_moment_and_sqrt_enclosures":20,"per_sample_nondegradation_comparisons":512,
        "private_vector_files_verified":4,"independent_vector_norm_and_pair_bound_verified":4,
        "actual_Wv_independently_recomputed_locally":False,
        "Wv_scope":"exact residual zero was computed by frozen executed code on actual checkpoint W; saved-result audit checks source binding, vector bytes, norm and loss bound",
        "new_model_calls":0,"new_gradients":0,"new_native_calls":0,"rows":rows}
    with (HERE / "COMPLETED_RESULT_REVIEW.json").open("x") as stream:
        json.dump(review,stream,sort_keys=True,indent=2);stream.write("\n")
    print(json.dumps(review,sort_keys=True))


if __name__ == "__main__":
    main()
