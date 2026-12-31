"""Reproduce a domain-acceptance failure caused by F64 state export, unchanged."""

import argparse
import ctypes
import hashlib
import json
import math
from pathlib import Path
import traceback

import torch

from .inference_adapter import IMAGE_SHA256, NativeMemoryInferenceHX, SCALE, MAX_STATE


def reproduce(image):
    if hashlib.sha256(image.read_bytes()).hexdigest() != IMAGE_SHA256:
        raise ValueError("the previously validated native image is required")
    duration, rate = 4097 / SCALE, .75 / 4097
    decay = round(math.exp(-rate * duration) * SCALE)
    gain = round(-math.expm1(-rate * duration) / rate * SCALE)
    first_drive = (4095 * SCALE + 4096) // 4097
    if (decay, gain, first_drive) != (SCALE - 1, 4097, 281337571303426):
        raise AssertionError("counterexample coefficients differ")
    library = ctypes.CDLL(str(image.resolve()))
    step = library.theta_mode
    step.argtypes, step.restype = [ctypes.c_uint64] * 4, ctypes.c_uint64
    words, q = [], MAX_STATE
    for drive in (first_drive, SCALE):
        expected = (q * decay + drive * gain) // SCALE
        if expected > MAX_STATE:
            raise AssertionError("counterexample supplied an invalid native call")
        q = int(step(q, decay, drive, gain))
        if q != expected:
            raise AssertionError("native result differs from independent integer oracle")
        words.append(q)
    if words != [MAX_STATE - 1, MAX_STATE]:
        raise AssertionError("the expected legal exact trajectory was not observed")
    model = NativeMemoryInferenceHX(image, width=1)
    model.rates = torch.tensor([rate], dtype=torch.float64)
    model.weights = torch.ones(1, dtype=torch.float64)
    model.dt = duration
    drive = torch.tensor([first_drive / SCALE, 1.], dtype=torch.float64).reshape(1, 2, 1)
    initial = torch.full((1, 1, 1), 4096., dtype=torch.float64)
    with torch.no_grad():
        _, whole = model.memory(drive, initial)
        _, exported = model.memory(drive[:, :1], initial)
        before = model.native_calls
        try:
            model.memory(drive[:, 1:], exported)
        except ValueError as error:
            if "next quantized state exceeds" not in str(error):
                raise
            rejection = str(error)
        else:
            raise AssertionError("F64 continuation unexpectedly accepted")
    exported_word = round(float(exported.item()) * SCALE)
    rejected_next = (exported_word * decay + SCALE * gain) // SCALE
    if exported_word != MAX_STATE or rejected_next != MAX_STATE + 1 or model.native_calls != before:
        raise AssertionError("F64 export/rejection did not follow the stated counterexample")
    return {"reproduced": True, "rate": rate, "dt": duration, "decay_word": decay,
            "gain_word": gain, "drive_words": [first_drive, SCALE], "initial_word": MAX_STATE,
            "exact_native_words": words, "exact_native_calls": 2,
            "f64_adapter_monolithic_final": float(whole.item()), "f64_adapter_calls": model.native_calls,
            "f64_exported_prefix_state": float(exported.item()), "f64_requantized_prefix_word": exported_word,
            "export_word_delta": exported_word - words[0], "recovered_next_word_if_called": rejected_next,
            "continuation_rejected_before_native_call": True, "rejection": rejection,
            "scope": "Counterexample: small F64 state error can change bounded-profile acceptance; old source unchanged."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1)
    source = Path(__file__)
    (args.output / source.name).write_bytes(source.read_bytes())
    paths = (source, source.with_name("inference_adapter.py"), args.image)
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    result = {"schema": "hepta.theta-q48.f64-domain-counterexample.v1", "source_and_image_sha256": hashes}
    try:
        result.update(reproduce(args.image))
    except Exception as error:
        result.update(reproduced=False, error=str(error), traceback=traceback.format_exc())
    result["sources_unchanged"] = hashes == {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if result["reproduced"] and result["sources_unchanged"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
