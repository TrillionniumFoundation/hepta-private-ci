"""Integer/Fraction verification; no NumPy, float, log, exp or model import."""
import argparse
import ast
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import time
import zipfile

PARENT_SHA = "cf5231e13ba4278741b7c5550474f36a302eaf1730f5a8f2084aa1b46450d3bc"
SEAL_SHA = "06a2484e613d533c1e82ea7d3dd4f96993f42e58ea70fe30a2e634387e5971eb"
SHAPES = {"protection_hidden": (16, 128), "calibration_hidden": (64, 128),
          "transfer_hidden": (32, 128), "fresh64_hidden": (64, 128),
          "teacher_hidden": (33, 128), "teacher_selected_logits": (33, 28),
          "targets": (33,), "writable": (28,)}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path, decimal_fractions=False):
    def unique(items):
        value = {}
        for key, item in items:
            require(key not in value, "duplicate JSON member")
            value[key] = item
        return value
    def nonfinite(_value):
        raise ValueError("nonfinite JSON constant")
    kwargs = {"object_pairs_hook": unique, "parse_constant": nonfinite}
    kwargs["parse_float"] = Fraction
    return json.loads(Path(path).read_text(), **kwargs)


def dyadic32(bits):
    """Exact IEEE binary32 numerator / 2**exponent."""
    exponent, mantissa = (bits >> 23) & 255, bits & ((1 << 23)-1)
    require(exponent != 255, "nonfinite stored F32")
    numerator = mantissa if exponent == 0 else (1 << 23)+mantissa
    power = -149 if exponent == 0 else exponent-150
    if bits >> 31:
        numerator = -numerator
    if numerator == 0:
        return 0, 0
    if power >= 0:
        return numerator << power, 0
    denominator_exponent = -power
    while denominator_exponent and numerator % 2 == 0:
        numerator //= 2
        denominator_exponent -= 1
    return numerator, denominator_exponent


def binary64_fraction(bits):
    exponent, mantissa = (bits >> 52) & 2047, bits & ((1 << 52)-1)
    require(0 < bits < (2047 << 52), "positive finite binary64 bits required")
    numerator = mantissa if exponent == 0 else (1 << 52)+mantissa
    power = -1074 if exponent == 0 else exponent-1075
    return Fraction(numerator << power, 1) if power >= 0 else Fraction(numerator, 1 << -power)


def nearest_binary64(decimal_value, hexadecimal):
    require(isinstance(hexadecimal, str) and len(hexadecimal) == 16, "binary64 hex width")
    bits = int(hexadecimal, 16)
    current = binary64_fraction(bits)
    low = (binary64_fraction(bits-1)+current)/2
    high = (current+binary64_fraction(bits+1))/2
    require(low <= decimal_value <= high, "binary64 is not nearest to protocol decimal")
    require(decimal_value not in (low, high) or bits % 2 == 0, "binary64 ties-to-even mismatch")
    return current


def npy_members(path):
    """Read the bound arrays with standard-library NPY parsing."""
    arrays, identities = {}, {}
    with zipfile.ZipFile(path) as archive:
        require(len(archive.namelist()) == len(set(archive.namelist())), "duplicate NPZ member")
        for name, shape in SHAPES.items():
            info = archive.getinfo(name+".npy")
            require(info.file_size < 1024*1024, "unexpected large fixed array")
            raw = archive.read(info)
            require(raw[:6] == b"\x93NUMPY", "NPY magic differs")
            major, minor = raw[6], raw[7]
            require((major, minor) in ((1, 0), (2, 0), (3, 0)), "NPY version unsupported")
            width = 2 if major == 1 else 4
            header_length = int.from_bytes(raw[8:8+width], "little")
            offset = 8+width+header_length
            metadata = ast.literal_eval(raw[8+width:offset].decode("utf-8"))
            require(metadata["shape"] == shape and metadata["fortran_order"] is False,
                    "fixed C-order array shape differs: "+name)
            dtype = "<i8" if name in ("targets", "writable") else "<f4"
            require(metadata["descr"] == dtype, "fixed array dtype differs: "+name)
            count = 1
            for dimension in shape:
                count *= dimension
            data = raw[offset:]
            require(len(data) == count*(8 if dtype == "<i8" else 4), "NPY payload size differs")
            words = [item[0] for item in struct.iter_unpack("<q" if dtype == "<i8" else "<I", data)]
            values = words if dtype == "<i8" else [dyadic32(word) for word in words]
            arrays[name] = values if len(shape) == 1 else [values[i*shape[1]:(i+1)*shape[1]] for i in range(shape[0])]
            identities[name] = {"shape": list(shape), "dtype": dtype,
                "raw_c_order_sha256": hashlib.sha256(data).hexdigest(),
                "interpretation": "signed integer" if dtype == "<i8" else "exact stored IEEE binary32 rational"}
    return arrays, identities


