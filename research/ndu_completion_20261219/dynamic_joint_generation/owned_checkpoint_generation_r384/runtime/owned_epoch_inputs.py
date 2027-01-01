"""Exact prepared inputs; no target, old task or provider is invoked."""
import hashlib
import json
from owned_epoch_support import need

INPUT_PINS = json.loads(r'''{"CURRENT.context_ndu.pt":{"bytes":3597523,"sha256":"3666b2c57055a86299e3e81bcf945e1f458b2f5588e81109cde4af8176851494"},"image.config.json":{"bytes":1267,"sha256":"15e1ea37abf65fdcc5bbb32b3e5d9a0fcb989b5845bf4f97e950f5932520c6d9"},"speech.config.json":{"bytes":1388,"sha256":"d066de8b22d6d6865e252a40343853c46ca3a5cdaab3f860814af934181bb5a1"},"H_PARENT_RAW.bin":{"bytes":241792,"sha256":"4843c69f2c0d8e72a545a9b82442766e465bef0f0a2f1dc0669719eb6d583b6d"},"H_PARENT_META.json":{"bytes":1850391,"sha256":"e20cceff9d9bd551a3b57c3ec2d2196169f5697df90535f80cca34ecea4e12fe"},"H_PARENT_BINDING.json":{"bytes":78887,"sha256":"dba0415832705e78491b42e6f531b907237085dee24fab66be32d11cd810ec75"}}''')
BINDING_PIN = (12031, "dee88b52266072b23d4261387383f7e690428543dba227214b515f2b0727d778")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",",":"),
                      allow_nan=False).encode("ascii")


def input_copy(inputs, binding, meter, retained):
    need(type(inputs) is dict and set(inputs) == set(INPUT_PINS), "six exact inputs")
    owned = {}
    for name, pin in INPUT_PINS.items():
        raw = inputs[name]
        need(type(raw) is bytes and len(raw) == pin["bytes"], "immutable input size")
        observed = meter.perform("OPENING", "input-hash:"+name,
            {"input_hash_bytes": len(raw)}, lambda raw=raw: hashlib.sha256(raw).hexdigest())
        need(observed == pin["sha256"], "input identity:"+name)
        owned[name] = raw
        retained.setdefault("inputs", {})[name] = dict(pin)
    need(type(binding) is bytes and len(binding) == BINDING_PIN[0], "public48 binding")
    observed = meter.perform("OPENING", "public-binding-hash",
        {"input_hash_bytes": len(binding)}, lambda: hashlib.sha256(binding).hexdigest())
    need(observed == BINDING_PIN[1], "original complete48 declaration")
    return owned, json.loads(binding)


def decode_parents(inputs, retained, meter):
  def sha(raw):
    return meter.perform("OPENING", "parent-hash", {"input_hash_bytes": len(raw)},
                         lambda: hashlib.sha256(raw).hexdigest())
  def exact(raw, pin, label):
    need(type(raw) is bytes and (len(raw), sha(raw)) == tuple(pin), "exact " + label)
  raw,meta_raw,binding_raw=(inputs[n] for n in ("H_PARENT_RAW.bin","H_PARENT_META.json","H_PARENT_BINDING.json"))
  need(len(raw)<=524288 and len(meta_raw)<=3145728 and len(binding_raw)<=262144,
    "fixed parent input caps")
  binding=json.loads(binding_raw)
  need(binding["schema"]=="hepta.handoff.parents.binding.v1" and
    binding["selected_parent_cases"]==["T0","T1"] and
    binding["original_normal_collection_complete"] is False,"original parent scope")
  need(sha(canonical(binding["verification_lineage"]))=="38e3bcb1054476395597fa3318a051f09dc4bc6ef18b9396e9bd240ce9ad8410" and
    binding["missing_remote_artifact"]=="Q2_SUBMITTED_SOURCE.original.py","fixed new and historical acceptance lineage")
  for name,value in (("H_PARENT_RAW.bin",raw),("H_PARENT_META.json",meta_raw)):
    pin=binding["parent_files"][name]
    exact(value,(pin["bytes"],pin["sha256"]),name)
  required={"Q2_RAW00.bin":(3974784,"5e7df2aa5fb4c76b6a7f924ddce8d29da9a74f7eebd856b8392c75585802babd"),
   "Q2_META00.jsonpart":(2120367,"bf75a6b6889178f647f65b685024d648056001b935773e78cdd447b085cae093"),
   "Q2_EVIDENCE_INDEX.json":(196272,"244666ef34c2bbd6d38efdf04c0e7e8d7ce50a30c468975e1278096ec47922e0"),
   "PORTABLE_RESULT.private.json":(21067,"4fe3162dfe8b77cad543f234f1e66c77f6fb076d1ab5a3cb6aedaa64b03019c6")}
  need(all(binding["original_source_pins"][n]==dict(bytes=p[0],sha256=p[1]) for n,p in required.items()),
    "fixed accepted original parent lineage")
  meta=json.loads(meta_raw)
  need(meta["schema"]=="hepta.handoff.parents.raw-reference.v1" and
    set(meta["parents"])=={"image","speech"} and
    meta["original_source_pins"]==binding["original_source_pins"],"prepared parent schema")
  values={}
  offset=0
  for row in meta["raw_rows"]:
    ident=row["id"]
    need(type(ident) is int and ident>=0 and ident not in values and row["offset"]==offset and
      type(row["bytes"]) is int and row["bytes"]>=0 and offset+row["bytes"]<=len(raw),
      "complete nonoverlapping selected raw rows")
    value=raw[offset:offset+row["bytes"]]
    exact(value,(row["bytes"],row["sha256"]),"selected parent raw field")
    values[ident]=value
    offset+=len(value)
  need(offset==len(raw) and len(values)<=863,"all prepared parent bytes accounted")
  visited=[0]
  def undo(item,depth=0):
    visited[0]+=1
    need(depth<=80 and visited[0]<=500000,"bounded parent reference tree")
    if type(item) is dict:
      if "__q2_raw__" in item:
        need(set(item)=={"__q2_raw__"} and type(item["__q2_raw__"]) is int and
          item["__q2_raw__"] in values,"actual parent raw reference")
        return values[item["__q2_raw__"]]
      if "__q2_tuple__" in item:
        need(set(item)=={"__q2_tuple__"} and type(item["__q2_tuple__"]) is list,"actual tuple")
        return tuple(undo(v,depth+1) for v in item["__q2_tuple__"])
      return {k:undo(v,depth+1) for k,v in item.items()}
    if type(item) is list:
      return [undo(v,depth+1) for v in item]
    return item
  parents=undo(meta["parents"])
  retained["prepared_parent_binding"]=binding
  retained["parents"]=parents
  retained["original_parent_source_reexecuted"]=False
  return parents,binding

