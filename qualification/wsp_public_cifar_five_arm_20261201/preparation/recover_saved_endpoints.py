"""Byte-only recovery of five completed public endpoints; never imports NumPy.
The output records are the exact already-returned journal lines. No weight
quantization, editing, dequantization, float decoding or model call occurs here.
"""
import base64
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import time
import zipfile

ROOT = Path("/tmp/hepta_cifar5_replay_20261201_v1")
PACKAGE = ROOT/"recovery/Hepta_Public_PTQ_Weight_Only_Originals_20261201.zip"
PACKAGE_PIN = {"bytes":2692208,"sha256":"fc491db3ff268187b105534f975375ad236b219a87b1f7d41c937c8096cda082"}
SCIENCE_PIN = {"bytes":1192784,"sha256":"a30928a5c9d3d868b1b3a02277f7427dc478cad20d23daae38aa35940247d2a2"}
JOURNAL_PIN = {"bytes":18140617,"sha256":"93b21cb30b75a4c4526ed6dbf56218dce619b3fc0c8678dba3712889593cca6c"}
NAMES = {
 "FP32": "ARRAY_DECODE_RETURNED_float32_folded.npz",
 "RTN": "NATIVE_DEQUANTIZED_RTN",
 "P2_STORED": "NATIVE_DEQUANTIZED_P2_STORED",
 "DET_CONV": "NATIVE_DEQUANTIZED_DET_CONV",
 "DET_CONV_FC": "NATIVE_DEQUANTIZED_DET_CONV_FC",
}
LAYERS = ("conv1","conv2","conv3","conv4","fc")

def pin(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}

def save(path,b):
 with path.open("xb") as f:
  f.write(b); f.flush(); os.fsync(f.fileno())

