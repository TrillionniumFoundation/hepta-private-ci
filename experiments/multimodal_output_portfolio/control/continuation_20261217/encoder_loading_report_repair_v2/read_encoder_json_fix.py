import hashlib,json,pathlib
root=pathlib.Path("/tmp/hepta-ndu-root-20261218-recovered")
d=json.loads((root/"encoder_json_fix_packet.json").read_text());checks=[]
def ck(label,ok):
    checks.append({"label":label,"passed":bool(ok)})
    if not ok: raise ValueError(label)
def ident(s):
    b=s.encode()
    return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
for pair,record in zip(d["pairs"],d["delta"]["records"],strict=True):
    ck("record label "+pair["key"],pair["key"]==record["name"])
    old=ident(pair["old"]); new=ident(pair["next"])
    for k in ("bytes","sha256","git_blob"):
        ok=record["preimage_git"] if k=="git_blob" else record["preimage_"+k]
        ck(pair["key"]+" old "+k,old[k]==ok)
        ck(pair["key"]+" new "+k,new[k]==record["candidate"][k])
    out=pair["old"]
    for i,r in enumerate(record["replacements"]):
        ck(pair["key"]+" unique old "+str(i),out.count(r["old"])==1)
        out=out.replace(r["old"],r["new"])
    ck(pair["key"]+" exact forward",out==pair["next"])
    for i,r in reversed(list(enumerate(record["replacements"]))):
        ck(pair["key"]+" unique new "+str(i),out.count(r["new"])==1)
        out=out.replace(r["new"],r["old"])
    ck(pair["key"]+" exact inverse",out==pair["old"])
old=json.loads(d["old_manifest"]);new=json.loads(d["new_manifest"]);meta=d["delta"]["closure"]
ck("old closure Git",ident(d["old_manifest"])["git_blob"]==meta["preimage_git"])
for k in ("bytes","sha256","git_blob"):ck("new closure "+k,ident(d["new_manifest"])[k]==meta["candidate"][k])
for name in meta["unchanged_other_source_tuples"]:
    ck("unchanged source "+name,new["sources"][name]==old["sources"][name])
ck("manifest key set unchanged",set(new)==set(old))
ck("only four declared manifest paths changed",{k for k in new if new[k]!=old[k]}=={"sources","revision","predecessor_source_manifest_git","predecessor_status"})
for k in set(old)-{"sources","revision","predecessor_source_manifest_git","predecessor_status"}:ck("same manifest "+k,old[k]==new[k])
ck("five-source bytes72182",len(new["sources"])==5 and sum(s["bytes"] for s in new["sources"].values())==72182)
ck("raw strict loading four-key guard retained",all('need(not any(loading.get(k) for k in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")), "INCOMPLETE_LOAD")' in p["old"] and 'need(not any(loading.get(k) for k in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")), "INCOMPLETE_LOAD")' in p["next"] for p in d["pairs"][:1]))
out={"schema":"hepta.encoder-report-json.root-text-review.v1","check_count":len(checks),"checks":checks,"candidate_execution":False,"AST":False,"model_forward_executed":False,"scientific_body_unchanged_by_exact_delta":True}
(root/"encoder_json_fix_ROOT_RECEPTION.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps({"passed":True,"checks":len(checks)}))