def fraction_record(value, digits=18):
    """Every decimal display is a downward truncation by integer division."""
    value = Fraction(value)
    scale = 10**digits
    floor = value.numerator*scale//value.denominator
    sign = "-" if floor < 0 else ""
    whole, tail = divmod(abs(floor), scale)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "decimal_floor": sign+str(whole)+"."+str(tail).zfill(digits),
            "decimal_digits": digits, "decimal_is_exact_downward_truncation": True}


def matrix_proof(M, h, selected, a_num, a_bits, B_num, b_bits):
    """Integer residuals, then one rational Neumann bound; no matrix inversion."""
    rows, dimension = len(M), len(h)
    require(rows == 176 and dimension == 128, "fixed dimensions differ")
    require(type(a_bits) is int and type(b_bits) is int and 0 <= a_bits <= 80 and 0 <= b_bits <= 80,
            "bounded dyadic exponents required")
    require(len(selected) == dimension and all(type(i) is int and 0 <= i < rows for i in selected)
            and len(set(selected)) == dimension, "128 unique selected rows required")
    require(len(a_num) == rows and all(type(x) is int and x.bit_length() <= 256 for x in a_num),
            "bounded integer coefficient witness required")
    require(len(B_num) == dimension and all(len(row) == dimension for row in B_num)
            and all(type(x) is int and x.bit_length() <= 256 for row in B_num for x in row),
            "bounded integer inverse witness required")
    exponent = max(power for row in M+[h] for _, power in row)
    integers = [[number << (exponent-power) for number, power in row] for row in M]
    h_integer = [number << (exponent-power) for number, power in h]
    denominator = 1 << (exponent+b_bits)
    rho_numerator = 0
    selected_rows = [integers[index] for index in selected]
    for i, inverse_row in enumerate(B_num):
        row_sum = 0
        for j, source_row in enumerate(selected_rows):
            product = sum(b*x for b, x in zip(inverse_row, source_row))
            row_sum += abs((denominator if i == j else 0)-product)
        rho_numerator = max(rho_numerator, row_sum)
    require(rho_numerator < denominator, "Neumann norm is not strictly below one")
    residual = [(x << a_bits)-sum(row[j]*a for row, a in zip(integers, a_num))
                for j, x in enumerate(h_integer)]
    transformed = [sum(b*r for b, r in zip(row, residual)) for row in B_num]
    transformed_max = max(abs(x) for x in transformed)
    remaining = denominator-rho_numerator
    coefficient_denominator = (1 << a_bits)*remaining
    selected_set = set(selected)
    upper = [abs(a)*remaining+(transformed_max if i in selected_set else 0)
             for i, a in enumerate(a_num)]
    protection_numerator = sum(upper[:16])
    risk_numerator = 96*sum(x*x for x in upper[16:112])+64*sum(x*x for x in upper[112:])
    require(risk_numerator > 0, "nonzero risk coefficient bound required")
    return dict(common_data_exponent=exponent,
        rho=Fraction(rho_numerator, denominator),
        coefficient_error=Fraction(transformed_max, coefficient_denominator),
        residual_infinity=Fraction(max(abs(x) for x in residual), 1 << (exponent+a_bits)),
        protection_support=Fraction(protection_numerator, coefficient_denominator),
        risk_weighted_square=Fraction(risk_numerator, coefficient_denominator**2),
        coefficient_denominator=coefficient_denominator,
        protection_numerator=protection_numerator, risk_numerator=risk_numerator,
        integer_dot_products=dimension*dimension+dimension+dimension,
        no_exact_large_matrix_inverse_computed=True)


def lower_bound(proof, margin, tolerance, joint_budget):
    d = proof["coefficient_denominator"]
    ap = proof["protection_numerator"]
    k = proof["risk_numerator"]
    numerator = margin.numerator*tolerance.denominator*d
    numerator -= 2*tolerance.numerator*ap*margin.denominator
    numerator = max(0, numerator)
    denominator = 4*k*(margin.denominator*tolerance.denominator)**2
    value = Fraction(numerator*numerator, denominator)
    require(value > joint_budget, "exact joint budget was not separated")
    require(value > Fraction(19, 5000), "requested short rational lower bound was not proved")
    return {"protection_tolerance": fraction_record(tolerance),
        "joint_budget": fraction_record(joint_budget), "joint_risk_lower": fraction_record(value),
        "strictly_exceeds_joint_budget": True, "strictly_exceeds_19_over_5000": True,
        "cross_multiplication_positive_integer": str(value.numerator*joint_budget.denominator
                                                     -joint_budget.numerator*value.denominator)}


