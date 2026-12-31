"""Pin the actual default 64-wide leased Stem, all F32 parameters and outputs.

This is independent Python reference generation. It does not execute Rust or
qualify a backend. The subsequent Rust threshold is fixed at 2e-12 absolute.
"""
import hashlib
import json
from pathlib import Path
import platform
import struct
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
PINS = {
    "tools/hcsn/leased_stem_20261230/model.py": "9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b",
    "tools/hcsn/leased_stem_20261230/affine_step.hepta": "f5bd27856831b3f09643ed2897585c1ba13e3f96a7589b8220411c8e249d945f",
    "tools/hcsn/leased_stem_20261230/hia_kernel.py": "1401a4eec111d49e335221090e362cff11a616df32ffe3b7f948d4d9d36650ad",
    "tools/hcsn/direct_stem_20261227/program.py": "5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081",
    "tools/hcsn/direct_stem_20261227/source_profiles.py": "5b43bbe8785e649ae18f1d6cd159436fcb3c3e4af18d574c8d439d58055c53ff",
    "tools/hcsn/direct_stem_20261227/upstream/model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
    "tools/hcsn/direct_stem_20261227/upstream/config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
    "tools/hcsn/theta_memory_20261229/memory.py": "e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b",
}
for path, expected in PINS.items():
    if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != expected:
        raise ValueError("reference source changed: "+path)
from tools.hcsn.leased_stem_20261230.model import Stem

model = Stem.direct("smoke")
c = model.config
assert (c.width, c.layers, len(model.rates), model.exact_receipt) == (64, 2, 15, False)
arrays = [model.core["input_projection.weight"], model.core["input_projection.bias"]]
for layer in range(c.layers):
    for site in ("drive", "time", "gate", "out"):
        arrays += [model.core[f"blocks.{layer}.{site}.weight"], model.core[f"blocks.{layer}.{site}.bias"]]
arrays += [model.readout]
count = sum(a.size for a in arrays)
assert count == 37380
elapsed = [0., 0., 1., 17.375]
data = bytearray(b"HLSM6401")
data += struct.pack("<4I", c.width, c.layers, len(model.rates), len(elapsed))
data += struct.pack("<6d", c.dt_min, c.dt_max, c.rms_eps, c.initial_boundary,
                    c.initial_ready, c.effective_residual_scale)
data += model.rates.astype("<f8").tobytes()+model.memory_weights.astype("<f8").tobytes()
data += struct.pack("<I", count)
data += b"".join(a.astype("<f4").tobytes() for a in arrays)
state = model.initial()
for event, dt in enumerate(elapsed):
    x = np.array([((i*3+event*5) % 17-8)/8 for i in range(32)], dtype="<f8")
    probes, state, features = model.step(x, state, elapsed=dt)
    data += struct.pack("<d", dt)+x.tobytes()+struct.pack("<d", state.physical_time)
    data += b"".join(a.astype("<f8").tobytes() for a in
                     [state.boundary, state.ready, state.memory, features, probes])
destination = Path(__file__).with_name("smoke64_reference.bin")
destination.write_bytes(data)
receipt = dict(schema="hepta.hcsn.leased-rust-smoke64-oracle.v1", sources=PINS,
               generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               reference_model_id=model.identity, reference_core_id=model.core_id,
               config=json.loads(model.config_json), numpy=np.__version__, python=sys.version,
               machine=platform.machine(), f32_parameters=count, modes=15, memory_streams=4,
               events=4, elapsed_seconds=elapsed, f64_values_compared=4*(128+128+60+71+28+1),
               absolute_tolerance=2e-12, fixture_sha256=hashlib.sha256(data).hexdigest(),
               fixture_bytes=len(data), format="HLSM6401; little-endian; dimensions,u64-F64 dynamics/rates/weights,count,F32 arrays,events",
               note="Default Stem.direct(smoke), exact_receipt=False. No Rust test result implied.")
Path(__file__).with_name("SMOKE64_REFERENCE.json").write_text(json.dumps(receipt, indent=2)+"\n")
print(json.dumps(receipt, indent=2))
