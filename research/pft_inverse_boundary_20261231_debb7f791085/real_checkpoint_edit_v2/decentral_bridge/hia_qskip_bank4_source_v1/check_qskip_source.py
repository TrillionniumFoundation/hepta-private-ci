"""Custom source checks only. Does not invoke the HIA verifier or execute Core."""
import hashlib,json,os,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD="760c724db25024870c14f8724f858dd98fd29c8cee8408361fc123063b44214d"
NEW="e20871e517b2d9426027323eec15cd5a26575b7c8c35edf7f6386dc36f537a47"
def require(x,message):
 if not x:raise ValueError(message)
def read(name,sha):
 raw=(HERE/name).read_bytes();require(hashlib.sha256(raw).hexdigest()==sha,"source bytes")
 return json.loads(raw)
def edges(doc):
 signatures={f["name"]:([p["type"] for p in f["params"]],f["returns"]) for f in doc["functions"]}
 require(len(signatures)==len(doc["functions"]),"function names")
 edge_count=0;value_count=0
 for fn in doc["functions"]:
  blocks={b["id"]:b for b in fn["blocks"]}
  require(len(blocks)==len(fn["blocks"]),"block names")
  require(blocks[fn["entry"]]["params"]==fn["params"],"entry parameters")
  for block in fn["blocks"]:
   env={p["name"]:p["type"] for p in block["params"]}
   require(len(env)==len(block["params"]),"parameter names")
   for op in block["ops"]:
    require(all(isinstance(a,str) and a in env for a in op["args"]),"local SSA inputs")
    if op["op"]=="call":
     a,r=signatures[op["attrs"]["function"]]
     require([env[v] for v in op["args"]]==a,"call argument types")
     require([v["type"] for v in op["out"]]==r,"call result types")
    for out in op["out"]:
     require(out["name"] not in env,"single assignment")
     env[out["name"]]=out["type"];value_count+=1
   term=block["term"];es=[]
   if term["op"]=="branch":
    require(env.get(term["cond"])=="bool","branch type")
    es=[term["then"],term["else"]]
   elif term["op"]=="jump":es=[term]
   elif term["op"]=="ret":
    require(all(v in env for v in term["values"]),"return values")
    require([env[v] for v in term["values"]]==fn["returns"],"return types")
   else:raise ValueError("unknown terminator")
   for e in es:
    require(e["target"] in blocks,"edge target")
    require(all(a in env for a in e["args"]),"edge SSA")
    require([env[a] for a in e["args"]]==[p["type"] for p in blocks[e["target"]]["params"]],"edge types")
    edge_count+=1
 return {"typed_edges":edge_count,"SSA_values":value_count}
def main():
 cpu=time.process_time_ns();wall=time.perf_counter_ns()
 old=read("raw_f64_bank4.original.core.json",OLD);new=read("qskip_bank4.core.json",NEW)
 require([f["name"] for f in new["functions"]]==[f["name"] for f in old["functions"]],"fixed functions")
 require(old["functions"][1:]==new["functions"][1:],"full main/finalizer identity")
 ob={b["id"]:b for b in old["functions"][0]["blocks"]};nb={b["id"]:b for b in new["functions"][0]["blocks"]}
 require(set(nb)==set(ob)-{"add"}|{"add_suffix_"+str(q) for q in range(4)},"only expected helper blocks")
 for field in ("name","params","returns","effects","entry"):
  require(old["functions"][0][field]==new["functions"][0][field],"helper interface")
 preserved=[]
 for name,b in ob.items():
  if name!="add" and not name.startswith("place_"):
   require(nb[name]==b,"unchanged helper block");preserved.append(name)
 suffixes=[]
 for q in range(4):
  o=ob["place_"+str(q)];n=nb["place_"+str(q)]
  require(o["params"]==n["params"] and o["ops"]==n["ops"],"position validation unchanged")
  require(o["term"]["cond"]==n["term"]["cond"] and o["term"]["else"]==n["term"]["else"],"position refusal unchanged")
  require(n["term"]["then"]["target"]=="add_suffix_"+str(q),"q successor")
  block=nb["add_suffix_"+str(q)]
  mem=[op for op in block["ops"] if op["op"].startswith("buffer.")]
  require(len(mem)==2*(4-q),"active word memory operations")
  for i in range(4-q):
   load,store=mem[2*i:2*i+2]
   require(load["op"]=="buffer.load.u64.le" and store["op"]=="buffer.store.u64.le","ordered memory pair")
   require(load["args"]==store["args"][:2],"dominating same byte offset")
  require(block["term"]["then"]=={"target":"success","args":[]} and block["term"]["else"]=={"target":"bad_bank_bound","args":[]},"final status paths")
  suffixes.append({"q":q,"value_ops":len(block["ops"]),"bank_loads":4-q,"bank_stores":4-q,"same_checked_offset_per_pair":True})
 oldops={op["op"] for f in old["functions"] for b in f["blocks"] for op in b["ops"]}
 newops={op["op"] for f in new["functions"] for b in f["blocks"] for op in b["ops"]}
 require(newops<=oldops,"no new opcode")
 checked=edges(new)
 return {"schema":"pft.qskip-bank4-static-source-check.v1","status":"PASS_CUSTOM_SOURCE_AND_SSA_EDGE_CHECKS_ONLY",
 "original_core_sha256":OLD,"candidate_core_sha256":NEW,"main_and_finalizer_exact":True,"helper_interface_exact":True,
 "preserved_helper_blocks":preserved,"position_validation_ops_exact":True,"suffixes":suffixes,**checked,
 "new_opcodes":[],"official_resource_or_borrow_verifier_ran":False,"backend_refinement_proved":False,
 "mathematical_proof":"THEORY_ZH.md; not a sampled kernel-equivalence run",
 "new_HIA_verifier_calls":0,"new_builds":0,"new_native_calls":0,"new_Gram_evaluations":0,"new_model_calls":0,
 "cpu_ns":time.process_time_ns()-cpu,"wall_ns":time.perf_counter_ns()-wall}
if __name__=="__main__":
 result=main();raw=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
 with (HERE/"STATIC_SOURCE_CHECK.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 print(json.dumps({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"result":result}))
