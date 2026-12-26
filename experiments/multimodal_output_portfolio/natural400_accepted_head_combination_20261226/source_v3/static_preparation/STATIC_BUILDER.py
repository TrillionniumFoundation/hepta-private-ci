import ast, hashlib, json, os, pathlib, sys, time, traceback, zipfile
START=time.monotonic()
BASE=pathlib.Path("/home/qian-qi/work/ndu-natural400-accepted-head-combination-29c21622-20261226-v3")
PREFIX="experiments/multimodal_output_portfolio/natural400_accepted_head_combination_20261226/source_v3"
BASE.mkdir(parents=False,exist_ok=False)
def rec(raw): return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def put(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    failed=None
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if type(n) is not int or not 0<n<=len(view): raise OSError("Incomplete static write")
            view=view[n:]
        os.fsync(fd)
    except BaseException as e: failed=e
    finally:
        try:os.close(fd)
        except BaseException as e:
            if failed is None:failed=e
    if failed is not None:raise failed
    if path.read_bytes()!=raw:raise OSError("Static readback differs")
def js(path,obj):put(path,(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode())
out={}
try:
    envelope_raw=sys.stdin.buffer.read(1048577)
    if len(envelope_raw)>1048576:raise ValueError("Bounded complete static input")
    envelope=json.loads(envelope_raw)
    raw=envelope["source_packet"].encode("utf-8")
    if hashlib.sha256(raw).hexdigest()!="0a4a52e585fa34d838cf264180b6da7dbf567c497b6c2d6a6e9b4ca746e247cc":raise ValueError("Frozen v3 source packet bytes")
    put(BASE/"SOURCE_PACKET.original.json",raw)
    p=json.loads(raw)
    for name,text in envelope["revision_artifacts"].items():
        if pathlib.Path(name).name!=name:raise ValueError("Flat revision metadata")
        put(BASE/name,text.encode("utf-8"))
    if p["owned_work_root"]!=str(BASE) or p["source_prefix"]!=PREFIX:raise ValueError("Fixed source work")
    groups=(("science_files","SOURCE_MANIFEST.json","science_manifest",BASE/"frozen_source"),
            ("executor_files","EXECUTOR_MANIFEST.json","executor_manifest",BASE/"frozen_source/execution"))
    files={};checks=[]
    for key,mf,identity,root in groups:
        root.mkdir(parents=True,exist_ok=False)
        for name,text in p[key].items():
            if "/" in name or "\\" in name or pathlib.Path(name).name!=name:raise ValueError("Flat declared source")
            b=text.encode("utf-8");put(root/name,b)
            files[str((root/name).relative_to(BASE))]=rec(b)
        m=json.loads((root/mf).read_bytes())
        if rec((root/mf).read_bytes())["sha256"]!=p[identity]:raise ValueError("Original aggregate SHA")
        if set(m["files"])!=set(p[key])-{mf}:raise ValueError("Complete declared source membership")
        for name,wanted in m["files"].items():
            b=(root/name).read_bytes()
            if rec(b)!=wanted:raise ValueError("Declared static member identity")
            if name.endswith(".py"):
                tree=ast.parse(b.decode("utf-8"),filename=str(root/name))
                compile(tree,str(root/name),"exec",dont_inherit=True,optimize=0)
                checks.append({"file":str((root/name).relative_to(BASE)),"ast":True,
                               "compile_only":True,"candidate_imported":False,**rec(b)})
    old_base=pathlib.Path("/home/qian-qi/work/ndu-natural400-accepted-head-combination-29c21622-20261226-v2")
    old_roots=(("science",old_base/"frozen_source",BASE/"frozen_source",p["science_files"]),
               ("execution",old_base/"frozen_source/execution",BASE/"frozen_source/execution",p["executor_files"]))
    old_source=(old_base/"frozen_source/SOURCE_MANIFEST.json").read_bytes()
    old_executor=(old_base/"frozen_source/execution/EXECUTOR_MANIFEST.json").read_bytes()
    if rec(old_source)["sha256"]!="61996e3b20b5fc66b3d1224e1f9ba63cacf11432b4c83b4c199246239411dc07" or rec(old_executor)["sha256"]!="d3ac0085247b9c77f394dfc5553786427d318985a2e771735c3d44afcee84d6d":raise ValueError("Preserved failed-v2 manifests differ")
    compared=[];python_changed=[]
    for kind,old_root,new_root,texts in old_roots:
        for name in texts:
            before=(old_root/name).read_bytes();after=(new_root/name).read_bytes()
            compared.append({"kind":kind,"name":name,"before":rec(before),"after":rec(after),"exactly_equal":before==after})
            if name.endswith(".py") and before!=after:
                python_changed.append((kind,name))
                if (kind,name)!=("science","nmx_study.py"):raise ValueError("Unexpected Python revision")
                exact_before="            references=meter.call(\"combined_references\",after_generated,text_loader,image_loader,\n                initial,candidate,batch,restored_C,combined)\n".encode("utf-8")
                exact_after="            def reference_request():\n                # Loaders own file readers and caches, not model inputs.\n                # Bind their complete admitted evidence as ordinary values.\n                return {\"schema\":\"combined.reference-evidence-request.v1\",\n                    \"text\":{\"root\":str(text_loader.root),\"binding\":text_loader.binding,\n                        \"gate\":text_loader.gate,\"owner_identity\":text_loader.owner.identity},\n                    \"image\":{\"root\":str(image_loader.root),\"binding\":image_loader.binding,\n                        \"gate\":image_loader.gate,\"owner_identity\":image_loader.owner.identity},\n                    \"loader_internals_are_not_scientific_inputs\":True}\n            def checked_references(request,initial_value,candidate_value,batch_value,c_value,combined_value):\n                if request != reference_request():\n                    raise ValueError(\"Recorded original-reference evidence differs from live loaders\")\n                return after_generated(text_loader,image_loader,initial_value,candidate_value,\n                    batch_value,c_value,combined_value)\n            references=meter.call(\"combined_references\",checked_references,reference_request(),\n                initial,candidate,batch,restored_C,combined)\n".encode("utf-8")
                if before.count(exact_before)!=1 or before.replace(exact_before,exact_after)!=after:raise ValueError("Not the sole explicit evidence-context call replacement")
    if python_changed!=[("science","nmx_study.py")]:raise ValueError("Exact one-call request-record scientific delta")
    old_protocol=json.loads((old_base/"frozen_source/PROTOCOL.json").read_bytes())
    current_protocol=json.loads((BASE/"frozen_source/PROTOCOL.json").read_bytes())
    current_protocol.pop("preexecution_revision")
    old_protocol.pop("preexecution_revision")
    if current_protocol!=old_protocol:raise ValueError("Scientific protocol changed")
    old_plan=json.loads((old_base/"frozen_source/execution/PLAN_FIXED.json").read_bytes())
    current_plan=json.loads((BASE/"frozen_source/execution/PLAN_FIXED.json").read_bytes())
    allowed_plan={"source_manifest","owned_work_root","output_name","operator_key","preexecution_revision"}
    if {k:v for k,v in old_plan.items() if k not in allowed_plan}!={k:v for k,v in current_plan.items() if k not in allowed_plan}:raise ValueError("Scientific execution plan changed")
    js(BASE/"STATIC_V2_TO_V3_VERIFICATION.json",{"schema":"accepted-head-combination.actual-static-delta.v3",
       "passed":True,"compared_files":compared,"python_changed":python_changed,"old_protocol_fields_unchanged":True,
       "old_plan_scientific_fields_unchanged":True,"old_sources_not_written":True,"candidate_imports":0,"science":0})
    receipt={"schema":"accepted-head-combination.static-preparation.v3","passed":True,
      "source_manifest":p["science_manifest"],"executor_manifest":p["executor_manifest"],
      "packet":rec(raw),"files":files,"python_files_checked":len(checks),"ast_results":checks,
      "executable":sys.executable,"executable_identity":rec(pathlib.Path(sys.executable).read_bytes()),
      "python_version":sys.version,"runtime_job_id":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
      "candidate_imports":0,"model_calls":0,"bank_reads":0,"codec_calls":0,
      "qualification_calls":0,"source_bytes_changed":False,"wall_seconds":time.monotonic()-START}
    js(BASE/"STATIC_PREPARATION.json",receipt)
    publication=[]
    for n,text in p["science_files"].items():publication.append({"path":PREFIX+"/"+n,"content":text,**rec(text.encode())})
    for n,text in p["executor_files"].items():publication.append({"path":PREFIX+"/execution/"+n,"content":text,**rec(text.encode())})
    publication.append({"path":PREFIX+"/preparation/STATIC_PREPARATION.json",
                        "content":(BASE/"STATIC_PREPARATION.json").read_text(),**rec((BASE/"STATIC_PREPARATION.json").read_bytes())})
    for name in ("MINIMAL_V2_TO_V3.patch","PREFREEZE_REVISION.json","STATIC_DELTA_CHECK.json","CALL_RECORD_SOURCE_AUDIT.json","V2_FAILURE.original.json","V2_PROCESS.original.json","V2_ACTUAL_COUNTS.original.json","STATIC_V2_TO_V3_VERIFICATION.json"):
        path=BASE/name
        publication.append({"path":PREFIX+"/revision/"+name,"content":path.read_text(),**rec(path.read_bytes())})
    chunks=[];current=[]
    for row in publication:
        trial={"schema":"hepta.publication-text-group.v1","files":current+[row]}
        b=(json.dumps(trial,ensure_ascii=False,indent=2)+"\n").encode()
        if len(b)>90000 and current:
            chunks.append(current);current=[row]
        else:current.append(row)
    if current:chunks.append(current)
    group_index=[]
    for i,rows in enumerate(chunks,1):
        path=BASE/("PUBLICATION_GROUP_%02d.json"%i)
        js(path,{"schema":"hepta.publication-text-group.v1","files":rows})
        group_index.append({"path":str(path),"members":len(rows),**rec(path.read_bytes())})
    archive=BASE/"SOURCE_ONLY_FULL.original.zip"
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_STORED) as z:
        for path in sorted(BASE.rglob("*")):
            if path.is_file() and path!=archive:z.write(path,str(path.relative_to(BASE)))
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            if z.read(info.filename)!=(BASE/info.filename).read_bytes():raise ValueError("Complete static ZIP mismatch")
    handoff={"schema":"accepted-head-combination.static-handoff.v3","passed":True,
      "science_manifest":p["science_manifest"],"executor_manifest":p["executor_manifest"],
      "static_receipt":{"path":str(BASE/"STATIC_PREPARATION.json"),**rec((BASE/"STATIC_PREPARATION.json").read_bytes())},
      "source_archive":{"path":str(archive),**rec(archive.read_bytes())},
      "publication_groups":group_index,"publication_members":len(publication),
      "new_scientific_calls":0,"actual_status_still_requires_normal_h":True,
      "archive_is_before_handoff_creation":True}
    js(BASE/"FINAL_HANDOFF.json",handoff);out=handoff
except BaseException as e:
    out={"passed":False,"error_type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc(),
      "new_scientific_calls":0,"wall_seconds":time.monotonic()-START}
    try:js(BASE/"STATIC_FAILURE.json",out)
    except BaseException as second:out["retention_error"]=repr(second)
    print(json.dumps(out,sort_keys=True),flush=True)
    raise
print(json.dumps(out,sort_keys=True),flush=True)
