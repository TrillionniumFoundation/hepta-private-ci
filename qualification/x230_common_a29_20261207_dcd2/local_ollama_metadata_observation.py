import json,os,time,urllib.request
from pathlib import Path
out=Path("/home/qian/hepta-live-dcd208/x230-local-ollama-readonly-01.json")
if out.exists():raise RuntimeError("read-only observation already recorded; do not repeat")
result={"schema":"hepta.x230.local-ollama-metadata-observation.v1","model_calls":0,"pulls":0,"server_mutations":0,"observations":[]}
for endpoint in ["/api/version","/api/tags"]:
    started=time.monotonic()
    item={"endpoint":"http://127.0.0.1:11434"+endpoint,"method":"GET"}
    try:
        with urllib.request.urlopen(item["endpoint"],timeout=3) as response:
            data=response.read(2097153)
            if len(data)>2097152:raise RuntimeError("metadata exceeds bound")
            item.update(http_status=response.status,body=json.loads(data),status="observed")
    except Exception as error:
        item.update(status="unavailable",error_type=type(error).__name__,error=str(error))
    item["wall_seconds"]=time.monotonic()-started
    result["observations"].append(item)
    if item["status"]!="observed":break
result["status"]="metadata_observed" if len(result["observations"])==2 and all(x["status"]=="observed" for x in result["observations"]) else "local_endpoint_unavailable"
data=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
with out.open("xb") as f:
    os.chmod(out,0o600);f.write(data);f.flush();os.fsync(f.fileno())
print(json.dumps(result,sort_keys=True),flush=True)
