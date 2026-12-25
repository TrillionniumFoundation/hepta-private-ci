"""Closed original NPZ inventories; decode saved words without NumPy."""
import struct
from diagnosis_math import need

BASE = {"physical_p0": (10,), "physical_pt": (10, 10), "physical_pit": (10, 10),
        "actor_0": (10, 3), "actor_1": (10, 10, 3), "actor_2": (10, 3)}
KEYS = {n + "_" + k for n in BASE for k in ("probability", "counts")}
KEYS |= {n + "_logits" for n in ("actor_0", "actor_1", "actor_2")}
KEYS |= {"feature_0", "feature_1", "feature_2", "images", "leaf_token", "leaf_macs",
         "leaf_image_index", "leaf_route", "h", "text0_logits", "image0_logits",
         "quality", "reward", "correct", "pixel_error", "qplus_numerators_u64"}
INVENTORY = {"input_index.npy", "ids.npy"} | {
    r + "_" + k + ".npy" for r in ("baseline", "candidate") for k in KEYS}
LAYOUTS = {"input_index.npy": ("<i8", (32,)), "ids.npy": ("<i8", (32,))}
for role in ("baseline", "candidate"):
    for name in ("quality", "reward", "correct", "pixel_error"):
        LAYOUTS[role + "_" + name + ".npy"] = ("<f8", (32, 320))
    LAYOUTS[role + "_qplus_numerators_u64.npy"] = ("<u8", (32, 320, 4))
    for name in ("leaf_macs", "leaf_image_index", "leaf_route"):
        LAYOUTS[role + "_" + name + ".npy"] = ("<i8", (32, 320))
    for name, shape in BASE.items():
        LAYOUTS[role + "_" + name + "_counts.npy"] = ("<i8", (32,) + shape)
    LAYOUTS[role + "_actor_2_probability.npy"] = ("<f8", (32, 10, 3))

REF_LAYOUTS = {"ids.npy": ("<i8", (512,)), "moments.npy": ("<f8", (512, 3)),
               "gradients.npy": ("<f8", (512, 3, 64))}
for name in ("probability", "quality", "pixel", "reward"):
    REF_LAYOUTS[name + ".npy"] = ("<f8", (512, 320))
REF_INVENTORY = set(REF_LAYOUTS)
LEAF_MACS = [6080] * 10 + [9568] * 100 + [14496] * 100 + [11296] * 10 + [14496] * 100
LEAF_IMAGES = [0] * 110 + list(range(11, 111)) + list(range(1, 11))
LEAF_IMAGES += [i + 1 for i in range(10) for _ in range(10)]
LEAF_ROUTES = [0] * 10 + [1] * 100 + [2] * 100 + [3] * 10 + [4] * 100


def integers(payload):
    return [v for (v,) in struct.iter_unpack("<q", payload)]


def slice_row(payload, index, width, rows=32):
    need(type(index) is int and 0 <= index < rows and len(payload) == rows * width * 8,
         "exact_saved_row_slice")
    return payload[index * width * 8:(index + 1) * width * 8]


def counts_row(values, role, local):
    out = {}
    for family, shape in BASE.items():
        width, length = shape[-1], 1
        for n in shape[:-1]:
            length *= n
        payload = slice_row(values[role + "_" + family + "_counts.npy"], local, length * width)
        words = integers(payload)
        out[family] = [words[j * width:(j + 1) * width] for j in range(length)]
    return out
