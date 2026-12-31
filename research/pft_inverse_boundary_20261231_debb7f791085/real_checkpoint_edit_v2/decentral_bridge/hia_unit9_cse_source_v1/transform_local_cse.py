"""Source-only block-local CSE for one frozen Core; no compiler/native import."""
import copy, hashlib, json
ORIGINAL_SHA256="293523c2ad22ae8a197968c20dad76cc1d8829ad5cb52137ad6fa375f66a711f"
LITERAL_LIMIT=(1<<53)-1
def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True)
def resolve(name,aliases):
    seen=set()
    while name in aliases:
        if name in seen: raise ValueError("CSE alias cycle")
        seen.add(name);name=aliases[name]
    return name
def normalized_term(term,aliases):
    term=copy.deepcopy(term)
    if term["op"]=="branch":
        term["cond"]=resolve(term["cond"],aliases)
        for edge in ("then","else"):
            term[edge]["args"]=[resolve(x,aliases) for x in term[edge]["args"]]
    elif term["op"]=="jump":
        term["args"]=[resolve(x,aliases) for x in term["args"]]
    elif term["op"]=="ret":
        term["values"]=[resolve(x,aliases) for x in term["values"]]
    else: raise ValueError("unsupported original terminator")
    return term
def key_for(op,types):
    if len(op["out"])!=1: return None
    typ=op["out"][0]["type"]
    if op["op"]=="const":
        value=op["attrs"].get("value")
        if type(value) is int and abs(value)<=LITERAL_LIMIT:
            return ("const",typ,canonical(op["attrs"]))
    elif op["op"]=="int.mul.checked":
        if len(op["args"])!=2 or any(types[x]!=typ for x in op["args"]):
            raise ValueError("checked mul typed operands differ")
        return ("int.mul.checked",typ,tuple(op["args"]),canonical(op["attrs"]))
    return None
def transform(raw):
    if hashlib.sha256(raw).hexdigest()!=ORIGINAL_SHA256:
        raise ValueError("original Core SHA mismatch")
    original=json.loads(raw);candidate=copy.deepcopy(original)
    mapping=[];totals={"const":0,"int.mul.checked":0}
    for original_fn,new_fn in zip(original["functions"],candidate["functions"]):
        for block,new_block in zip(original_fn["blocks"],new_fn["blocks"]):
            aliases={};seen={};types={p["name"]:p["type"] for p in block["params"]}
            new_ops=[];nodes=[]
            for index,op0 in enumerate(block["ops"]):
                if any(x not in types for x in op0["args"]):
                    raise ValueError("nonlocal or forward original SSA argument")
                op=copy.deepcopy(op0);op["args"]=[resolve(x,aliases) for x in op0["args"]]
                key=key_for(op,types)
                node={"original_index":index,"opcode":op0["op"],
                      "original_outputs":[v["name"] for v in op0["out"]]}
                if key is not None and key in seen:
                    prior_name,prior_index,prior_newindex=seen[key]
                    output=op0["out"][0]
                    aliases[output["name"]]=prior_name
                    totals[op0["op"]]+=1
                    node.update({"action":"REUSE","representative":prior_name,
                        "witness_original_index":prior_index,"representative_new_index":prior_newindex,
                        "output_type":output["type"],"normalized_arguments":op["args"],
                        "attributes":op["attrs"]})
                else:
                    node.update({"action":"KEEP","new_index":len(new_ops)})
                    if key is not None:seen[key]=(op["out"][0]["name"],index,len(new_ops))
                    new_ops.append(op)
                for value in op0["out"]:
                    if value["name"] in types:raise ValueError("duplicate local SSA output")
                    types[value["name"]]=value["type"]
                nodes.append(node)
            new_block["ops"]=new_ops;new_block["term"]=normalized_term(block["term"],aliases)
            mapping.append({"function":original_fn["name"],"block":block["id"],"nodes":nodes})
    candidate_raw=(json.dumps(candidate,sort_keys=True,indent=2,ensure_ascii=True)+"\n").encode()
    proof={"schema":"pft.unit9-block-local-cse-node-map.v1","original_sha256":ORIGINAL_SHA256,
      "candidate_sha256":hashlib.sha256(candidate_raw).hexdigest(),
      "candidate_bytes":len(candidate_raw),"literal_abs_le":LITERAL_LIMIT,
      "allowed_reuse":["const","int.mul.checked"],"removed_by_opcode":totals,
      "nodes":mapping,"official_verifier_run":False,"new_native_calls":0}
    return candidate_raw,proof
