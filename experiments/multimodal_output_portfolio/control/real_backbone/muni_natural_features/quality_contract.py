"""Frozen scientific constants and byte identities for the natural-feature pilot."""
from pathlib import Path
import hashlib
import json

SCHEMA = "muni-natural-image-feature-quality-v1"
MUNI_CODE = "581bcab7921f2046342c294dc4559c806d5e301c"
CLIP_CODE = "d05afc436d78f1c48dc0dbf8e5980a9d471f35f6"
CLIP_SHA = "b8cca3fd41ae0c99ba7e8951adf17d267cdb84cd88be6f7c2e0eca1737a03836"
CLIP_URL = "https://openaipublic.azureedge.net/clip/models/" + CLIP_SHA + "/ViT-L-14.pt"
MUNI_SHA = "067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523"
MUNI_BYTES = 1315848919
INVENTORY_SHA = "61d829d87ba0e693b268ad60600b6d3ed06326358531d565aef06f2327c90bee"
KEY_MAP_SHA = "bb45372fd7f0e7c5cd4dba06ba5cfff4288321a58eac5c1e8426e8c4c99c406c"
LOADER_SHA = "d9e499a65a2c84d026efce79b1d562a6b93f446aa16a787434ca85fc93106f94"
BASE_YAML_SHA = "6974f947c4f6f09705f8ac1edc2a62ecaf81981c06bdcabd1bb715d053c9f639"
PREREQUISITE_SHA = "ecdc367d287eb498489734ca92318f368019243af8b99d323d38129a37ae969d"
PREREQUISITE_GIT_BLOB = "9e13e11a3c74548715cd719db9bad8f286c2e176"
IMAGE_MANIFEST_SHA = "2793977094c96eaeaca7a88a071b7e609bb1987f7400eb0f861411f5b0092129"
COST_PLAN_SHA = "26ab4d10038296183382d496787a9fc7c6ceb770bca9d1559cd893339695f3c9"
CLIP_SOURCES = {
    "clip_model.py": "9902cbe5ee90a1da2aa3e6f043e8a23dc1f8831193b963785c9af03d5c7bef2c",
    "clip_loader.py": "9540f200fbf8145479fa655382a56dab048d238cc698b9cbd8df3b6d86d3f1b6",
    "CLIP_LICENSE": "987e63b32f6c89ff5160e429458a872ff048e6860b590a3912e938f9da8f14db"}
FLOW_BLOBS = {
    "flow.py": "1a159225ca2c8322f024a24d00e5d55afc52e662",
    "core.py": "b673cb78e8c74f16de1de37cadb8ce0de7a5b045",
    "ops.py": "176e72f4be47ff3f0e1bbaccae19192f581eded0",
    "LICENSE": "70b25de0fad24f73b6163614dc64a7183f25495f"}
STATS = {
    "unclip_img_mean.pt": {
        "sha256": "c527e28857926ac5e46ea28aa7362600d582685d10dafcf58d1fb45b9b2ab357",
        "bytes": 4297,
        "tensor_sha256": "280c5ba7e90ceb92a10f03d3052038cdea34cc0ee5d64fd73bbd4fb2e4a66198"},
    "unclip_img_std.pt": {
        "sha256": "e02f59a07ebd5df04425f0243e48283375bda00aeba33e62987f108d46a49763",
        "bytes": 4292,
        "tensor_sha256": "ec8e43064897ed0eb3f8c089406ed304992088c2562ec8d9916095d1e9379753"}}
FLOW_SEEDS = (1011101, 1011102, 1011103)
POSTERIOR_TYPES = ("mean", "sampled")
CONTEXT_TYPES = ("matched", "cyclic_shift_1")
STEPS = (1, 7, 25)
IMAGES = 8
FEATURES = 768
POSTERIOR_SEED_OFFSET = 10000
SCIENCE_SECONDS = 300
OUTER_SECONDS = 360
SELECTED_COMPONENTS = ("image_encoder_net", "image_decoder_net")
COMPONENT_PARAMETERS = {"image_encoder_net": 29924864, "image_decoder_net": 69275136}
COMPONENT_TENSORS = {"image_encoder_net": 28, "image_decoder_net": 75}
CLIP_VISUAL_PARAMETERS = 303966208
ROUTES = {
    "cuda_t4": {"device": "cuda", "clip_precision": "official_native_half",
                "muni_dtype": "float32", "threads": 1, "memory_max_bytes": 8 * 1024**3,
                "gpu_peak_max_bytes": 12 * 1024**3, "science_seconds": 300, "outer_seconds": 360},
    "cpu_reference": {"device": "cpu", "clip_precision": "official_native_then_float",
                      "muni_dtype": "float32", "threads": 1, "memory_max_bytes": 4 * 1024**3,
                      "gpu_peak_max_bytes": 0, "science_seconds": 300, "outer_seconds": 360}}

def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        while block := f.read(1024 * 1024):
            h.update(block)
    return h.hexdigest()

def git_sha(path):
    data = Path(path).read_bytes()
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def save(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")

def descriptor(path):
    p = Path(path)
    return {"path": str(p.resolve()), "bytes": p.stat().st_size, "sha256": sha(p)}

def checked(path, expected, size=None):
    p = Path(path)
    if not p.is_file() or (size is not None and p.stat().st_size != size) or sha(p) != expected:
        raise AssertionError("File identity: " + str(p))
    return p

def read_json(path):
    return json.loads(Path(path).read_text())

def formula_cost():
    n, length, width, layers = 8, 257, 1024, 24
    patch = 256 * 1024 * 3 * 14 * 14
    dense = layers * 12 * length * width * width
    attention = layers * 2 * length * length * width
    projection = 1024 * 768
    clip = patch + dense + attention + projection
    encoder = 29884416
    conditional, unconditional = 69206016, 68026368
    pairs = len(FLOW_SEEDS) * len(POSTERIOR_TYPES) * len(CONTEXT_TYPES) * sum(STEPS)
    neural = n * (clip + encoder + pairs * (conditional + unconditional))
    retrieval = (36 * 8 + 8 + 8 + 3 * 8) * 8 * 768
    return {"clip_per_image": clip, "clip_batch": n * clip, "encoder_batch": n * encoder,
            "flow_conditional_per_sample": conditional, "flow_unconditional_per_sample": unconditional,
            "flow_conditional_calls": pairs, "flow_unconditional_calls": pairs,
            "flow_batch_nfe": 2 * pairs, "flow_sample_nfe": 2 * pairs * n,
            "flow_mac": n * pairs * (conditional + unconditional),
            "neural_dense_mac": neural, "gallery_dense_mac": retrieval,
            "total_counted_dense_mac": neural + retrieval}

