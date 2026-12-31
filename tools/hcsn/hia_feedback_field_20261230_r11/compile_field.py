"""Compile the frozen 157-leaf FIELD into one shared-endpoint Q58 table.

No financial oracle, polynomial fitting, target selection or native execution.
Acceptance here concerns the compact representation and its arithmetic bounds.
"""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct
import time

FIELD_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
FIELD_BYTES = 6858811
BITS, N, DEGREE = 58, 157, 18
SCALE, SIGN = 1 << BITS, 1 << 63
UNIT = F(1, SCALE)
HEADER_BYTES = 64
COORDINATE_OFFSET = HEADER_BYTES
ENDPOINT_OFFSET = HEADER_BYTES + (N + 1) * 8
COEFFICIENT_OFFSET = ENDPOINT_OFFSET + (N + 1) * 8
TABLE_BYTES = COEFFICIENT_OFFSET + N * (DEGREE + 1) * 8
MAGIC = int.from_bytes(bytes((72, 67, 70, 66, 81, 53, 56, 1)), "little")
HEADER = (MAGIC, 1, BITS, N, 16 * SCALE, TABLE_BYTES, 0, 0)
HORNER_ERROR = F(15, 2) * UNIT
ENCODING_ERROR = F(1, 1 << 53)
ADDITIONAL_ERROR_GATE = F(1, 10**14)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def nearest_integer(value):
    value = F(value) * SCALE
    q, r = divmod(value.numerator, value.denominator)
    return q + int(2*r > value.denominator or
                   (2*r == value.denominator and q % 2 != 0))


def fraction(value):
    require(not isinstance(value, bool) and isinstance(value, (str, int, float)),
            "Saved rational string, integer or binary64 value required")
    require(not isinstance(value, float) or math.isfinite(value), "Finite saved number required")
    # Match the frozen R8 reader: a JSON float means its actual binary64 value.
    return F(value)


def polynomial(left, right, q):
    a = [F(0)] * 21
    a[0], a[1] = F(left), F(right) - F(left)
    for k, coefficient in enumerate(q):
        a[k + 1] += coefficient
        a[k + 2] -= coefficient
    return a


def bernstein_bound(a):
    return max(abs(sum((a[j] * F(math.comb(k, j), math.comb(20, j))
                        for j in range(k + 1)), F(0))) for k in range(21))


def encode_table(coordinates, endpoints, coefficients):
    return (struct.pack("<8Q", *HEADER)
            + struct.pack("<" + str(N+1) + "Q", *coordinates)
            + struct.pack("<" + str(N+1) + "q", *endpoints)
            + struct.pack("<" + str(N*(DEGREE+1)) + "q", *coefficients))