def verify(parent_path, seal_path, witness_path):
    started = time.monotonic_ns()
    require(digest(parent_path) == PARENT_SHA, "parent NPZ identity differs")
    require(digest(seal_path) == SEAL_SHA, "sealed protocol identity differs")
    require(Path(witness_path).stat().st_size < 2*1024*1024, "witness exceeds bounded size")
    witness, seal = read_json(witness_path), read_json(seal_path, True)
    require(witness["schema"] == "hepta.pft.exact-joint-margin-witness.v1", "witness schema")
    require(witness["parent_sha256"] == PARENT_SHA and witness["sealed_manifest_sha256"] == SEAL_SHA,
            "witness input binding differs")
    arrays, identities = npy_members(parent_path)
    require(identities == witness["array_identities"], "array bytes/dtype/shape identity differs")
    gates = seal["scientific_gates"]
    decimals = {"rho": gates["rho"], "tolerance": gates["protection_max_logit_drift"],
                "individual_budget": gates["actual_risk96_max"]}
    require(decimals == {"rho": Fraction(19, 20), "tolerance": Fraction(1, 100000),
                         "individual_budget": Fraction(1, 40000)}, "protocol numbers differ")
    binary = {name: nearest_binary64(value, witness["protocol_binary64_hex"][name])
              for name, value in decimals.items()}
    require(binary["rho"] > Fraction(9, 10), "binary64 probability floor is too low")
    row, target, competitor = (witness[k] for k in ("teacher_row", "target_token", "competitor_token"))
    require(type(row) is int and 0 <= row < 33, "teacher row range")
    writable, targets = arrays["writable"], arrays["targets"]
    require(len(set(writable)) == 28 and all(0 <= x < 50304 for x in writable+targets), "token schema")
    require(type(target) is int and type(competitor) is int and target == targets[row]
            and target in writable and competitor in writable and competitor != target,
            "two distinct writable classes required")
    target_column, competitor_column = writable.index(target), writable.index(competitor)
    zn, ze = arrays["teacher_selected_logits"][row][target_column]
    jn, je = arrays["teacher_selected_logits"][row][competitor_column]
    parent_gap = Fraction(zn, 1 << ze)-Fraction(jn, 1 << je)
    margin = 2-parent_gap
    require(margin > 0, "positive necessary update margin required")
    matrix = sum([arrays[key] for key in ("protection_hidden", "calibration_hidden",
                                        "transfer_hidden", "fresh64_hidden")], [])
    proof = matrix_proof(matrix, arrays["teacher_hidden"][row], witness["selected_rows"],
        witness["a0_numerators"], witness["a0_binary_exponent"],
        witness["inverse_numerators"], witness["inverse_binary_exponent"])
    cases = {"exact_protection_decimal_budget": lower_bound(proof, margin, Fraction(0), Fraction(1, 20000)),
             "decimal_tolerance_and_budget": lower_bound(proof, margin, decimals["tolerance"], 2*decimals["individual_budget"]),
             "binary64_tolerance_and_budget": lower_bound(proof, margin, binary["tolerance"], 2*binary["individual_budget"])}
    require(digest(parent_path) == PARENT_SHA and digest(seal_path) == SEAL_SHA, "inputs changed during proof")
    result = {"schema": "hepta.pft.exact-joint-margin-result.v1", "verified": True,
        "parent_sha256": PARENT_SHA, "sealed_manifest_sha256": SEAL_SHA,
        "witness_sha256": digest(witness_path), "verifier_sha256": digest(__file__),
        "array_identities": identities, "teacher_row": row, "target_token": target,
        "competitor_token": competitor, "parent_target_minus_competitor": fraction_record(parent_gap),
        "necessary_update_margin": fraction_record(margin),
        "probability_argument": "product>=rho>9/10 implies each p_y>9/10; p_y/p_j>9>e^2 since e<3; hence margin>2",
        "protocol_binary64_exact_values": {name: fraction_record(value) for name, value in binary.items()},
        "common_data_binary_exponent": proof["common_data_exponent"],
        "inverse_residual_operator_infinity": fraction_record(proof["rho"]),
        "coefficient_residual_infinity": fraction_record(proof["residual_infinity"]),
        "selected_coefficient_correction_upper": fraction_record(proof["coefficient_error"]),
        "protection_coefficient_l1_upper": fraction_record(proof["protection_support"]),
        "weighted_risk_coefficient_square_upper": fraction_record(proof["risk_weighted_square"]),
        "cases": cases, "all_acceptance_arithmetic": "Python integers and Fraction only",
        "large_exact_matrix_inverse_computed": False, "exp_or_log_evaluations": 0,
        "model_calls": 0, "candidate_fits": 0, "new_candidates": 0,
        "input_bytes_unchanged": True, "elapsed_nanoseconds": time.monotonic_ns()-started,
        "scope": "Exact real affine model z(U)=stored_F32_parent_logits+stored_F32_hidden@U; not the full F32 GEMM reachable-output set",
        "actual_NLL_quality_feasibility_decided": False}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--seal", type=Path, required=True)
    parser.add_argument("--witness", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "fresh result output required")
    result = verify(args.parent, args.seal, args.witness)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"verified": result["verified"], "elapsed_nanoseconds": result["elapsed_nanoseconds"],
        "lower_decimal_floor": result["cases"]["binary64_tolerance_and_budget"]["joint_risk_lower"]["decimal_floor"],
        "strict_lower_19_over_5000": True}, indent=2))


if __name__ == "__main__":
    main()
