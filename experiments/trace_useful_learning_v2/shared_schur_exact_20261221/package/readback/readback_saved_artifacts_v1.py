import hashlib,json,pathlib,resource,time
ROOT=pathlib.Path("/home/qian-qi/hepta-p15-shared-schur-d01ae8c518bc-v1/candidate-v1")
OUT=ROOT/"execution-v1"
REF=ROOT/"reference/original-sse-package"
DEST=ROOT.parent/"postrun-readback-v1"
start_wall,start_cpu=time.monotonic(),time.process_time()
checks=[]
def sha(raw):return hashlib.sha256(raw).hexdigest()
def check(name,condition,**details):
 checks.append({"name":name,"passed":bool(condition),**details})
def read_json(path):return json.loads(path.read_bytes())
freeze_raw=(ROOT/"EXECUTION_FREEZE.json").read_bytes()
check("original_freeze",sha(freeze_raw)=="07971b2f42d11441295924a54aaab42c561ac5bde13724b52091e8781d0e22c1")
freeze=json.loads(freeze_raw)
for row in freeze["files"]:
 path=ROOT/row["path"];raw=path.read_bytes()
 check("source."+row["path"],path.is_file() and not path.is_symlink() and path.stat().st_nlink==1
       and len(raw)==row["bytes"] and sha(raw)==row["sha256"])
manifest_raw=(OUT/"OUTPUT_MANIFEST.json").read_bytes()
check("actual_output_manifest_sha",sha(manifest_raw)=="d356acb9f576172477b4ee674b4e9dcb5d7084e08970bcba6f2694780e923d10")
manifest=json.loads(manifest_raw)
expected={row["path"] for row in manifest["files"]}|{"OUTPUT_MANIFEST.json"}
actual={str(path.relative_to(OUT)) for path in OUT.rglob("*") if path.is_file()}
check("all_output_paths",actual==expected and len(actual)==122)
for row in manifest["files"]:
 path=OUT/row["path"];raw=path.read_bytes()
 check("output."+row["path"],not path.is_symlink() and path.stat().st_nlink==1
       and len(raw)==row["bytes"] and sha(raw)==row["sha256"])
matrix=[]
for cell,selected in zip((4,5,6,7),(3,3,2,3)):
 prefix="cell_"+str(cell)
 a=(OUT/prefix/"INTEGER_MOMENTS.json").read_bytes()
 b=(REF/"execution-v1"/prefix/"INTEGER_MOMENTS.json").read_bytes()
 check(prefix+".integer_moments_bytes",a==b)
 for mask in range(4):
  rel=prefix+"/mask_"+str(mask)
  same={}
  for name in ("RATIONAL_SOLUTION.json","FLOAT_CANDIDATE.json","COEFFICIENTS.f64le"):
   a=(OUT/rel/name).read_bytes();b=(REF/"execution-v1"/rel/name).read_bytes()
   same[name]={"byte_identical":a==b,"new_sha256":sha(a),"old_sha256":sha(b),"bytes":len(a)}
   check(rel+"."+name+".bytes",a==b)
  face=read_json(OUT/rel/"FACE.json")
  check(rel+".complete",face["status"]=="complete" and face["rational_original_equal"]
        and face["floating_original_equal"] and face["coefficient_bytes_original_equal"])
  matrix.append({"cell":cell,"mask":mask,"selected":mask==selected,"files":same})
 summary=read_json(OUT/prefix/"CELL_REPORT.json")
 check(prefix+".selected_mask",summary["selected_binary64_mask"]==selected
       and summary["all_four_faces_original_equal"]
       and summary["finite_binary64_upper_strictly_below_old_lower"])
launch=read_json(OUT/"LAUNCH_RESULT.json")
check("launch_actual_success",launch["status"]=="succeeded" and launch["native_calls"]==0
      and launch["runtime_before_qualified"] and launch["runtime_after_qualified"])
original_checks=read_json(OUT/"CHECKS.json")
check("saved_checks_complete",original_checks["logical_count"]==len(original_checks["checks"])
      and original_checks["failed"]==0 and all(c["passed"] for c in original_checks["checks"]))
counts=read_json(OUT/"COUNTS.json")
for key,value in counts["expected_if_complete"].items():
 check("saved_counter."+key,counts["actual"].get(key,0)==value)
phases=read_json(OUT/"PHASE_TIMES.json")
aggregate={}
for row in phases["rows"]:
 value=aggregate.setdefault(row["stage"],{"cpu_seconds":0.0,"wall_seconds":0.0,"rows":0})
 value["cpu_seconds"]+=row["cpu_seconds"];value["wall_seconds"]+=row["wall_seconds"];value["rows"]+=1
result={"schema":"hepta.p15.shared-schur.postrun-readback.v1",
 "status":"passed" if all(c["passed"] for c in checks) else "failed",
 "checks":checks,"logical_checks":len(checks),"failed":sum(not c["passed"] for c in checks),
 "original_scientific_checks":original_checks["logical_count"],
 "original_output_files":len(actual),
 "original_output_bytes":sum((OUT/rel).stat().st_size for rel in actual),
 "freeze_source_files":len(freeze["files"]),"equivalence_matrix":matrix,
 "stage_costs_read_from_saved_records":aggregate,
 "cpu_seconds":time.process_time()-start_cpu,"wall_seconds":time.monotonic()-start_wall,
 "max_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
 "solver_calls":0,"native_calls":0,"new_fraction_arithmetic_or_gram":0,
 "scope":"full byte/hash and saved-field readback only; no independent repeated solver or row-residual evaluation"}
raw=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
with (DEST/"READBACK.json").open("xb") as handle:handle.write(raw)
print(json.dumps({key:result[key] for key in ("status","logical_checks","failed","original_scientific_checks","original_output_files","original_output_bytes","cpu_seconds","wall_seconds")}
                 |{"readback_sha256":sha(raw)},sort_keys=True))
raise SystemExit(0 if result["status"]=="passed" else 1)
