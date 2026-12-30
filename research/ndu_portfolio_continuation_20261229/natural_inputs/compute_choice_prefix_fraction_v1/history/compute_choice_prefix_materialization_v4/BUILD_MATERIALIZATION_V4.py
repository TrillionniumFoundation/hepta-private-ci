"""Source-only lossless materialization builder; no candidate code import."""
import ast,base64,difflib,hashlib,json,lzma,os
from pathlib import Path
import sys,zlib

def pin(p):
 b=Path(p).read_bytes()
 return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def exact(p):
 b=Path(p["path"]).read_bytes()
 assert len(b)==p["bytes"] and hashlib.sha256(b).hexdigest()==p["sha256"]
 return b
def main(c):
 root,bundle=Path(c["root"]),Path(c["bundle"])
 root.mkdir(mode=0o700,exist_ok=False);bundle.mkdir(mode=0o700,exist_ok=False)
 def put(p,b):
  if isinstance(b,str):b=b.encode()
  with p.open("xb") as f:f.write(b)
  return pin(p)
 def js(p,v):return put(p,json.dumps(v,sort_keys=True,indent=2,ensure_ascii=False)+"\n")
 put(root/"BUILD_MATERIALIZATION_V4.py",c["builder_source"])
 put(root/"PUBLIC_ENTRY_TEMPLATE_V4.py",c["template"])
 put(root/"MATERIALIZATION_PROTOCOL_V4_ZH.md",c["protocol"])
 before=[];m=c["original_build"]
 for key in ("source","packet","run","receipt"):exact(m[key]);before.append(m[key])
 original_build=json.loads(exact(m["receipt"]))
 assert original_build["originals_before"]==original_build["originals_after"]
 for item in original_build["originals_before"]:exact(item);before.append(item)
 for name in ("refusal","probe"):exact(c[name]);before.append(c[name])
 oldtree=ast.parse(exact(m["source"]))
 nodes=[n for n in oldtree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="PAYLOADS" for t in n.targets)]
 assert len(nodes)==1
 oldpayload=ast.literal_eval(nodes[0].value);original_payloads={}
 for name,p in oldpayload.items():
  data=zlib.decompress(base64.b64decode(p["zlib_b64"],validate=True))
  assert len(data)==p["bytes"] and hashlib.sha256(data).hexdigest()==p["sha256"]
  original_payloads[name]=data
 raw=exact(m["packet"]);assert original_payloads["PACKET.json"]==raw
 packet=json.loads(raw);run_raw=base64.b64decode(packet["run_b64"],validate=True)
 assert run_raw==exact(m["run"]);run=json.loads(run_raw)
 assert [r["relative_path"] for r in packet["files"]]==[r["relative_path"] for r in run["packet_files"]]
 pool=[];lookup={}
 def add(data):
  sha=hashlib.sha256(data).hexdigest()
  if sha not in lookup:lookup[sha]=len(pool);pool.append(data)
  assert pool[lookup[sha]]==data
  return lookup[sha]
 files=[add(base64.b64decode(r["data_b64"],validate=True)) for r in packet["files"]]
 run_index=add(run_raw)
 names=["TRANSPORT_DRIVER.py","transport_io.py","SCIENCE_CHILD.py","baseline_setup_supervisor_v1.py"]
 controls=[add(original_payloads[name]) for name in names]
 header=json.dumps({"lengths":[len(x) for x in pool],"files":files,"run":run_index,"controls":controls},sort_keys=True,separators=(",",":")).encode()
 binary=len(header).to_bytes(4,"big")+header+b"".join(pool)
 compressed=lzma.compress(binary,preset=6|lzma.PRESET_EXTREME)
 rawsha=hashlib.sha256(binary).hexdigest()
 text=c["template"].replace("__DATA__",repr(base64.b85encode(compressed).decode())).replace("__RAW_SHA__",rawsha).replace("__PACKET_SHA__",m["packet"]["sha256"])
 rendered=text.encode();ast.parse(rendered)
 assert len(rendered)<=262144
 decoder=lzma.LZMADecompressor(memlimit=67108864)
 recovered=decoder.decompress(base64.b85decode(base64.b85encode(compressed)),max_length=2097152)
 assert decoder.eof and not decoder.unused_data and recovered==binary
 size=int.from_bytes(recovered[:4],"big");assert size<=16384
 ix=json.loads(recovered[4:4+size]);pos=4+size;decoded=[]
 for length in ix["lengths"]:decoded.append(recovered[pos:pos+length]);pos+=length
 assert pos==len(recovered) and decoded==pool
 rr=decoded[ix["run"]];rj=json.loads(rr)
 rebuilt={"schema":"hepta.compute-prefix-public-packet.v1","run_b64":base64.b64encode(rr).decode(),
 "run_sha256":hashlib.sha256(rr).hexdigest(),"files":[{"relative_path":r["relative_path"],"data_b64":base64.b64encode(decoded[i]).decode()} for r,i in zip(rj["packet_files"],ix["files"])]}
 rb=(json.dumps(rebuilt,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 assert rb==raw
 checks=[]
 for row,chunk in zip(rj["packet_files"],ix["files"]):
  d=decoded[chunk];assert len(d)==row["bytes"] and hashlib.sha256(d).hexdigest()==row["sha256"]
  checks.append({"path":row["relative_path"],"bytes":len(d),"sha256":row["sha256"],"exact":True})
 for name,i in zip(names,ix["controls"]):assert decoded[i]==original_payloads[name]
 after=[pin(p["path"]) for p in before];assert after==before
 sourcepin=put(bundle/"source.py",rendered)
 oldtemplate=Path(c["original_transport"],"PUBLIC_ENTRY_TEMPLATE.py").read_text()
 patch=put(root/"ENTRY_DERIVATION_V4.patch","".join(difflib.unified_diff(oldtemplate.splitlines(True),c["template"].splitlines(True),fromfile="v3/PUBLIC_ENTRY_TEMPLATE.py",tofile="v4/PUBLIC_ENTRY_TEMPLATE_V4.py")))
 rows=[]
 for p in sorted(root.iterdir()):
  q=pin(p);rows.append({"name":p.name,"bytes":q["bytes"],"sha256":q["sha256"],"lines":len(p.read_bytes().splitlines())})
 freeze=js(root/"MATERIALIZATION_FREEZE_V4.json",{"schema":"hepta.compute-prefix-materialization-source-freeze.v4",
 "state":"SOURCE_ONLY","files":rows,"candidate_imports":0,"scientific_runs":0,"provider_calls":0})
 readback=js(root/"MATERIALIZATION_READBACK_V4.json",{
 "schema":"hepta.compute-prefix-materialization-readback.v4","passed":True,
 "source":sourcepin,"original_packet":m["packet"],"original_run":m["run"],"packet_member_checks":checks,
 "five_payloads_byte_exact":True,"originals_before":before,"originals_after":after,
 "decoded_binary_bytes":len(binary),"lzma_compressed_bytes":len(compressed),"base85_bytes":len(base64.b85encode(compressed)),
 "pool_entries":len(pool),"original_pool_string_count":len(files)+1+len(controls),
 "entry_materialized_files_unchanged":True,"new_worker_file_bytes":0,
 "source_cap_bytes":262144,"source_headroom_bytes":262144-len(rendered),
 "decoder_output_cap_bytes":2097152,"decoder_memory_cap_bytes":67108864,
 "candidate_imports":0,"scientific_runs":0,"provider_calls":0})
 binding=js(bundle/"RUN_BINDING_V4.json",{
 "schema":"hepta.compute-prefix-materialization-run-binding.v4","status":"SOURCE_ONLY_PENDING_ROOT_GATE",
 "request_id":"ndu-compute-prefix-fraction-ca8ebade3ce1-v1","source":sourcepin,
 "materialization_freeze":freeze,"readback":readback,"original_run_unchanged":m["run"],
 "original_packet_unchanged":m["packet"],"original_source_V3_preserved":m["source"],
 "actual_materializer_version":4,"base_execution_driver_and_all_151_science_sources_unchanged":True,
 "frozen_counts":{"records":20,"positive":8,"rejections":12,"model_calls":0,"native_calls":0},
 "scientific_tree_seconds":20,"driver_seconds":90,"provider_seconds":120,
 "scientific_AS_bytes":134217728,"CPU_affinity_count":1,"aggregate_memory_claim":False,
 "artifacts":run["artifacts"],"formal_collect_bytes":41943040,"worker_tree_cap_bytes":50331648,
 "returned_user_artifacts_cap_bytes":25165824,"colab_source_cap_bytes":262144,
 "prior_plan_refusal":c["refusal"],"caps_modified":False,"implicit_external_inputs":False,
 "maximum_scientific_executes":1,"no_scientific_retry":True,"root_final_gate_required":True})
 candidate=js(root/"MATERIALIZATION_CANDIDATE_V4.json",{
 "schema":"hepta.compute-prefix-materialization-candidate.v4","status":"SOURCE_ONLY",
 "source":sourcepin,"freeze":freeze,"run_binding":binding,"readback":readback,"entry_patch":patch,
 "original_scientific_run":m["run"],"build_stdout_history":"V1-V3 untouched; original plan source-size refusal retained",
 "provider_calls":0,"scientific_runs":0})
 print(json.dumps({"passed":True,"source":sourcepin,"freeze":freeze,"readback":readback,"binding":binding,
 "candidate":candidate,"patch":patch,"source_headroom_bytes":262144-len(rendered)}))
if __name__=="__main__":main(json.load(sys.stdin))
