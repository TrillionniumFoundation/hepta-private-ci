"""Future finite cases; no execution occurs at source freeze.

Original public native frames stay unchanged. One sign-permutation control is
explicitly synthetic and supplies no authenticated native-history provenance.
"""

from fractions import Fraction

import base64
import hashlib
import json
from pathlib import Path
import struct

import abi
from reference_words import rne

PINNED = {
    "model.bin": (1712, "49527fd80942777109b922a5168c85e4375a3e8a1cf5a543ea0aaece2c643525"),
    "native_seed.bin": (17584, "606fa06fb33cdf953bcff0238e98ec66e38973c9cfc60b28994a03410dfac2c5"),
    "native_t1.bin": (17584, "dbf6c2beb9416588cb523520899bdf4b83472e71dc224ac6219a28f5d1fd03ea"),
    "native_t64.bin": (17584, "3923d900f7626364c021d68177c63d68b6a275f02a42be6e9869ab01cc5bf273"),
}


def load_originals(path):
    capsule = json.loads(Path(path).read_text())
    result = {}
    for row in capsule["files"]:
        raw = base64.b64decode(row["content"])
        if (len(raw), hashlib.sha256(raw).hexdigest()) != PINNED[row["name"]]:
            raise ValueError("original fixture mismatch")
        result[row["name"]] = raw
    if set(result) != set(PINNED):
        raise ValueError("original fixture set mismatch")
    return result


def word(data, offset):
    return struct.unpack_from("<Q", data, offset)[0]


def set_word(data, offset, value):
    struct.pack_into("<Q", data, offset, value)


def retag(model):
    model[64:96] = hashlib.sha256(b"test-prior-edit/p/v1\0" + model[128:656]
                                  + model[1184:1448]).digest()
    model[96:128] = hashlib.sha256(b"test-prior-edit/h/v1\0" + model[656:1184]
                                   + model[1448:1712]).digest()
    model[32:64] = hashlib.sha256(b"test-prior-edit/model/v1\0" + model[:32]
                                  + model[64:]).digest()
    return bytes(model)


def change_prior(model, mode):
    if mode == "identity":
        return model
    result = bytearray(model)
    for i in range(33):
        shift = (-1 if i % 2 == 0 else 1) if mode == "tilt" else {
            "quarter": -2, "four": 2, "eighth": -3, "eight": 3,
        }[mode]
        current = word(result, 1184 + 8 * i)
        exponent = (current >> 52) + shift
        if not 1 <= exponent <= 2046:
            raise ValueError("planned scaling outside normal range")
        set_word(result, 1184 + 8 * i,
                 (exponent << 52) | (current & ((1 << 52) - 1)))
    return retag(result)


def request(old, new, frame, clock=123456789, generation=8):
    return struct.pack("<8s7Q", abi.INPUT_MAGIC, 1, clock, generation, 1, 0, 0, 0) + old + new + frame


