import hashlib,json,pathlib
p=pathlib.Path("/home/qian-qi/hepta-decentralized-b949-20261229/quadratic-frozen-cloud-20261230-v1/inspect_05.stdout.private.json")
if p.stat().st_size>1048576:
    raise RuntimeError("inspection record too large")
raw=p.read_bytes()
value=json.loads(raw)
fields=[]
wanted={"state","error_code","submit_attempts","cloud_execution_stopped","updated_at","code_sha256","payload_sha256","outcome"}
def walk(x,path=(),depth=0):
    if depth>12:
        return
    if isinstance(x,dict):
        for key,item in x.items():
            if key in wanted and (item is None or isinstance(item,(str,int,float,bool))):
                fields.append({"path":".".join(path+(key,)),"value":item})
            if isinstance(item,(dict,list)):
                walk(item,path+(key,),depth+1)
    elif isinstance(x,list):
        for index,item in enumerate(x[:64]):
            walk(item,path+(str(index),),depth+1)
walk(value)
record={"schema":"hepta.original-cloud-inspection-selected-fields.v1","request_id":"b949-quadratic-frozen-four-seed-20261230-v1","original_stdout_sha256":hashlib.sha256(raw).hexdigest(),"selected_fields":fields,"new_inspections":0,"new_training_submissions":0}
out=p.parent/"inspect_05.selected_fields.safe.json"
with out.open("x") as f:
    f.write(json.dumps(record,indent=2)+"\n")
out.chmod(0o600)
print(json.dumps(record),flush=True)
