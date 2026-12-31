"""Source-only structural/SSA check; not official verification or execution."""
import hashlib,json
from pathlib import Path
PREFIX_BLOCKS=("entry","dimensions","exact_length","validate_test","zero_test","zero_write")
ALLOWED={"const","buffer.len","buffer.load.u64.le","buffer.store.u64.le","call","select","int.cast","int.add.checked","int.sub.checked","int.mul.checked","int.div.checked","int.shl.checked","int.shr.checked","int.add.wrap","int.sub.wrap","bit.and","bit.or","bool.and","bool.or","compare.eq","compare.ne","compare.lt","compare.le","compare.gt","compare.ge"}
REPLACED={"validate_word","col_prepare"}
REMOVED={"validate_zero","zero_encoding","validate_odd","validate_shift","validate_coupled","validate_high_shift","bad_reserved","bad_zero","bad_odd","bad_shift","bad_coupled"}
ADDED={"validate_zero_exp","validate_raw_zero","validate_range","validate_min_exp","validate_grid_route","validate_grid_bits","col_normal","col_large_exp","col_small_exp","col_odd_test","col_odd_step","col_odd_shift","col_normalized_bound","col_coupled_route","col_coupled_high","col_store","bad_nonfinite","bad_subnormal","bad_range","bad_grid_exp","bad_grid_fraction","internal_decode"}
def require(ok,msg):
 if not ok:raise ValueError(msg)
def check(core,reference):
 require(core["schema"]=="hepta.hia.program.v9","schema")
 functions={f["name"]:f for f in core["functions"]}
 require(len(functions)==3 and set(functions)=={"unit53_add_bank4","unit9_finalize_bank4","pft_unit_f64_bytes_gram9"},"function roster")
 signatures={name:([p["type"] for p in f["params"]],f["returns"]) for name,f in functions.items()}
 totals={}
 for name,f in functions.items():
  blocks={b["id"]:b for b in f["blocks"]};require(len(blocks)==len(f["blocks"]),"duplicate block")
  require(f["params"]==blocks[f["entry"]]["params"] and f["returns"]==["u32"],"signature")
  count=0
  def edge(edge,values):
   require(edge["target"] in blocks,"edge target")
   expected=[p["type"] for p in blocks[edge["target"]]["params"]]
   require(all(a in values for a in edge["args"]),"edge SSA")
   require([values[a] for a in edge["args"]]==expected,"edge types")
  for block in f["blocks"]:
   values={p["name"]:p["type"] for p in block["params"]}
   require(len(values)==len(block["params"]),"duplicate parameter")
   for op in block["ops"]:
    count+=1;opcode=op["op"];args=op["args"];out=op["out"];types=[x["type"] for x in out]
    require(opcode in ALLOWED,"fixed supported opcode")
    require(all(x in values for x in args),"use before definition")
    ats=[values[x] for x in args]
    require(all(x["name"] not in values for x in out),"SSA overwrite")
    if opcode=="const":
     require(not args and len(types)==1,"const arity")
     value=op["attrs"]["value"];typ=types[0]
     if typ=="bool":require(type(value) is bool,"bool literal")
     else:
      require(type(value) is int,"integer literal")
      bits=64 if typ in ("usize","isize") else int(typ[1:])
      signed=typ.startswith("i")
      lo=-(1<<(bits-1)) if signed else 0;hi=(1<<(bits-1))-1 if signed else (1<<bits)-1
      require(lo<=value<=hi,"integer literal range")
    elif opcode in ("buffer.load.u64.le","buffer.store.u64.le","buffer.len"):
     if opcode=="buffer.load.u64.le":require(len(ats)==2 and ats[0] in ("readbuf","mutbuf") and ats[1]=="usize" and types==["u64"],"word load")
     elif opcode=="buffer.store.u64.le":require(ats==["mutbuf","usize","u64"] and not types,"word store")
     else:require(len(ats)==1 and ats[0] in ("readbuf","mutbuf") and types==["usize"],"buffer length")
    elif opcode=="call":require((ats,types)==signatures[op["attrs"]["function"]],"internal call type")
    elif opcode=="int.cast":require(len(ats)==len(types)==1 and op["attrs"]["mode"] in ("checked","wrap"),"cast")
    elif opcode=="select":require(len(ats)==3 and ats[0]=="bool" and ats[1]==ats[2] and types==[ats[1]],"select")
    elif opcode.startswith("compare."):require(len(ats)==2 and ats[0]==ats[1] and types==["bool"],"compare")
    elif opcode.startswith("bool."):require(ats==(["bool"] if opcode=="bool.not" else ["bool","bool"]) and types==["bool"],"boolean")
    elif opcode.startswith("bit."):require(len(ats)==(1 if opcode=="bit.not" else 2) and len(set(ats))==1 and types==[ats[0]],"bitwise")
    elif opcode.startswith("int."):require(len(ats)==2 and ats[0]==ats[1] and types==[ats[0]],"integer op")
    else:raise ValueError("unreviewed opcode "+opcode)
    for item in out:values[item["name"]]=item["type"]
   term=block["term"]
   if term["op"]=="ret":require(all(a in values for a in term["values"]) and [values[a] for a in term["values"]]==f["returns"],"return")
   elif term["op"]=="jump":edge(term,values)
   elif term["op"]=="branch":
    require(values.get(term["cond"])=="bool","branch condition");edge(term["then"],values);edge(term["else"],values)
   else:raise ValueError("terminator")
  totals[name]={"blocks":len(blocks),"operations":count}
 old={b["id"]:b for f in reference["functions"] if f["name"]=="pft_unit_f64_gram9" for b in f["blocks"]}
 new={b["id"]:b for b in functions["pft_unit_f64_bytes_gram9"]["blocks"]}
 require(set(new)==(set(old)-REMOVED)|ADDED,"raw parser main block delta")
 for name,b in old.items():
  if name not in REPLACED|REMOVED:require(new[name]==b,"untouched bank main block "+name)
 for name in PREFIX_BLOCKS:require(new[name]==old[name],"unchanged length/loop/zeroing block")
 refs={f["name"]:f for f in reference["functions"]}
 for name in ("unit53_add_bank4","unit9_finalize_bank4"):
  require(functions[name]==refs[name],"frozen private bank helper unchanged")
 for name in ("validate_word","validate_zero_exp","validate_raw_zero","validate_range","validate_min_exp","validate_grid_route","validate_grid_bits"):
  require(all(op["op"]!="buffer.store.u64.le" for op in new[name]["ops"]),"raw admission must not write")
 return {"schema":"pft.raw-f64-bank4-source-structure-check.v1","status":"SOURCE_SSA_TYPES_EDGES_AND_FROZEN_BANK_HELPERS_CHECKED",
  "functions":totals,"unchanged_length_loop_zeroing_blocks":list(PREFIX_BLOCKS),
  "private_helpers_exactly_unchanged":["unit53_add_bank4","unit9_finalize_bank4"],
  "replaced_main_blocks":sorted(REPLACED),"removed_main_blocks":sorted(REMOVED),"added_main_blocks":sorted(ADDED),
  "official_HIA_verifier_calls":0,"HIA_compile_calls":0,"native_calls":0,"Gram_evaluations":0,
  "arithmetic_semantics_or_backend_refinement_proved_by_checker":False}
if __name__=="__main__":
 root=Path(__file__).resolve().parent
 result=check(json.loads((root/"raw_f64_bank4.core.json").read_bytes()),json.loads((root/"reference.bank4.core.json").read_bytes()))
 print(json.dumps(result,sort_keys=True,indent=2))
