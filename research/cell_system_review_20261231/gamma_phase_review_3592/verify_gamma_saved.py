"""Read-only saved-byte/structure audit. No NumPy, SciPy, candidate, or oracle imports."""
import ast,base64,hashlib,io,json,math,os,struct,sys,zipfile
from collections import Counter
from pathlib import Path
P="tools/hcsn/gamma_phase_belief_20270101/"
checks=[]
def ck(value,name):
 checks.append({"check":name,"pass":bool(value)})
 if not value:raise ValueError(name)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def npy(raw):
 ck(raw[:6]==b"\x93NUMPY","NPY magic")
 version=tuple(raw[6:8]);ck(version in ((1,0),(2,0),(3,0)),"NPY version")
 width=2 if version==(1,0) else 4;size=int.from_bytes(raw[8:8+width],"little")
 ck(size<=4096,"NPY header bound")
 header=ast.literal_eval(raw[8+width:8+width+size].decode("latin1"))
 ck(header=={"descr":"<f8","fortran_order":False,"shape":(257,4)},"original NPY layout")
 data=raw[8+width+size:];ck(len(data)==8224,"NPY payload length")
 values=tuple(x[0] for x in struct.iter_unpack("<d",data))
 ck(all(math.isfinite(x) and x>=0 for x in values),"finite nonnegative coordinates")
 return data,values
def main():
 packet_raw=Path(sys.argv[1]).read_bytes();packet=json.loads(packet_raw)
 ck(packet["source_commit"]=="3592f31160b76e54cc8d7ef9636b06363aa2a346","fixed source")
 saved={};identities=[]
 for row in packet["files"]:
  raw=base64.b64decode("".join(row["content"].split()),validate=True) if row["encoding"]=="base64" else row["content"].encode()
  ck(row["path"] not in saved,"unique path")
  ck(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob"],"Git blob "+row["path"])
  saved[row["path"]]=raw;identities.append({"path":row["path"],"git_blob":row["git_blob"],"bytes":len(raw),"sha256":sha(raw)})
 manifest=json.loads(saved[P+"artifact_hashes_v1.json"])
 for name,want in manifest["files"].items():
  raw=saved[P+name];ck({"bytes":len(raw),"sha256":sha(raw)}==want,"published artifact "+name)
 frozen=json.loads(saved[P+"freeze_manifest_v1.json"])
 for name,digest in frozen["files"].items():ck(sha(saved[P+name])==digest,"frozen source "+name)
 ck(saved[P+"weights_source.json"]==saved["research/hcsn/20270101_phase_type_stem/evidence/authored_weights.json"],"original emission identity")
 result=json.loads(saved[P+"results_v1.json"]);ck(result["frozen"]==frozen,"result frozen identity")
 ck(len(result["gates"])==9 and result["all_gates_pass"] is True and all(result["gates"].values()),"nine saved gates")
 records=[json.loads(x) for x in saved[P+"records_v1.jsonl"].splitlines()]
 kinds=Counter(x["kind"] for x in records)
 expected={"input_boundaries":1,"fraction_step":108,"fraction_final":9,"main_step":72,"gamma_integral":6,"main_forecast":12}
 ck(len(records)==208 and dict(kinds)==expected,"208 saved records and types")
 boundary=next(x for x in records if x["kind"]=="input_boundaries")
 ck(len(boundary["checks"])==9 and all(boundary["checks"].values()),"nine saved input refusals")
 ck(result["fraction_checked_weights"]==sum(3*13*4*(m+1) for m in (4,12,24))==6708,"reported coordinate count")
 ck(len(result["fraction_runs"])==9 and all(x["failures"]==[] for x in result["fraction_runs"]),"saved Fraction failures empty")
 ck(len(result["forecasts"])==12 and {(x["case"],x["horizon_ticks"]) for x in result["forecasts"]}=={(c,h) for c in range(6) for h in (2,8)},"twelve forecast identities")
 ck(all(x["integral_distance_to_interval"]==0 for x in result["forecasts"]),"saved integral point distances")
 with zipfile.ZipFile(io.BytesIO(saved[P+"state_bounds_v1.npz"])) as z:
  names={f"case_{c}_{side}.npy" for c in range(6) for side in ("lower","upper")}
  ck(len(z.infolist())==12 and set(z.namelist())==names,"six interval pairs/twelve arrays")
  ck(sum(x.file_size for x in z.infolist())<200000,"NPZ payload bound")
  arrays={n:npy(z.read(n)) for n in sorted(names)}
 ck(len(result["final_states"])==6 and {x["case"] for x in result["final_states"]}==set(range(6)),"six final states")
 for state in result["final_states"]:
  c=state["case"];lo,lv=arrays[f"case_{c}_lower.npy"];hi,hv=arrays[f"case_{c}_upper.npy"]
  ck(all(a<=b for a,b in zip(lv,hv)),"saved final intervals ordered")
  metadata=(state["model_id"],state["ticks"],*state["lost_joint"],*state["cumulative_first_exit"])
  ck(sha(lo+hi+repr(metadata).encode())==state["state_sha256"],"complete final state digest")
 stdout=[json.loads(x) for x in saved[P+"run_v1.stdout.log"].splitlines()]
 ck([x["completed_case"] for x in stdout[:-1]]==list(range(6)),"six original stdout completions")
 ck(stdout[-1]["gates"]==result["gates"] and stdout[-1]["elapsed_seconds"]==result["elapsed_seconds"],"stdout/result identity")
 ck(saved[P+"run_v1.stderr.log"]==b"","original stderr empty")
 out={"schema":"hepta.gamma-phase.saved-readonly-review.v1","accepted":True,"source_commit":packet["source_commit"],"source_identities":identities,"input_packet_sha256":sha(packet_raw),"read_only_check_count":len(checks),"checks":checks,"published_hashes_checked":len(manifest["files"]),"frozen_sources_checked":len(frozen["files"]),"saved_records":208,"record_types":dict(kinds),"saved_final_interval_states":6,"saved_arrays":12,"saved_f64_coordinates":12336,"published_coordinate_checks_not_reexecuted":6708,"saved_forecasts":12,"max_saved_forecast_width":max(x["interval_width"] for x in result["forecasts"]),"max_saved_final_state_width":max(x["interval_width"] for x in result["final_states"]),"published_driver_elapsed_seconds":result["elapsed_seconds"],"elapsed_boundary":"after imports/source guards, before final RESULT JSON; not process wall or CPU time","candidate_imports":0,"oracle_imports":0,"model_reexecutions":0,"new_samples":0,"provider_process_observed_by_checker":False,"limitation":"Original 6708 oracle values were not recalculated. JSONL saves summaries/hashes; NPZ saves only six main final interval states."}
 raw=(json.dumps(out,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
 with open(sys.argv[2],"xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 print(json.dumps({"accepted":True,"read_only_checks":len(checks),"saved_records":208,"saved_arrays":12,"model_calls":0,"output_bytes":len(raw),"output_sha256":sha(raw)}))
if __name__=="__main__":main()
