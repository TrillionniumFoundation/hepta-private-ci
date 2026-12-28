"""Validate the returned native gain report without running a Memory model."""
from research.cell_federation.memory_router_adapter.records import digest, encoded, is_digest, require
from research.cell_federation.memory_router_adapter.verify_binding import equal, Q12_PROFILE
from .native_readback_v1 import fields, integer
from .records_v1 import LOCAL_COEFFICIENTS, SUPPORTS, Q, S

GAIN_PROFILE = (b"hepta.memory-feedback.gain.v1:domain=[0,1]^8;outer=2*x-1;q12=half-up;"
    b"heads=0,1,2,3;drive=clip(raw,-Q,Q)/Q;anchor=Q24;lambda=1/4;feature=+-own-ready/4;"
    b"temperature=1;supports=12,23,30,01;proof-gains=ceil;norm-words=Q;"
    b"physical-norm-weights=1;target=111/128")
DENOMINATOR = 128*Q*Q*S


def decimal(value):
    require(type(value) is str and 1 <= len(value) <= 39 and value.isascii()
            and value.isdigit(), "editable_canonical_u128_decimal")
    number = int(value)
    require(str(number) == value and number < 1 << 128, "editable_u128_decimal_range")
    return number


def verify_gain(value, endpoint, anchor):
    fields(value, ("weights_digest", "function_digest", "coefficients", "anchor_q24",
        "products", "noise", "vertices_q24", "vertices_digest", "vertices_digest_encoding",
        "profile", "physical_error_numerators", "physical_error_denominator",
        "gain_profile_digest", "q12_profile_digest", "native_vertices_checked",
        "physical_weight_for_native_word_q"), "editable_gain_return_fields")
    require(value["weights_digest"] == digest(endpoint.artifact)
            and is_digest(value["function_digest"])
            and value["gain_profile_digest"] == digest(GAIN_PROFILE)
            and value["q12_profile_digest"] == digest(Q12_PROFILE),
            "editable_actual_tensor_gain_source")
    equal(value["coefficients"], LOCAL_COEFFICIENTS, "editable_actual_gain_coefficients")
    equal(value["anchor_q24"], anchor, "editable_actual_gain_anchor")
    equal(value["profile"], dict(weights_q24=[Q]*8, kappa_q24=111*Q//128),
          "editable_native_common_profile")
    equal(value["native_vertices_checked"], 16, "editable_native_all_vertices")
    equal(value["physical_weight_for_native_word_q"], 1, "editable_physical_weight_unit")
    products, noise = value["products"], value["noise"]
    require(type(products) is list and len(products) == 4
            and all(type(row) is list and len(row) == 8
                    and all(integer(x, 0, Q) for x in row) and sum(row) <= Q
                    for row in products), "editable_returned_tensor_products")
    require(type(noise) is list and len(noise) == 4
            and all(integer(x, 0, 2*Q) for x in noise), "editable_returned_tensor_noise")
    matrices = value["vertices_q24"]
    require(type(matrices) is list and len(matrices) == 16
            and all(type(row) is list and len(row) == 64
                    and all(integer(x, 0, Q) for x in row) for row in matrices),
            "editable_returned_comparison_family")
    expected_errors = []
    for cell, (db, g, _, da, _) in enumerate(LOCAL_COEFFICIENTS):
        for local in (db+g, da):
            expected_errors.append(128*S*local+64*Q*S+local*noise[cell])
    raw_errors = value["physical_error_numerators"]
    require(type(raw_errors) is list and len(raw_errors) == 8,
            "editable_returned_physical_error_shape")
    require(tuple(decimal(x) for x in raw_errors) == tuple(expected_errors)
            and decimal(value["physical_error_denominator"]) == DENOMINATOR,
            "editable_actual_gain_error_units")
    for vertex, matrix in enumerate(matrices):
        expected = [0]*64
        for cell, (db, g, _, da, _) in enumerate(LOCAL_COEFFICIENTS):
            peer = SUPPORTS[cell][(vertex >> cell) & 1]
            for r, local in enumerate((db+g, da)):
                offset = (2*cell+r)*8
                expected[offset+2*peer+1] += g if r == 0 else da
                if r == 0:
                    expected[offset+2*peer] += db
                expected[offset+2*cell+1] += (local+7)//8
                for coordinate in range(8):
                    expected[offset+coordinate] += (local*products[cell][coordinate]+32*Q-1)//(32*Q)
        equal(matrix, expected, "editable_actual_family_formula")
        require(all(sum(matrix[row*8:row*8+8]) <= 111*Q//128 for row in range(8)),
                "editable_reported_common_gain_inequality")
    raw_vertices = b"".join(word.to_bytes(8, "little") for row in matrices for word in row)
    require(value["vertices_digest_encoding"] == "row-major-u64le"
            and value["vertices_digest"] == digest(raw_vertices),
            "editable_returned_vertices_binding")
    return dict(products=tuple(tuple(row) for row in products), noise=tuple(noise),
        physical_error_numerators=tuple(expected_errors),
        host_validation_row_checks=16*8, model_predictions=0)
