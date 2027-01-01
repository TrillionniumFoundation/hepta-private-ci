"""Read only the retained Integer526 build accounting; no model imports."""
import argparse,hashlib,json
from pathlib import Path
import zipfile
ARCHIVE_SHA="2184f3e22130dcf9f5e2f766ebb18d0eac699e991a5c71cd364a678d366548b1"
def identity(data):return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":")).encode()+b"\n"
def main(archive,output):
 output=Path(output);output.mkdir(parents=True,exist_ok=False)
 data=Path(archive).read_bytes();assert len(data)==4740185 and identity(data)["sha256"]==ARCHIVE_SHA
 protocol=dict(schema="hepta.integer526-build-accounting-review.v1",source=identity(Path(__file__).read_bytes()),original_archive=identity(data),new_native_calls=0,new_reference_calls=0,method="read completed reports; do not rerun any actor or interpreter")
 (output/"PROTOCOL.json").write_bytes(canonical(protocol));(output/"review.py").write_bytes(Path(__file__).read_bytes())
 with zipfile.ZipFile(archive) as z:
  manifest=json.loads(z.read("ARCHIVE_MANIFEST.json"))
  if "files" in manifest:manifest=manifest["files"]
  mraw=z.read("actual_run/native/measurements.json");rraw=z.read("actual_run/RESULT.json")
  assert identity(mraw)==manifest["actual_run/native/measurements.json"]
  assert identity(rraw)==manifest["actual_run/RESULT.json"]
 m=json.loads(mraw);r=json.loads(rraw);native_total=vm_total=0;details={}
 for role in ("baseline","candidate"):
  native=m["native_runs"][role]["normal"];ref=m["reference_runs"][role]
  for run in (native,ref):
   assert run["started"] is True and run["termination_confirmed"] is True
   assert type(run["returncode"]) is int and run["returncode"]==0
   report=run["report"];assert report["complete"] is True
   assert type(report["completed_cases"]) is int and report["completed_cases"]==report["planned_cases"]==len(report["observations"])
   assert report["warmup"]==0 and report["repetitions"]==1
  assert native["report"]["measured_calls"]==native["report"]["completed_cases"]
  assert ref["report"]["native_code_executed"] is False
  native_total+=native["report"]["measured_calls"];vm_total+=ref["report"]["completed_cases"]
  details[role]=dict(native=native["report"],core_vm=ref["report"])
 assert r["status"]=="passed" and r["owned_native_calls"]==520 and r["actual_total_native_calls"]==526
 assert native_total==6 and vm_total==6
 answer=dict(status="passed",original_archive=identity(data),measurement=identity(mraw),original_result=identity(rraw),
  retained_owned_native_calls=520,retained_build_native_calls=native_total,retained_total_native_calls=526,
  additional_retained_build_core_vm_executions=vm_total,core_vm_native_code_executed=False,
  new_native_calls_during_review=0,new_reference_calls_during_review=0,original_records_modified=False,
  clarification="526 is the native count. Standard build admission additionally performed six non-native Core VM executions. The original zero new_reference_query_calls concerns no new scientific full-alpha reference-query generation; it does not mean zero VM interpretation.",
  source=identity(Path(__file__).read_bytes()))
 (output/"RESULT.json").write_bytes(canonical(answer));(output/"ADMISSION_REPORTS.public.json").write_bytes(canonical(details))
 print(json.dumps(answer,sort_keys=True),flush=True)
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("archive");p.add_argument("output")
 args=p.parse_args();main(args.archive,args.output)
