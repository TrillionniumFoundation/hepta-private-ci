import hashlib,json,pathlib
root=pathlib.Path("/tmp/hepta-ndu-root-20261218-recovered")
d=json.loads((root/"general_ndu_root_packet.json").read_text());checks=[]
def ck(label,ok):
    checks.append({"label":label,"passed":bool(ok)})
    if not ok: raise ValueError(label)
def identity(s):
    b=s.encode()
    return {"bytes":len(b),"lines":len(s.splitlines()),"sha256":hashlib.sha256(b).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
for f,key in zip(d["delivery"]["files"],("original","scope","peer"),strict=True):
    got=identity(d[key])
    for k in ("bytes","lines","sha256","git_blob"): ck(key+" "+k,got[k]==f[k])
for f in d["source_originals"]:
    got=identity(f["content"])
    for k in ("bytes","sha256","git_blob"):ck(f["path"]+" "+k,got[k]==f[k])
ck("one assumption replacement",d["original"].count(d["before"])==1 and d["updated"].count(d["after"])==1)
ck("forward exact",d["original"].replace(d["before"],d["after"])==d["updated"])
ck("inverse exact",d["updated"].replace(d["after"],d["before"])==d["original"])
out={"schema":"hepta.general-ndu.root-derivation-reception.v1","checks":checks,"check_count":len(checks),"updated_note":identity(d["updated"]),"amendment":{"before":d["before"],"after":d["after"],"formulas_changed":False},"candidate_execution":False,"arithmetic_experiment":False,"mathematical_derivation_review_is_not_machine_proof":True}
(root/"general_ndu_ROOT_RECEPTION.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps({"checks":len(checks),"updated_note":out["updated_note"]}))
