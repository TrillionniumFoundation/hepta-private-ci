"""Exercise the installed read-only routing selector on two valid, wholly synthetic, private SQLite databases."""
import hashlib, importlib.util, json, sqlite3, sys, time
from pathlib import Path

ROOT=Path(sys.argv[1])
DISPATCH=Path("/home/qian-qi/.hepta-colab-releases/20261130-research-resource-profiles-30ec7cd/release_dispatcher.py")
spec=importlib.util.spec_from_file_location("hepta_dispatch_schema_fixture",DISPATCH)
module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
directory=ROOT/"SCHEMA_FIXTURES";directory.mkdir(mode=0o700,exist_ok=False)
plan=json.loads((ROOT/"PLAN.json").read_bytes())
frozen=json.loads((ROOT/"EXPECTED_ROSTER.json").read_bytes())
assert len(frozen)==19 and sum(x["bytes"]==0 for x in frozen.values())==4
sole_key="synthetic-routing-fixture";sole_job="fixture-no-remote-job";runner="1"*64;profile="2"*64
report=[]
for label,roster in (("two_small",{"fake-control":{"bytes":901,"sha256":"3"*64},"fake-events":{"bytes":15118,"sha256":"4"*64}}),
                     ("nineteen_frozen_anonymous_slots",frozen)):
    state=directory/label;state.mkdir(mode=0o700);dbpath=state/"jobs.sqlite3"
    db=sqlite3.connect(dbpath);db.execute("CREATE TABLE jobs (job_id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL UNIQUE, runner_sha256 TEXT, profile_hash TEXT, submit_attempts INTEGER, state TEXT, endpoint TEXT, dispatched_at REAL, worker_pid INTEGER, worker_start_ticks INTEGER, receipt_json TEXT, manifest_json TEXT)")
    db.execute("CREATE TABLE events(job_id TEXT,event TEXT)")
    db.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",(sole_job,sole_key,runner,profile,1,"succeeded","synthetic.none",None,None,None,"{}",json.dumps(roster)))
    db.execute("INSERT INTO events VALUES(?,?)",(sole_job,"fixture"));db.commit();db.close();dbpath.chmod(0o600)
    start=time.perf_counter();actual=module._ledger_runner(state,"job_id",sole_job);during=time.perf_counter()-start
    assert actual==runner
    report.append({"case":label,"manifest_artifact_count":len(roster),"declared_total_bytes":sum(v["bytes"] for v in roster.values()),
                   "zero_length_artifacts":sum(v["bytes"]==0 for v in roster.values()),"manifest_field_bytes":len(json.dumps(roster).encode()),
                   "sqlite_bytes":dbpath.stat().st_size,"matched_synthetic_runner":actual==runner,"wall_s":during})
out={"schema":"hepta.dispatch.private-valid-schema-diagnostic.v1","official_module_sha256":hashlib.sha256(DISPATCH.read_bytes()).hexdigest(),
     "official_entry":"_ledger_runner(state, 'job_id', synthetic_job_id)","cases":report,"live_jobs_queried":0,
     "user_credentials_opened":0,"new_colab_requests":0,"model_calls":0,"inference":"The nineteen named artifact sizes and four empty entries alone do not produce the live error in the installed selector on a valid synthetic ledger. The cause of the real shared ledger error remains unknown."}
(ROOT/"LOCAL_SCHEMA_RESULT.json").write_text(json.dumps(out,indent=2)+"\n");print(json.dumps(out))
