"""Independent structural checker for a claimed source-only local CSE."""
import hashlib, json
EXPECTED_ORIGINAL_SHA="293523c2ad22ae8a197968c20dad76cc1d8829ad5cb52137ad6fa375f66a711f"
def check(before_raw,after_raw,proof):
    if hashlib.sha256(before_raw).hexdigest()!=EXPECTED_ORIGINAL_SHA:
        raise ValueError("original SHA")
    if proof["original_sha256"]!=EXPECTED_ORIGINAL_SHA or proof["candidate_sha256"]!=hashlib.sha256(after_raw).hexdigest() or proof["candidate_bytes"]!=len(after_raw):
        raise ValueError("proof byte binding")
    old=json.loads(before_raw);new=json.loads(after_raw)
    if {k:v for k,v in old.items() if k!="functions"}!={k:v for k,v in new.items() if k!="functions"}:
        raise ValueError("module fields changed")
    if len(old["functions"])!=len(new["functions"]):raise ValueError("function count")
    certificates={}
    for row in proof["nodes"]:
        key=(row["function"],row["block"])
        if key in certificates:raise ValueError("duplicate certificate")
        certificates[key]=row["nodes"]
    consumed=set();kept=removed=0;counts={};details=[]
    for fo,fn in zip(old["functions"],new["functions"]):
        if {k:v for k,v in fo.items() if k!="blocks"}!={k:v for k,v in fn.items() if k!="blocks"}:
            raise ValueError("function header changed")
        if len(fo["blocks"])!=len(fn["blocks"]):raise ValueError("block count")
        targets={b["id"]:[p["type"] for p in b["params"]] for b in fn["blocks"]}
        if len(targets)!=len(fn["blocks"]):raise ValueError("block identity")
        for bo,bn in zip(fo["blocks"],fn["blocks"]):
            if {k:v for k,v in bo.items() if k not in ("ops","term")}!={k:v for k,v in bn.items() if k not in ("ops","term")}:
                raise ValueError("block header changed")
            key=(fo["name"],bo["id"]);consumed.add(key)
            entries=certificates[key]
            if len(entries)!=len(bo["ops"]):raise ValueError("not one map per original node")
            subst={};retained={};next_new=0;local_kept=local_removed=0
            def representative(name):
                used=set()
                while name in subst:
                    if name in used:raise ValueError("alias cycle")
                    used.add(name);name=subst[name]
                return name
            for oi,(op,entry) in enumerate(zip(bo["ops"],entries)):
                if entry["original_index"]!=oi or entry["opcode"]!=op["op"] or entry["original_outputs"]!=[x["name"] for x in op["out"]]:
                    raise ValueError("node identity")
                args=[representative(x) for x in op["args"]]
                if entry["action"]=="KEEP":
                    expected={**op,"args":args}
                    if next_new>=len(bn["ops"]) or entry["new_index"]!=next_new or bn["ops"][next_new]!=expected:
                        raise ValueError("retained operation differs")
                    retained[oi]=(next_new,bn["ops"][next_new])
                    next_new+=1;kept+=1;local_kept+=1
                elif entry["action"]=="REUSE":
                    wi=entry["witness_original_index"]
                    if not isinstance(wi,int) or not 0<=wi<oi or wi not in retained:
                        raise ValueError("witness must be earlier retained node in this block")
                    ni,witness=retained[wi]
                    if len(op["out"])!=1 or len(witness["out"])!=1:
                        raise ValueError("single scalar output required")
                    output=op["out"][0];target=witness["out"][0]
                    if output["type"]!=target["type"] or entry["representative"]!=target["name"] or entry["output_type"]!=output["type"] or entry["representative_new_index"]!=ni:
                        raise ValueError("representative identity/type")
                    if entry["normalized_arguments"]!=args or entry["attributes"]!=op["attrs"]:
                        raise ValueError("normalized node proof")
                    if op["op"]!=witness["op"] or op["attrs"]!=witness["attrs"]:
                        raise ValueError("opcode or attribute mutation")
                    if op["op"]=="const":
                        value=op["attrs"].get("value")
                        if type(value) is not int or abs(value)>(1<<53)-1 or args or witness["args"]:
                            raise ValueError("constant admission")
                    elif op["op"]=="int.mul.checked":
                        if len(args)!=2 or args!=witness["args"]:
                            raise ValueError("checked mul ordered arguments differ")
                    else:raise ValueError("resource or unapproved node removed")
                    if output["name"] in subst:raise ValueError("duplicate alias")
                    subst[output["name"]]=target["name"];removed+=1;local_removed+=1
                    counts[op["op"]]=counts.get(op["op"],0)+1
                else:raise ValueError("unknown node action")
            if next_new!=len(bn["ops"]):raise ValueError("extra candidate nodes")
            term=json.loads(json.dumps(bo["term"]))
            if term["op"]=="branch":
                term["cond"]=representative(term["cond"])
                for side in ("then","else"):
                    term[side]["args"]=[representative(x) for x in term[side]["args"]]
            elif term["op"]=="jump":
                term["args"]=[representative(x) for x in term["args"]]
            elif term["op"]=="ret":
                term["values"]=[representative(x) for x in term["values"]]
            else:raise ValueError("unknown terminator")
            if term!=bn["term"]:raise ValueError("control-flow or terminator changed")
            known={p["name"]:p["type"] for p in bn["params"]}
            for op in bn["ops"]:
                if any(x not in known for x in op["args"]):raise ValueError("forward or nonlocal candidate SSA use")
                if op["op"]=="int.mul.checked":
                    if len(op["out"])!=1 or len(op["args"])!=2 or any(known[x]!=op["out"][0]["type"] for x in op["args"]):
                        raise ValueError("candidate checked mul types")
                for value in op["out"]:
                    if value["name"] in known:raise ValueError("duplicate candidate SSA name")
                    known[value["name"]]=value["type"]
            def edge(e):
                if e["target"] not in targets or any(x not in known for x in e["args"]):
                    raise ValueError("edge target or SSA use")
                if [known[x] for x in e["args"]]!=targets[e["target"]]:
                    raise ValueError("edge argument types")
            if term["op"]=="branch":
                if known.get(term["cond"])!="bool":raise ValueError("branch condition type")
                edge(term["then"]);edge(term["else"])
            elif term["op"]=="jump":edge(term)
            elif [known.get(x) for x in term["values"]]!=fn["returns"]:
                raise ValueError("return type")
            details.append({"function":fo["name"],"block":bo["id"],"kept":local_kept,"removed":local_removed})
    if consumed!=set(certificates):raise ValueError("extra certificate")
    if counts!=proof["removed_by_opcode"]:raise ValueError("reuse totals")
    return {"schema":"pft.unit9-block-local-cse-structural-check.v1",
      "status":"STATIC_LOCAL_REUSE_AND_ALL_REFERENCES_CHECKED",
      "original_sha256":EXPECTED_ORIGINAL_SHA,"candidate_sha256":proof["candidate_sha256"],
      "original_nodes":kept+removed,"retained_nodes":kept,"reused_nodes":removed,
      "removed_by_opcode":counts,"block_count":len(details),"blocks":details,
      "all_resource_operations_retained_in_original_order":True,
      "all_non_reused_operations_retained_after_alias_substitution":True,
      "control_flow_edges_and_headers_unchanged":True,
      "retained_first_checked_multiply":True,
      "source_only_not_official_verifier_or_backend_refinement":True,
      "new_native_calls":0,"new_HIA_compilations":0,"new_Gram_evaluations":0}
