"""Exact dyadic affine readout arithmetic on authenticated saved words.
No backbone, tanh, optimizer, scalar inverse, or write operation.
"""
import ast
import math
import struct
from fractions import Fraction as Q
from robust_direction_math import ContractError, add_count

ROWS, HIDDEN, WIDTH = 64, 64, 4096


def decode_npy_f64(raw, expected_shape):
    if not raw.startswith(b"\x93NUMPY\x01\x00") or len(raw) < 10:
        raise ContractError("only the pinned NPY v1 little-endian arrays")
    header_size = struct.unpack_from("<H", raw, 8)[0]
    if not 0 < header_size <= 4096 or 10 + header_size > len(raw):
        raise ContractError("bounded NPY header")
    header = ast.literal_eval(raw[10:10 + header_size].decode("latin1"))
    if (type(header) is not dict
            or set(header) != {"descr", "fortran_order", "shape"}
            or header["descr"] != "<f8"
            or header["fortran_order"] is not False
            or header["shape"] != expected_shape):
        raise ContractError("exact saved dtype/order/shape")
    size = math.prod(expected_shape)
    body = raw[10 + header_size:]
    if len(body) != 8 * size:
        raise ContractError("exact NPY payload size")
    values = tuple(item[0] for item in struct.iter_unpack("<d", body))
    if any(not math.isfinite(x) for x in values):
        raise ContractError("finite saved words")
    return values


def lift_dyadic(values, work, heartbeat):
    pairs, exponent = [], 0
    for index, value in enumerate(values):
        if index % 4096 == 0:
            heartbeat()
        if type(value) is not float or not math.isfinite(value):
            raise ContractError("exact finite binary64 word")
        add_count(work, "float_words_attempted")
        numerator, denominator = value.as_integer_ratio()
        e = denominator.bit_length() - 1
        if denominator != 1 << e or not 0 <= e <= 1074:
            raise ContractError("binary64 dyadic denominator")
        pairs.append((numerator, e))
        exponent = max(exponent, e)
        add_count(work, "float_words_completed")
    integers = []
    for index, (numerator, e) in enumerate(pairs):
        if index % 4096 == 0:
            heartbeat()
        add_count(work, "integer_rescalings_attempted")
        integers.append(numerator << (exponent - e))
        add_count(work, "integer_rescalings_completed")
    return tuple(integers), exponent


def construct_train_ray(hidden, weights, bias, pcm, lengths, work, heartbeat):
    if (len(hidden) != ROWS * HIDDEN or len(weights) != WIDTH * HIDDEN
            or len(bias) != WIDTH or len(pcm) != ROWS * WIDTH
            or len(lengths) != ROWS
            or any(type(n) is not int or not 0 < n <= WIDTH for n in lengths)
            or any(type(x) is not int or not -32768 <= x < 32768 for x in pcm)
            or any(abs(x) > 1 for x in hidden)):
        raise ContractError("fixed train shapes, PCM, hidden support")
    for row, length in enumerate(lengths):
        if any(pcm[row * WIDTH + j] for j in range(length, WIDTH)):
            raise ContractError("original zero padding")
    hnum, eh = lift_dyadic(hidden, work, heartbeat)
    wbnum, ew = lift_dyadic(tuple(weights) + tuple(bias), work, heartbeat)
    wnum, bnum = wbnum[:WIDTH * HIDDEN], wbnum[WIDTH * HIDDEN:]
    bias_scaled = tuple(x << eh for x in bnum)
    denominator = 1 << (ew + eh)
    speech_y, speech_dy = [], []
    weighted_logit_square_sum = Q(0)
    max_logit_num = 0
    for row, length in enumerate(lengths):
        heartbeat()
        add_count(work, "train_rows_attempted")
        hrow = hnum[row * HIDDEN:(row + 1) * HIDDEN]
        pcm_squared_sum, pcm_logit_sum, logit_squared_sum = 0, 0, 0
        for column in range(length):
            if column % 64 == 0:
                heartbeat()
            add_count(work, "saved_hidden_logit_coordinates_attempted")
            add_count(work, "exact_dot_terms_scheduled_upper", HIDDEN)
            offset = column * HIDDEN
            logit_num = bias_scaled[column] + sum(
                wnum[offset + k] * hrow[k] for k in range(HIDDEN))
            add_count(work, "exact_dot_terms_completed", HIDDEN)
            add_count(work, "saved_hidden_logit_coordinates_completed")
            max_logit_num = max(max_logit_num, abs(logit_num))
            if abs(logit_num).bit_length() > 3179:
                raise ContractError("F64 bounded-hidden dot bit bound")
            add_count(work, "logit_square_terms_attempted")
            logit_squared_sum += logit_num * logit_num
            add_count(work, "logit_square_terms_completed")
            sample = pcm[row * WIDTH + column]
            add_count(work, "target_moment_coordinates_attempted")
            pcm_squared_sum += sample * sample
            pcm_logit_sum += sample * logit_num
            add_count(work, "target_moment_coordinates_completed")
        # int16 / 2**15 is represented exactly by the original f32 -> f64 path.
        y = -Q(1, 4) - Q(pcm_squared_sum, length << 31)
        dy = Q(pcm_logit_sum, length << (ew + eh + 15))
        if not Q(-3, 4) <= y <= Q(-1, 4):
            raise ContractError("zero-head speech atom support")
        if logit_squared_sum.bit_length() > 6370:
            raise ContractError("fixed-width squared-logit sum bit bound")
        weighted_logit_square_sum += Q(
            logit_squared_sum, 128 * length * denominator * denominator)
        speech_y.append(y)
        speech_dy.append(dy)
        add_count(work, "train_rows_completed")
    maximum = Q(max_logit_num, denominator)
    alpha_cap = Q(1) if not max_logit_num else min(
        Q(1), Q(denominator, 3 * max_logit_num))
    if not 0 < alpha_cap <= 1 or alpha_cap * maximum > Q(1, 3):
        raise ContractError("exact inner-slab cap")
    return tuple(speech_y), tuple(speech_dy), {
        "head": "pinned eta_fit=1000 full-training-refit CANDIDATE; not SELECTED",
        "evaluation_rows": "original fixed sixty-four training rows; not OOF",
        "hidden_dyadic_exponent": eh, "weight_bias_dyadic_exponent": ew,
        "maximum_absolute_valid_logit_exact": maximum,
        "speech_weighted_logit_square_mean": weighted_logit_square_sum,
        "alpha_cap_exact": alpha_cap,
        "slab": "abs(alpha*z) <= 1/3 < log(2)/2",
        "fullfit_inside_this_inner_slab": maximum <= Q(1, 3),
        "finite_alpha_selected": False,
        "backbone_model_calls": 0, "image_forward_calls": 0,
        "tanh_calls": 0, "new_head_fitting_or_optimizer_calls": 0,
        "saved_hidden_affine_arithmetic_is_counted": True,
        "positive_derivative_is_not_a_validation_guarantee": True}
