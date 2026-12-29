"""Caller-generated public two-tensor fixture from the public tree."""
import json
import os
import struct
import tempfile
from pathlib import Path

def check_public(bundle, public_bytes):
    need(len(public_bytes) == 172 and
         sha(public_bytes) == "fda498db4b4a3683ff5df5116f1302b863bf8d8c6a6a1afd3b3b52c002a3ffc2",
         "official two-tensor input")
    with tempfile.TemporaryDirectory(dir=bundle) as work:
        cwd = Path(work)
        (cwd/"pack_00.safetensors").write_bytes(public_bytes)
        tensors = []
        for name, shape, values in [
            ("a_vector", [3], [3.75, -1.0, 0.0]),
            ("z_matrix", [2,3], [-2.25,0.5,7.25,1.125,-4.5,-0.0]),
        ]:
            raw = struct.pack("<" + "f"*len(values), *values)
            tensors.append(dict(name=name, shape=shape, digest=list(bytes.fromhex(sha(raw)))))
        items = [dict(bytes=len(public_bytes), digest=list(bytes.fromhex(sha(public_bytes))), tensors=tensors)]
        out=run_reader(bundle/"reader",cwd,items,sha(public_bytes),json.loads((bundle/"pins.json").read_bytes()))
        need(out["copied_bytes"]==36 and out["f32_elements"]==9,"nine values")
    need(not cwd.exists(),"public cleanup")
    return out