def make_cases(path):
    original = load_originals(path)
    model = original["model.bin"]
    cases = []
    for frame_name in ("native_seed.bin", "native_t1.bin", "native_t64.bin"):
        for mode in ("identity", "tilt", "quarter", "four"):
            cases.append({
                "id": frame_name[:-4] + "/" + mode,
                "source": request(model, change_prior(model, mode), original[frame_name]),
                "output_length": abi.OUTPUT_BYTES, "workspace_length": 0,
                "expected_status": abi.OUTPUT_BYTES,
                "frame_source": "unchanged_public_native_fixture",
            })
    structural = bytearray(original["native_t1.bin"])
    structural[160:8872], structural[8872:] = structural[8872:], structural[160:8872]
    set_word(structural, 64, 1)
    cases.append({
        "id": "structural_positive_history/tilt",
        "source": request(model, change_prior(model, "tilt"), bytes(structural)),
        "output_length": abi.OUTPUT_BYTES, "workspace_length": 0,
        "expected_status": abi.OUTPUT_BYTES,
        "frame_source": "synthetic_sign_permutation_no_native_provenance",
    })
    base = request(model, change_prior(model, "tilt"), original["native_t1.bin"])

    def add(identifier, source, code):
        cases.append({"id": identifier, "source": bytes(source),
                      "output_length": abi.OUTPUT_BYTES, "workspace_length": 0,
                      "expected_status": code, "frame_source": "negative_control"})

    offsets = (
        ("input_magic", 0, 0), ("input_version", 8, 2),
        ("profile", 32, 2), ("reserved40", 40, 1),
        ("reserved48", 48, 1), ("reserved56", 56, 1),
        ("old_model_magic", 64, 0), ("new_model_version", 1784, 2),
        ("old_weight_zero", 64 + 1184, 0),
        ("new_weight_nan", 1776 + 1184, 0x7FF8000000000000),
        ("frame_magic", 3488, 0), ("frame_publication", 3488 + 120, 0),
        ("frame_reserved", 3488 + 152, 1), ("cursor65", 3488 + 16, 65),
        ("history_above_cursor", 3488 + 64, 2), ("sequence", 3488 + 80, 2),
    )
    for identifier, offset, value in offsets:
        changed = bytearray(base)
        set_word(changed, offset, value)
        add(identifier, changed, abi.ABI_BAD_STRUCTURE)
    for identifier, offset in (("old_identity_zero", 96), ("new_identity_zero", 1808)):
        changed = bytearray(base)
        changed[offset:offset + 32] = bytes(32)
        add(identifier, changed, abi.ABI_BAD_STRUCTURE)
    for identifier, offset, value in (
        ("old_frame_tag", 3488 + 32, 0),
        ("same_generation", 24, 7), ("rollback_generation", 24, 6),
        ("wrong_prior_sum", 3488 + 144, abi.ONE + 1),
    ):
        changed = bytearray(base)
        set_word(changed, offset, value)
        add(identifier, changed, abi.ABI_BAD_COMPATIBILITY)
    for identifier, array_offsets in (
        ("p_dynamics_changed", (128, 392)), ("h_dynamics_changed", (656, 920))
    ):
        changed = bytearray(base)
        for offset in array_offsets:
            at = 1776 + offset
            changed[at:at + 8], changed[at + 8:at + 16] = changed[at + 8:at + 16], changed[at:at + 8]
        add(identifier, changed, abi.ABI_BAD_COMPATIBILITY)
    changed = bytearray(base)
    changed[1776 + 32:1776 + 64] = model[32:64]
    add("changed_prior_reuses_tag", changed, abi.ABI_BAD_COMPATIBILITY)
    for identifier, mass in (("mass_zero", 0), ("mass_nan", 0x7FF8000000000000),
                             ("mass_negative", 0xBFF0000000000000)):
        changed = bytearray(base)
        set_word(changed, 3488 + 160, mass)
        add(identifier, changed, abi.ABI_BAD_NUMERIC)
    changed = bytearray(base)
    struct.pack_into("<2178Q", changed, 3488 + 160, *([abi.ONE] * 2178))
    add("mass_sum_outside", changed, abi.ABI_BAD_NUMERIC)
    for mode in ("eighth", "eight"):
        add("ratio_" + mode, request(model, change_prior(model, mode),
                                    original["native_t1.bin"]), abi.ABI_BAD_NUMERIC)
    changed = bytearray(request(model, change_prior(model, "tilt"), original["native_seed.bin"]))
    set_word(changed, 3488 + 128, abi.ONE - 1)
    add("wrong_seed_metadata", changed, abi.ABI_BAD_STRUCTURE)
    weak = bytearray(original["native_t64.bin"])
    uniform = rne(Fraction(1, 2177))
    struct.pack_into("<2178Q", weak, 160, ((959 - 14 * 64) << 52), *([uniform] * 2177))
    tilted = bytearray(model)
    set_word(tilted, 1184, word(tilted, 1184) - (2 << 52))
    add("weak_codec_input_fails_post_floor", request(model, retag(tilted), bytes(weak)),
        abi.ABI_BAD_NUMERIC)
    for identifier, source, out_length, work_length in (
        ("short_input", base[:-1], abi.OUTPUT_BYTES, 0),
        ("long_input", base + b"\0", abi.OUTPUT_BYTES, 0),
        ("short_output", base, abi.OUTPUT_BYTES - 1, 0),
        ("long_output", base, abi.OUTPUT_BYTES + 1, 0),
        ("nonempty_workspace", base, abi.OUTPUT_BYTES, 1),
    ):
        add(identifier, source, abi.ABI_BAD_STRUCTURE)
        cases[-1]["output_length"] = out_length
        cases[-1]["workspace_length"] = work_length
    if len(cases) != 51 or len({case["id"] for case in cases}) != 51:
        raise ValueError("fixed 13 positive plus 38 negative inventory")
    return cases