def construct(raw, record, checkpoint=None, seconds=60):
    started = time.monotonic()
    record.update(schema="hepta.hcsn.financial-feedback.q58-construction.v1",
                  scope="compact_representation_only_no_native_qualification",
                  status="started", field_sha256=digest(raw), field_bytes=len(raw),
                  new_financial_oracle_calls=0, new_fits=0, new_ode_solves=0,
                  new_lp_solves=0, native_calls=0, patches=[],
                  counts={"patches": 0, "unique_endpoint_roundings": 0,
                          "q_roundings": 0, "bernstein_terms": 0,
                          "derivative_majorant_terms": 0})
    require(not isinstance(seconds, bool) and isinstance(seconds, (int, float))
            and math.isfinite(seconds) and 0 < seconds <= 60, "Construction time contract")
    require(len(raw) == FIELD_BYTES and digest(raw) == FIELD_SHA,
            "Frozen FIELD bytes and identity required")
    data = json.loads(raw, parse_constant=lambda x: (_ for _ in ()).throw(
        ValueError("Non-finite JSON token: " + x)))
    require(data["status"] == "accepted" and data["degree"] == 20
            and len(data["patches"]) == N, "Frozen FIELD shape")
    coordinates, endpoints, coefficients = [], [], []
    previous_x, previous_value = F(0), None
    lipschitz = coefficient_error = field_error = F(0)
    largest_q = largest_intermediate = largest_bernstein = F(0)
    for index, patch in enumerate(data["patches"]):
        if time.monotonic() - started > seconds:
            raise TimeoutError("Fixed construction wall budget")
        require(patch["status"] == "accepted", "Unaccepted saved leaf")
        left, right = fraction(patch["left"]), fraction(patch["right"])
        a, b = fraction(patch["left_node"]["value"]), fraction(patch["right_node"]["value"])
        q = [fraction(v) for v in patch["q_coefficients"]]
        width = right - left
        require(len(q) == DEGREE+1 and left == previous_x,
                "Ordered contiguous 157-leaf geometry")
        require(width.numerator == 1 and width.denominator in (4, 8, 16, 32, 64, 128),
                "Fixed dyadic width outside [1/128,1/4]")
        require((left*SCALE).denominator == (right*SCALE).denominator == 1,
                "Endpoints not representable in Q58")
        if previous_value is not None:
            require(a == previous_value, "Original shared endpoint mismatch")
        if index == 0:
            coordinates.append(int(left*SCALE))
            endpoints.append(nearest_integer(a))
            record["counts"]["unique_endpoint_roundings"] += 1
        ah, bh = endpoints[-1], nearest_integer(b)
        qh = [nearest_integer(v) for v in q]
        record["counts"]["unique_endpoint_roundings"] += 1
        record["counts"]["q_roundings"] += len(qh)
        bound_q = sum(map(abs, qh))
        difference = bh - ah
        bound_intermediate = abs(ah) + abs(difference) + F(bound_q, 4)
        actual_error = max(abs(F(ah, SCALE)-a), abs(F(bh, SCALE)-b))
        actual_error += sum((abs(F(v, SCALE)-original)
                            for v, original in zip(qh, q)), F(0))/4
        exact_power = polynomial(a, b, q)
        quantized_power = polynomial(F(ah, SCALE), F(bh, SCALE),
                                     [F(v, SCALE) for v in qh])
        derivative_bound = sum((k*abs(exact_power[k]) for k in range(1, 21)), F(0))/width
        bernstein = bernstein_bound(quantized_power)
        source_error = fraction(patch["error_terms"]["total"])
        row = {"index": index, "left": str(left), "right": str(right),
               "left_q58": str(ah), "right_q58": str(bh),
               "q_coefficients_q58": list(map(str, qh)),
               "q_integer_abs_bound": str(bound_q),
               "all_addition_integer_abs_bound": str(bound_intermediate),
               "quantized_real_polynomial_abs_bound": str(bernstein),
               "coefficient_error": str(actual_error),
               "original_polynomial_lipschitz_bound": str(derivative_bound),
               "original_ideal_field_error": str(source_error),
               "status": "computed_before_admission"}
        record["patches"].append(row)
        record["counts"]["patches"] += 1
        record["counts"]["bernstein_terms"] += 231
        record["counts"]["derivative_majorant_terms"] += 20
        if checkpoint is not None:
            checkpoint(record)
        require(all(abs(v) < SIGN for v in [ah, bh, difference, *qh]),
                "Signed Q58 scalar overflow")
        require(bound_q < SIGN and bound_intermediate < SIGN,
                "Q58 Horner or signed addition can overflow")
        require(bernstein + HORNER_ERROR < 2,
                "Output range does not justify binary64 encoding bound")
        require(actual_error <= F(23, 8)*UNIT, "Coefficient bound inconsistent")
        require(0 <= source_error <= F(1, 10**12), "Original field error outside contract")
        coordinates.append(int(right*SCALE))
        endpoints.append(bh)
        coefficients.extend(qh)
        previous_x, previous_value = right, b
        lipschitz = max(lipschitz, derivative_bound)
        coefficient_error = max(coefficient_error, actual_error)
        field_error = max(field_error, source_error)
        largest_q = max(largest_q, bound_q)
        largest_intermediate = max(largest_intermediate, bound_intermediate)
        largest_bernstein = max(largest_bernstein, bernstein)
        row["status"] = "accepted"
    require(previous_x == 16 and coordinates[0] == 0, "Domain must be [0,16]")
    require(field_error == fraction(data["maximum_error"]), "Original maximum error mismatch")
    input_error = lipschitz * UNIT
    additional = input_error + coefficient_error + HORNER_ERROR + ENCODING_ERROR
    record["uniform_bounds"] = {
        "input_quantization": str(input_error),
        "coefficient_quantization": str(coefficient_error),
        "horner_and_endpoint_operations": str(HORNER_ERROR),
        "binary64_encoding": str(ENCODING_ERROR),
        "additional_error": str(additional),
        "original_field_error": str(field_error),
        "ideal_field_total_error": str(field_error + additional),
        "original_polynomial_lipschitz": str(lipschitz),
        "maximum_q_integer_abs": str(largest_q),
        "maximum_addition_integer_abs": str(largest_intermediate),
        "maximum_quantized_real_polynomial_abs": str(largest_bernstein)}
    require(additional <= ADDITIONAL_ERROR_GATE, "Fixed extra-error gate failed")
    table = encode_table(coordinates, endpoints, coefficients)
    require(len(table) == TABLE_BYTES == 26456, "Fixed table length")
    require(time.monotonic()-started <= seconds, "Construction time gate")
    record.update(status="accepted", table_sha256=digest(table), table_bytes=len(table),
                  header_u64=list(map(str, HEADER)),
                  mathematical_polynomial_C0=True,
                  machine_quantized_map_continuous=False,
                  kernel_Q58_multiply_calls_per_interior_evaluation=21,
                  kernel_binary_search_rounds_per_interior_evaluation=8,
                  field_sha256_after=digest(raw),
                  elapsed_seconds=time.monotonic()-started)
    if checkpoint is not None:
        checkpoint(record)
    return table


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--field", type=Path, required=True)
    parser.add_argument("--output-directory", type=Path, required=True)
    args = parser.parse_args()
    args.output_directory.mkdir(parents=True, exist_ok=False)
    record = {}
    target = args.output_directory/"CONSTRUCTION.json"
    def save(value):
        target.write_text(json.dumps(value, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    try:
        table = construct(args.field.read_bytes(), record, save)
        (args.output_directory/"FIELD_Q58.bin").write_bytes(table)
        record["stored_table_sha256"] = digest((args.output_directory/"FIELD_Q58.bin").read_bytes())
        require(record["stored_table_sha256"] == record["table_sha256"],
                "Actual table storage identity")
    except BaseException as exc:
        record.update(status="rejected", failure={"type": type(exc).__name__, "message": str(exc)})
        raise
    finally:
        record["source_sha256"] = digest(Path(__file__).read_bytes())
        save(record)


if __name__ == "__main__":
    main()
