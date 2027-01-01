#!/usr/bin/env python3
"""Preserve the full stable-sort contract while recognizing already ordered input."""
import hashlib,importlib.util,re
from pathlib import Path
API_SHA256 = "f904021db08657da1d79b0207b15bd892c7337a32e7dd52c371df3155f7f7640"
API_PATH = Path(__file__).parent / "tests/fixtures/memory_projection_digest_stateless_author_v1.py"
api_bytes = API_PATH.read_bytes()
if hashlib.sha256(api_bytes).hexdigest() != API_SHA256:
    raise ValueError("ordered sorting requires the exact retained source author")
spec = importlib.util.spec_from_file_location("ordered_sort_retained_author", API_PATH)
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
BLOBS={"support":"3f635656b49cc43106252ea8dbca7aca5572277c","canonical":"396480394424b17b5209ee1acbbfc2a5dbecbb1d"}

def args(kind):
 return [("source","readbuf"),("work","mutbuf"),("base","usize"),("temp","usize"),("count","usize"),("mode","u64")]if kind=="canonical"else[("source","readbuf"),("work","mutbuf"),("count","usize")]

def ordered(kind):
 fields=args(kind);f=a.Function("complete_ordered_indices",fields,"bool",["read","trap"])
 f.jump("loop",list(f.params.values())+[a.c(f,1,"usize")])
 p=f.block("loop",fields+[("index","usize")]);f.branch(a.compare(f,"lt",p["index"],p["count"]),"compare",list(p.values()),"yes",[])
 p=f.block("compare",fields+[("index","usize")]);left=a.sub(f,p["index"],a.c(f,1,"usize"));right=p["index"]
 if kind=="canonical":
  def get(index):
   at=a.add(f,p["base"],f.op("usize","int.mul.checked",[index,a.c(f,8,"usize")]))
   return a.cast(f,f.op("u64","buffer.load.u64.le",[p["work"],at]),"usize")
  result=f.call("u64","compare_indices",[p["source"],p["work"],p["mode"],get(left),get(right)])
 else:result=f.call("u32","compare_support",[p["source"],left,right])
 descending=a.compare(f,"eq",result,a.c(f,2,result.kind))
 f.branch(descending,"no",[],"advance",list(p.values()))
 p=f.block("advance",fields+[("index","usize")]);f.jump("loop",[p[name]for name,_ in fields]+[a.add(f,p["index"],a.c(f,1,"usize"))])
 f.block("yes",[]);f.ret(a.c(f,True,"bool"))
 f.block("no",[]);f.ret(a.c(f,False,"bool"))
 return f.render()

def wrapper(kind):
 fields=args(kind);f=a.Function("sort_indices",fields,None,["read","write","trap"]);p=f.params
 f.branch(a.compare(f,"gt",p["count"],a.c(f,1,"usize")),"check",list(p.values()),"full",list(p.values()))
 p=f.block("check",fields);is_sorted=f.call("bool","complete_ordered_indices",list(p.values()))
 f.branch(is_sorted,"already",list(p.values()),"full",list(p.values()))
 p=f.block("already",fields);extent=f.op("usize","int.mul.checked",[p["count"],a.c(f,8,"usize")])
 if kind=="support":
  f.call(None,"initialize_indices",[p["work"],p["count"]])
  base=a.c(f,0,"usize");temp=extent
 else:base,temp=p["base"],p["temp"]
 # The original merges end with both arrays holding this same stable order.
 f.op(None,"buffer.move_within",[p["work"],temp,base,extent]);f.ret()
 p=f.block("full",fields);f.call(None,"sort_indices_full_stable",list(p.values()));f.ret()
 return f.render()

def generate(reference,kind):
 assert kind in BLOBS
 blob=hashlib.sha1(b"blob "+str(len(reference)).encode()+b"\0"+reference).hexdigest()
 assert blob==BLOBS[kind],(kind,blob)
 text=reference.decode();starts=list(re.finditer(r"(?m)^fn (\w+)\(",text))
 parts={m.group(1):text[m.start():starts[i+1].start()if i+1<len(starts)else len(text)]for i,m in enumerate(starts)}
 original=parts["sort_indices"]
 assert "sort_indices_full_stable"not in text and "complete_ordered_indices"not in text
 preserved=original.replace("fn sort_indices(","fn sort_indices_full_stable(",1)
 text=text.replace(original,wrapper(kind),1)+preserved+ordered(kind)
 raw=text.encode()
 return raw,{"schema":"codex.hia.memory190.ordered-stable-sort.experiment.v1","kind":kind,"reference_blob":blob,"reference_sha256":hashlib.sha256(reference).hexdigest(),"source_sha256":hashlib.sha256(raw).hexdigest(),"source_bytes":len(raw),"original_sort_body_exact_apart_private_name":True,"unchanged_public_entry_and_validation":True,"complete_comparator_all_adjacent_pairs":True,"complete_workspace_equivalence_required":True,"no_population_reduction":True,"new_occurrence_cap":False,"native_calls":0,"rust_tests":0,"capacity_qualified":False}

CANDIDATE_SHA256 = {
    "support": "0606d29442a83ed48f65b018063be71cd0174558983bda2041860e74b340f1cd",
    "canonical": "d2a8cfbcaa927402cd2bc060d0bb34fa4c71d602b34e559db82a200d2102fb33",
}
MODULES = {"support": "knowledge_support_normalize", "canonical": "memory_projection_canonicalize"}


def recover(current, kind):
    """Return the complete fixed predecessor only after an exact round-trip."""
    if type(current) is not bytes or type(kind) is not str or kind not in BLOBS:
        raise ValueError("unknown ordered-sort source")
    if hashlib.sha256(current).hexdigest() != CANDIDATE_SHA256[kind]:
        raise ValueError("ordered-sort source differs from the complete candidate")
    text = current.decode()
    starts = list(re.finditer(r"(?m)^fn (\w+)\(", text))
    functions = {m.group(1): text[m.start():starts[i + 1].start() if i + 1 < len(starts) else len(text)]
                 for i, m in enumerate(starts)}
    if len(functions) != len(starts):
        raise ValueError("duplicate ordered-sort function")
    original = functions["sort_indices_full_stable"].replace(
        "fn sort_indices_full_stable(", "fn sort_indices(", 1
    )
    before = text.replace(functions["sort_indices"], original, 1)
    before = before.replace(functions["sort_indices_full_stable"], "", 1)
    before = before.replace(functions["complete_ordered_indices"], "", 1).encode()
    reproduced, _ = generate(before, kind)
    if reproduced != current:
        raise ValueError("ordered-sort source does not reproduce exactly")
    return before


def main():
    import argparse
    import json
    import sys
    if sys.flags.optimize:
        raise RuntimeError("ordered-sort source admission requires active assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--write", action="store_true")
    modes.add_argument("--check", action="store_true")
    options = parser.parse_args()
    receipts = []
    for kind, name in MODULES.items():
        path = options.repo / "hia" / (name + ".hepta")
        current = path.read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(current)).encode() + b"\0" + current).hexdigest()
        before = current if blob == BLOBS[kind] else recover(current, kind)
        generated, receipt = generate(before, kind)
        if options.write:
            path.write_bytes(generated)
        elif generated != current:
            raise ValueError("ordered-sort source differs from its complete author")
        receipts.append(receipt)
    print(json.dumps({"schema": "codex.hia.ordered-stable-sort.source.v1",
                      "modules": receipts, "native_calls": 0, "rust_tests": 0,
                      "capacity_qualified": False}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
