"""Sixteen saved-data contract rejections; no additional native/law evaluation."""
from copy import deepcopy
from head_contract import model_words, require_head_only, validate_capture, require_same_features


def run_negatives(raw_model, capture, cases):
    rows = []

    def expect(name, action):
        try:
            action()
        except ValueError as error:
            rows.append({"id": name, "pass": True, "rejection": str(error)})
        except Exception as error:
            rows.append({"id": name, "pass": False, "wrong_exception": type(error).__name__})
        else:
            rows.append({"id": name, "pass": False, "rejection": None})

    def changed_capture(action):
        c = deepcopy(capture)
        action(c)
        return lambda: validate_capture(c, raw_model, cases)

    header = bytearray(raw_model)
    header[0] ^= 1
    expect("N01_header_changed", lambda: require_head_only(raw_model, bytes(header)))
    body = bytearray(raw_model)
    body[198] ^= 1
    expect("N02_body_changed", lambda: require_head_only(raw_model, bytes(body)))
    parameter = bytearray(raw_model)
    parameter[806:814] = int("7ff8000000000000", 16).to_bytes(8, "little")
    expect("N03_nonfinite_parameter", lambda: model_words(bytes(parameter)))

    def mixed(c):
        c["parameters_bits"][165] = format(int(c["parameters_bits"][165], 16) ^ 1, "016x")
    expect("N04_mixed_native_head", changed_capture(mixed))
    expect("N05_missing_case", changed_capture(lambda c: c["cases"].pop()))

    def changed_input(c):
        old = c["cases"][0]["input_bits"][0][0]
        c["cases"][0]["input_bits"][0][0] = format(int(old, 16) ^ 1, "016x")
    expect("N06_input_changed", changed_capture(changed_input))
    expect("N07_case_order", changed_capture(lambda c: c["cases"][0].update(case_id="wrong")))
    expect("N08_tick_count", changed_capture(lambda c: c["cases"][0].update(ticks=79)))
    expect("N09_nonfinite_feature", changed_capture(
        lambda c: c["cases"][0]["features_bits"].__setitem__(0, "7ff8000000000000")))
    expect("N10_nonfinite_logit", changed_capture(
        lambda c: c["cases"][0]["logits_bits"].__setitem__(0, "7ff0000000000000")))
    expect("N11_failed_native", changed_capture(lambda c: c["cases"][0].update(status="FAILED")))
    expect("N12_native_source", changed_capture(lambda c: c.update(native_source_sha256="0"*64)))
    expect("N13_native_work", changed_capture(lambda c: c.update(native_forward_calls=5)))
    drift = deepcopy(capture["cases"])
    drift[0]["features_bits"][0] = format(int(drift[0]["features_bits"][0], 16) ^ 1, "016x")
    expect("N14_feature_drift", lambda: require_same_features(capture["cases"], drift))
    expect("N15_successful_calls", changed_capture(lambda c: c.update(successful_forward_calls=5)))
    expect("N16_partial_unknown", changed_capture(lambda c: c.update(failed_partial_ticks_unknown=True)))
    if len(rows) != 16:
        raise ArithmeticError("fixed rejection menu count")
    return rows