def raw_json(o):
 return (json.dumps(o,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def members(z, manifest_name):
 infos=z.infolist()
 if len(infos)!=len({i.filename for i in infos}): raise ValueError("duplicate ZIP member")
 for i in infos:
  p=PurePosixPath(i.filename)
  if p.is_absolute() or ".." in p.parts or i.is_dir() or i.file_size>32*1024*1024:
   raise ValueError("bounded regular archive members")
  if ((i.external_attr>>16)&0o170000)==0o120000: raise ValueError("symlink")
 if z.testzip() is not None: raise ValueError("CRC")
 m=json.loads(z.read(manifest_name))
 if set(m)!={i.filename for i in infos if i.filename!=manifest_name}: raise ValueError("manifest coverage")
 result={}
 for n,expected in m.items():
  b=z.read(n)
  if pin(b)!=expected: raise ValueError("member identity: "+n)
  result[n]=b
 return result

def main():
 cpu=time.process_time(); wall=time.monotonic()
 b=PACKAGE.read_bytes()
 if pin(b)!=PACKAGE_PIN: raise ValueError("original whole packet")
 with zipfile.ZipFile(io.BytesIO(b)) as z: packet=members(z,"PACKAGE_MEMBERS.json")
 sb=packet["original/owner/RESULTS.zip"]
 if pin(sb)!=SCIENCE_PIN: raise ValueError("original science archive")
 with zipfile.ZipFile(io.BytesIO(sb)) as z: science=members(z,"ARTIFACT_MEMBERS.json")
 journal=science["science/RETURNED_ARTIFACTS.jsonl"]
 if pin(journal)!=JOURNAL_PIN: raise ValueError("original journal")
 if science["science/RESULT.json"]!=packet["original/science/RESULT.json"]: raise ValueError("result copy")
 out=ROOT/"inputs/saved_endpoints"
 out.mkdir(mode=0o700,exist_ok=False)
 restored=ROOT/"recovery/restored"
 restored.mkdir(mode=0o700,exist_ok=False)
 for dest,raw in [
  ("ACTUAL_SUMMARY.json",packet["ACTUAL_SUMMARY.json"]),
  ("SCIENCE_RESULT.original.json",science["science/RESULT.json"]),
  ("RESULTS.original.zip",sb),
  ("RETURNED_ARTIFACTS.original.jsonl",journal),
  ("LOCAL_WAIT4.original.json",packet["original/local/LOCAL_WAIT4.json"]),
  ("SOURCE_BUNDLE.original.zip",packet["frozen/SOURCE_BUNDLE.zip"]),
  ("PUBLIC_INPUTS.original.zip",packet["frozen/PUBLIC_INPUTS.zip"]),
 ]: save(restored/dest,raw)
 want={v:k for k,v in NAMES.items()}; found={}; catalog={}; count=0
 for line in journal.splitlines(keepends=True):
  if not line.endswith(b"\n"): raise ValueError("unconfirmed journal tail")
  obj=json.loads(line)
  if obj["sequence"]!=count: raise ValueError("journal sequence")
  count+=1
  if obj["name"] not in want: continue
  arm=want[obj["name"]]
  if arm in found: raise ValueError("duplicate endpoint")
  d=obj["returned"]
  if set(d)!=set(LAYERS): raise ValueError("layer schema")
  arrays={}
  for layer in LAYERS:
   if set(d[layer])!={"weight","bias"}: raise ValueError("tensor schema")
   for field in ("weight","bias"):
    a=d[layer][field]
    if a["type"]!="ndarray_original_words" or a["dtype"]!="<f4" or a["serialization"]!="C":
     raise ValueError("original F32 C array")
    if type(a["shape"]) is not list or not a["shape"] or any(type(x) is not int or x<=0 for x in a["shape"]):
     raise ValueError("shape")
    raw=base64.b64decode(a["base64"],validate=True)
    if pin(raw)!={"bytes":a["bytes"],"sha256":a["sha256"]} or len(raw)!=4*math.prod(a["shape"]):
     raise ValueError("original word extent/hash")
    arrays[layer+"."+field]={"shape":a["shape"],"dtype":a["dtype"],**pin(raw)}
  save(out/(arm+".record.jsonl"),line)
  found[arm]={"record":pin(line),"sequence":obj["sequence"],"name":obj["name"],"arrays":arrays}
 if count!=8893 or set(found)!=set(NAMES): raise ValueError("complete original census")
 m={"schema":"hepta.cifar-five-arm.saved-endpoints.v1","status":"COMPLETED_ENDPOINT_BYTES_ONLY",
    "completed_weight_audit":{"source_commit":"2833abd746ee85fedb0506e6064891e22673d7d0",
       "evidence_commit":"58cc4f5c5d0c055fdf6802bd9e8a68d1369e338f",
       "package":PACKAGE_PIN,"science_archive":SCIENCE_PIN,"journal":JOURNAL_PIN,
       "science_result":pin(science["science/RESULT.json"])},
    "arms":[{"arm":a,"file":a+".record.jsonl",**found[a]} for a in NAMES],
    "new_array_decodes":0,"new_quantizer_calls":0,"new_edit_calls":0,"new_dequantizer_calls":0,"new_model_forwards":0}
 save(out/"ENDPOINTS.json",raw_json(m))
 receipt={"schema":"hepta.cifar-endpoint-byte-recovery.v1","status":"COMPLETE",
   "source":pin(Path(__file__).read_bytes()),"package":PACKAGE_PIN,
   "original_members_verified":len(packet)+1,"science_members_verified":len(science)+1,
   "journal":JOURNAL_PIN,"journal_records":count,"endpoints_manifest":pin(raw_json(m)),
   "array_word_payloads_verified":50,"new_array_decodes":0,"new_arithmetic_on_weights":0,
   "new_model_forwards":0,"self_cpu_before_receipt_write":time.process_time()-cpu,
   "self_wall_before_receipt_write":time.monotonic()-wall,
   "final_write_and_process_exit_cost_measured":False}
 save(ROOT/"recovery/ENDPOINT_BYTE_RECOVERY.json",raw_json(receipt))
 print(json.dumps({"receipt":receipt,"arms":[{"arm":a,**found[a]} for a in NAMES]},sort_keys=True))
if __name__=="__main__": main()
