from pathlib import Path
import hashlib,json,os,subprocess,sys,zipfile
base=Path("/tmp/hepta_theory_29c21622cfa1/frozen_emit_continuation_2552ae1_20261225")
python="/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python"
executor="/tmp/hepta_theory_29c21622cfa1/frozen_emit_segmented_handoff_b982415d_20261225/execute_phase_once.py"
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def archive_ok(root):
    receipt=json.loads((root/"ARCHIVE_RECEIPT.json").read_bytes())
    archive=root/"frozen_emit_continuation.original.zip"
    assert receipt["science_status"]=="passed" and receipt["under_32_mib"]
    assert archive.stat().st_size==receipt["archive"]["bytes"] and sha(archive)==receipt["archive"]["sha256"]
    with zipfile.ZipFile(archive) as z:
        manifest=json.loads(z.read("OUTER_FILE_MANIFEST.json"))
        for name,row in manifest["files"].items():
            data=z.read(name)
            assert len(data)==row["bytes"] and hashlib.sha256(data).hexdigest()==row["sha256"],name
    return receipt["archive"]
env=os.environ.copy();env["PYTHONDONTWRITEBYTECODE"]="1"
for index in range(2,9):
    previous=base/f"segment{index-1:02d}_attempt1"
    archive_ok(previous)
    results=previous/"results"
    seal=json.loads((results/"SEGMENT_SEAL.json").read_bytes())
    phase=json.loads((results/"PHASE_RECEIPT.json").read_bytes())
    assert phase["status"]=="passed"
    if seal["status"]=="completed":
        print(json.dumps({"stop":"original_optimizer_terminated","last_segment":index-1,"optimizer_status":seal["optimizer_status"]}),flush=True)
        break
    assert seal["status"]=="segment_completed"
    plan=json.loads((base/"segment01_PLAN.json").read_bytes())
    plan.update(output=str(base/f"segment{index:02d}_attempt1"),segment_index=index,
                previous=str(results),previous_sha256=sha(results/"FILE_MANIFEST.json"))
    path=base/f"segment{index:02d}_PLAN.json";assert not path.exists()
    path.write_text(json.dumps(plan,sort_keys=True,indent=2)+"\n")
    directory=base/f"segment{index:02d}_executor_attempt1"
    print(json.dumps({"launch_segment":index,"plan_sha256":sha(path),"previous_manifest_sha256":plan["previous_sha256"]}),flush=True)
    process=subprocess.run([python,executor,str(path),str(directory)],env=env,check=False)
    if process.returncode: raise SystemExit(process.returncode)
    current=base/f"segment{index:02d}_attempt1"
    archive=archive_ok(current)
    completed=json.loads((current/"results/SEGMENT_SEAL.json").read_bytes())
    print(json.dumps({"completed_segment":index,"accepted_updates":completed["accepted_updates"],
                      "status":completed["status"],"optimizer_status":completed["optimizer_status"],
                      "archive":archive}),flush=True)
