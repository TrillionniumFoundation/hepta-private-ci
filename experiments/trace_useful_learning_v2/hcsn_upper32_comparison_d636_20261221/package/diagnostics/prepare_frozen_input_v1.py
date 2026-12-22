import hashlib,json,pathlib,subprocess,time,os
root=pathlib.Path("/private/tmp/hepta-hcsn-upper32-comparison-d01ae8c518bc-v1")
repo="/private/tmp/hepta-trace-publish-d01ae8c518bc/repo.git"
inventory=pathlib.Path("/private/tmp/hepta-trace-publish-d01ae8c518bc/payload/experiments/trace_useful_learning_v2/latest_main_dc6deeb_20261221/root/inventory/tools_delta.json")
prefix="tools/hcsn/reflected_comparison_20261221/"
rows=[x for x in json.loads(inventory.read_text()) if x["path"].startswith(prefix)]
assert len(rows)==47, len(rows)
dest=root/"source"
assert not dest.exists(),str(dest)
dest.mkdir(parents=True)
env=dict(os.environ,GIT_OPTIONAL_LOCKS="0")
files=[]
for x in rows:
 m=x["after"]; path=x["path"]; assert m["type"]=="blob" and m["mode"]=="100644"
 raw=subprocess.check_output(["git","--git-dir="+repo,"cat-file","blob",m["sha"]],env=env)
 assert len(raw)==m["size"],path
 blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
 assert blob==m["sha"],path
 out=dest/path;out.parent.mkdir(parents=True,exist_ok=True)
 with out.open("xb") as f:f.write(raw)
 files.append({"path":path,"bytes":len(raw),"git_blob":blob,"sha256":hashlib.sha256(raw).hexdigest()})
receipt={"schema":"joint-upper32-frozen-input-extraction-v1","snapshot":"dc6deeb06c42da6d304a80c97817fe3ef43f577a","read_only_object_database":repo,"inventory":str(inventory),"inventory_sha256":hashlib.sha256(inventory.read_bytes()).hexdigest(),"file_count":len(files),"files":files,"scientific_execution_started":False,"model_calls":0,"completed_unix":time.time()}
out=root/"FROZEN_47_EXTRACTION.json"
with out.open("x") as f:json.dump(receipt,f,ensure_ascii=False,indent=2);f.write("\n")
print(json.dumps({"receipt":str(out),"receipt_sha256":hashlib.sha256(out.read_bytes()).hexdigest(),"files":len(files),"bytes":sum(x["bytes"] for x in files),"scientific_execution_started":False}))

