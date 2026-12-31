#!/usr/bin/env python3
"""Read-only CSE preview. No transformed Core, compiler import, or target execution."""
import argparse, collections, hashlib, json, pathlib, time
CORE_SHA = "293523c2ad22ae8a197968c20dad76cc1d8829ad5cb52137ad6fa375f66a711f"
EMITTER_SHA = "32b2d3462726775686f43380a8c5667dcb67a623f1851b89fa2009135567078e"
FRAMES = {"unit53_shift_term":3392,"unit9_accumulate":6320,"pft_unit_f64_gram9":3600}
LIMIT = (1 << 53) - 1
def canonical(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True)
def pinned(path, expected):
    raw = pathlib.Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("source identity mismatch")
    return raw
def words(typ):
    return 2 if typ in {"buffer","readbuf","mutbuf"} else 1
def frame_definition(fn):
    types = {}
    for block in fn["blocks"]:
        values = block["params"] + [v for op in block["ops"] for v in op["out"]]
        for v in values:
            if v["name"] in types:
                raise ValueError("duplicate SSA name")
            types[v["name"]] = v["type"]
    n = sum(words(t) for t in types.values())
    edge = max((sum(words(p["type"]) for p in b["params"]) for b in fn["blocks"]),default=0)
    calls = [op for b in fn["blocks"] for op in b["ops"] if op["op"] == "call"]
    call = max((sum(words(types[a]) for a in op["args"]) for op in calls),default=0)
    res = max((sum(words(v["type"]) for v in op["out"]) for op in calls),default=0)
    cursor = 8 + 8*(n + max(1,edge) + max(1,call) + max(1,res) + 4)
    return cursor, ((cursor+15)//16)*16
def preview(core):
    rows = []
    for fn in core["functions"]:
        cursor, frame = frame_definition(fn)
        if frame != FRAMES[fn["name"]]:
            raise ValueError("frame formula differs from frozen build")
        counts, blocks = collections.Counter(), []
        for block in fn["blocks"]:
            aliases, seen, removed = {}, {}, collections.Counter()
            def resolve(name):
                visited = set()
                while name in aliases:
                    if name in visited:
                        raise ValueError("alias cycle")
                    visited.add(name)
                    name = aliases[name]
                return name
            for op in block["ops"]:
                args = tuple(resolve(a) for a in op["args"])
                outs = op["out"]
                if len(outs) != 1 or words(outs[0]["type"]) != 1:
                    continue
                typ, key = outs[0]["type"], None
                if op["op"] == "const":
                    val = op["attrs"].get("value")
                    if type(val) is int and abs(val) <= LIMIT:
                        key = ("const",typ,canonical(op["attrs"]))
                elif op["op"] in {"int.add.checked","int.mul.checked"}:
                    key = (op["op"],typ,args,canonical(op["attrs"]))
                if key is None:
                    continue
                if key in seen:
                    aliases[outs[0]["name"]] = seen[key]
                    removed[op["op"]] += 1
                else:
                    seen[key] = outs[0]["name"]
            counts.update(removed)
            blocks.append({"block":block["id"],"original_ops":len(block["ops"]),
                "duplicate_ops_removed_preview":sum(removed.values()),
                "removed_by_opcode":dict(sorted(removed.items()))})
        nremoved = sum(counts.values())
        rows.append({"function":fn["name"],
            "original_ops":sum(len(b["ops"]) for b in fn["blocks"]),
            "original_frame":frame,"literal_and_two_op_CSE_removed":nremoved,
            "removed_by_opcode":dict(sorted(counts.items())),
            "estimated_default_frame_after_same_local_CSE":((cursor-8*nremoved+15)//16)*16,
            "blocks":blocks})
    return {"schema":"pft.unit9-readonly-local-CSE-work-estimate.v2",
        "algorithm":"Same-block exact constant reuse and ordered-operand checked add/mul CSE; no transformed Core is emitted.",
        "existing_Core_sha256":CORE_SHA,"default_emitter_sha256":EMITTER_SHA,
        "integer_literal_admission_abs_le":LIMIT,
        "larger_integer_constants_deliberately_omitted":True,
        "frames_assume_unchanged_default_emitter_and_no_machine_plan":True,
        "not_a_dynamic_instruction_count_or_speed_prediction":True,
        "functions":rows,"new_native_calls":0,"new_Gram_evaluations":0,
        "compiler_imports":0,"transformed_Core_written":False}
def main():
    p = argparse.ArgumentParser()
    p.add_argument("--core",required=True)
    p.add_argument("--emitter",required=True)
    a = p.parse_args()
    cpu, wall = time.process_time(), time.perf_counter()
    raw = pinned(a.core, CORE_SHA)
    pinned(a.emitter, EMITTER_SHA)
    result = preview(json.loads(raw))
    result["self_cpu_seconds"] = time.process_time()-cpu
    result["wall_seconds"] = time.perf_counter()-wall
    print(json.dumps(result,sort_keys=True,indent=2)+"\n",end="")
if __name__ == "__main__":
    main()
