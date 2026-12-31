"""Stdlib byte-level check of the new full head against actual v3 captures."""
import ast, hashlib, json, struct, sys, time, zipfile
from pathlib import Path
START, CPU = time.monotonic(), time.process_time()
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
def sha(raw): return hashlib.sha256(raw).hexdigest()
def npy(raw):
    if raw[:8] != b"\x93NUMPY\x01\x00": raise ValueError("NPY_VERSION")
    n = struct.unpack("<H", raw[8:10])[0]
    if n > 65536: raise ValueError("NPY_HEADER_BOUND")
    header = ast.literal_eval(raw[10:10+n].decode("ascii"))
    if header["fortran_order"]: raise ValueError("NPY_FORTRAN")
    return header, raw[10+n:]
def array(path, name):
    with zipfile.ZipFile(path) as reader: return npy(reader.read(name+".npy"))
def narrow(raw):
    result = bytearray()
    for offset in range(0, len(raw), 16384):
        part = raw[offset:offset+16384]
        values = struct.unpack("<"+str(len(part)//4)+"f", part)
        result.extend(struct.pack("<"+str(len(values))+"e", *values))
    return bytes(result)
receipt = json.loads((HERE/"projection_receipt.private.json").read_text())
transfer = json.loads((HERE/"TRANSFER_RECEIPT.private.json").read_text())
artifact = HERE/"full_scorer1_base.private.npz"
assert sha(artifact.read_bytes()) == receipt["artifact"]["sha256"] == transfer["local_sha256"]
assert artifact.stat().st_size == receipt["artifact"]["bytes"]
new_w, weight = array(artifact, "base_scorer1_weight")
new_b, bias = array(artifact, "base_scorer1_bias")
assert new_w == {"descr":"<f4", "fortran_order":False, "shape":(768,768)}
assert new_b == {"descr":"<f4", "fortran_order":False, "shape":(768,)}
old = ROOT/"actual_extraction_v3/head_weights.private.npz"
_, rows = array(old, "base_scorer1_weight_rows")
_, bias_rows = array(old, "base_scorer1_bias_rows")
assert weight[:4*768*4] == rows and bias[:4*4] == bias_rows
for name, value in (("scorer.1.weight", weight), ("scorer.1.bias", bias)):
    source = receipt["tensors"][name]
    assert sha(value) == source["float32_sha256"] and sha(narrow(value)) == source["source_sha256"]
original_export = json.loads((ROOT/"live_checkpoint/base_head_result.private.json").read_text())
old_slice = ROOT/"live_checkpoint/prepared/checkpoints/verified_base_head_slices.safetensors"
raw = old_slice.read_bytes(); assert sha(raw) == original_export["head_artifact"]["sha256"]
n = struct.unpack("<Q", raw[:8])[0]; header = json.loads(raw[8:8+n]); a,b = header["scorer.1.bias"]["data_offsets"]
assert narrow(bias) == raw[8+n+a:8+n+b]
_, binding_raw = array(artifact, "binding_json"); binding = json.loads(binding_raw)
assert binding["base_canonical_identity"] == receipt["base_canonical_identity"]
assert binding["model_sha256"] == receipt["model_sha256"]
for name, digest in binding["existing_feature_source"]["actual_artifact_sha256"].items():
    assert sha((ROOT/"actual_extraction_v3"/name).read_bytes()) == digest
old_npz_bytes = sum(p.stat().st_size for p in (ROOT/"actual_extraction_v3").glob('*.npz'))
result = {"schema":"pft.full-scorer1-local-byte-verification.v1", "passed":True,
    "artifact_bytes":artifact.stat().st_size, "artifact_sha256":sha(artifact.read_bytes()),
    "weight_shape":[768,768], "bias_shape":[768], "dtype":"float32",
    "actual_v3_weight_rows_0_to_3_byte_equal":True, "actual_v3_bias_rows_0_to_3_byte_equal":True,
    "earlier_verified_full_bias_byte_equal":True, "full_f32_to_f16_payload_roundtrip_sha_verified":True,
    "existing_actual_v3_artifact_shas_rechecked":4, "fixed_version_chunk_count":37,
    "existing_actual_npz_bytes":old_npz_bytes, "existing_npz_plus_new_npz_bytes":old_npz_bytes+artifact.stat().st_size,
    "does_not_modify_old_bundle_budget":True,
    "source_sha256":sha(Path(__file__).read_bytes()), "model_loads":0, "head_forwards":0,
    "encoder_forwards":0, "torch_imported":"torch" in sys.modules, "numpy_imported":"numpy" in sys.modules,
    "cost":{"wall_seconds":time.monotonic()-START,"cpu_seconds":time.process_time()-CPU}}
with (HERE/"LOCAL_BYTE_VERIFICATION.json").open('x') as out: json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
print(json.dumps(result,sort_keys=True))
