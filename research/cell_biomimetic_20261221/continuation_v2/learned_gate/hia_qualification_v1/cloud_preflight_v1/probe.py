import hashlib,json,pathlib,time
root=pathlib.Path("/content/hepta_jobs/49867612-9f47-4753-984e-59ed42e7958a/work/learned_gate_capsule_run_v1")
pins={"source/FROZEN_SOURCE.json":"3ac75e5a5e873aa8111add481b5109f971f120fdaf1a88d20b48e4e4c66b7c5e","evidence_v1/MANIFEST.json":"472b4f4bf3ef9919918840d3d5ea703144eca15e5940a62f46b96f5f939ef414","verification_v1/VERIFICATION.json":"f8550492382901a0ece229ea05be967e2d9772b573874b92f9c85f6370e4e014","CAPSULE_RESULT.json":"343e7163ea144e7c36a25f8afed8bf028163ed5373c336eaf440025bf298d46a"}
rows=[];missing=[]
for name,want in pins.items():
    p=root/name;exists=p.is_file() and not p.is_symlink()
    raw=p.read_bytes() if exists else None
    actual=hashlib.sha256(raw).hexdigest() if raw is not None else None
    rows.append({"path":name,"exists":exists,"sha256":actual,"expected_sha256":want,"matches":actual==want})
if all(r["matches"] for r in rows):
    manifest=json.loads((root/"evidence_v1/MANIFEST.json").read_text())
    missing=[r["path"] for r in manifest["files"] if not (root/"evidence_v1"/r["path"]).is_file()]
result={"status":"PASS_METADATA_AND_FILE_PRESENCE" if all(r["matches"] for r in rows) and not missing else "FAIL_ORIGINAL_INPUT_AVAILABILITY","root":str(root),"metadata":rows,"missing_scientific_files":missing,"scientific_file_bytes_not_rechecked":True,"new_fits":0,"native_calls":0,"original_data_modified":False,"unix_seconds":time.time()}
p=pathlib.Path.cwd()/"upstream-gate-admission.json"
with p.open("x") as f:f.write(json.dumps(result,sort_keys=True,indent=2)+"\n")
print(json.dumps(result,sort_keys=True),flush=True)
