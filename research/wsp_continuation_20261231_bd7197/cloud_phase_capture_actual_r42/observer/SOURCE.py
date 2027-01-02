"""Metadata-only observation of one existing Colab adapter ledger row.
No adapter/provider import; normal SQLite mode=ro may create WAL coordination files.
"""
import time
START = time.monotonic()
import hashlib, json, os, pathlib, re, resource, signal, sqlite3, stat, sys

ACCOUNT = "tomas"
JOB = "9d599ea5-e960-48d2-8b46-53256978143f"
KEY = "hc-e02ac717f81280f73a7e2c845b31961e5177fcd6"
CONFIG = pathlib.Path("/home/qian-qi/.config/hepta-colab/accounts.json")
RELEASE = pathlib.Path("/home/qian-qi/.hepta-colab-releases/current-contract-base-282018-v24-r2")
PINS = {
    "account_launcher.py": (10561, "6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b"),
    "hepta_colab.py": (66082, "491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756"),
    "stage_phase_receipts.py": (14626, "0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4"),
}
EXPECTED = {
    "job_id": JOB, "idempotency_key": KEY,
    "profile_hash": "256f100ad98ab36a6d240a494daf6998bbed7f2cc986aa2adf7b294dd73ca61b",
    "payload_sha256": "424775d714051251bdfdbdc25b32500df7859143138a6378ce1ca234b4c2a6ef",
    "code_sha256": "24a8f0ed747a078256af18a4f1e219578b668a23324fa66d55c869b75c1a48b0",
    "runner_sha256": "2943b41378097ca035410fd9d60b1f8e9b565ab390236b19e0af86ce4fa766b3",
    "wall_seconds": 60, "submit_attempts": 1,
}
CAPTURE_POLICY = {
    "schema": "hepta-colab-stage-receipts-v1",
    "adapter_source_sha256": PINS["hepta_colab.py"][1],
    "sink_source_sha256": PINS["stage_phase_receipts.py"][1],
}
SQL = """SELECT job_id,idempotency_key,profile_hash,payload_sha256,
 code_sha256,runner_sha256,wall_seconds,submit_attempts,state,cancel_requested_at,
 CASE WHEN private_input_json IS NULL THEN 0 ELSE 1 END AS private_input_nonnull,
 length(private_input_json) AS private_input_text_length,
 json_type(private_input_json) AS private_input_type,
 json_type(private_input_json,'$.phase_capture') AS capture_type,
 json_extract(private_input_json,'$.phase_capture.schema') AS capture_schema,
 json_extract(private_input_json,'$.phase_capture.adapter_source_sha256') AS capture_adapter,
 json_extract(private_input_json,'$.phase_capture.sink_source_sha256') AS capture_sink
 FROM jobs WHERE job_id=? AND idempotency_key=? LIMIT 2"""
READ_COLUMNS = frozenset({
    "job_id","idempotency_key","profile_hash","payload_sha256","code_sha256",
    "runner_sha256","wall_seconds","submit_attempts","state","cancel_requested_at",
    "private_input_json",
})
COUNTS = {"adapter_imports":0,"provider_calls":0,"science_calls":0,
          "pragma_statements_returned":0,"select_attempts":0,"select_returns":0,
          "authorizer_denials":0,"progress_callbacks":0}

class StopObservation(BaseException): pass

def need(ok, code):
    if not ok: raise ValueError(code)

def stopped(*unused):
    raise StopObservation("OBSERVER_WALL_OR_CPU")

def due():
    need(time.monotonic()-START < 17, "OBSERVER_WORK_BOUND")

def unique(items):
    result = {}
    for key,value in items:
        need(key not in result, "DUPLICATE_CONFIG_KEY")
        result[key] = value
    return result

def read_bound(path, limit, expected=None):
    due()
    need(path.is_absolute() and str(path.resolve(strict=True)) == str(path),
         "CANONICAL_REGULAR_PATH")
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and 0 <= a.st_size <= limit,
             "BOUNDED_REGULAR_BYTES")
        parts=[];count=0
        while True:
            due()
            chunk=os.read(fd,min(65536,limit+1-count))
            if not chunk: break
            count += len(chunk)
            need(count <= limit, "READ_BYTE_BOUND")
            parts.append(chunk)
        b=os.fstat(fd);c=path.lstat()
        stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)
        need(stamp(a)==stamp(b)==stamp(c) and count==a.st_size, "STABLE_READ")
        raw=b"".join(parts)
        identity={"bytes":count,"sha256":hashlib.sha256(raw).hexdigest()}
        need(expected is None or (count,identity["sha256"])==expected,"SOURCE_PIN")
        return raw,identity
    finally:
        os.close(fd)

def metadata(path, absent_ok=False):
    try: s=path.lstat()
    except FileNotFoundError:
        need(absent_ok,"EXISTING_ADAPTER_DB")
        return None
    need(stat.S_ISREG(s.st_mode) and not path.is_symlink()
         and str(path.resolve(strict=True))==str(path), "REGULAR_DB_OR_SIDECAR")
    need(s.st_nlink==1 and s.st_size <= (128<<20), "DB_METADATA_BOUND")
    return {"bytes":s.st_size,"mtime_ns":s.st_mtime_ns,"ctime_ns":s.st_ctime_ns,
            "device":s.st_dev,"inode":s.st_ino}

def authorizer(action, arg1, arg2, database, trigger):
    if action==sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if (action==sqlite3.SQLITE_READ and database=="main" and arg1=="jobs"
            and arg2 in READ_COLUMNS and trigger is None):
        return sqlite3.SQLITE_OK
    if action==sqlite3.SQLITE_FUNCTION and arg2 in {"json_type","json_extract","length"}:
        return sqlite3.SQLITE_OK
    COUNTS["authorizer_denials"]+=1
    return sqlite3.SQLITE_DENY

def progress():
    COUNTS["progress_callbacks"]+=1
    return int(time.monotonic()-START>=17 or COUNTS["progress_callbacks"]>1000)

def main():
    signal.signal(signal.SIGALRM,stopped)
    signal.signal(signal.SIGXCPU,stopped)
    signal.signal(signal.SIGTERM,stopped)
    signal.setitimer(signal.ITIMER_REAL,max(.001,17-(time.monotonic()-START)))
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU,signal.SIGTERM})
    resource.setrlimit(resource.RLIMIT_CPU,(4,5))
    resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    allowed=os.sched_getaffinity(0)
    need(bool(allowed),"ONE_CPU")
    os.sched_setaffinity(0,{min(allowed)})
    state={"schema":"hepta.original-colab-job-phase-capture-observation.v1",
           "account":ACCOUNT,"job_id":JOB,"provision_key":KEY,"completed":False,
           "SQL_write_allowed":False,"provider_observation":False,
           "SQLite_WAL_coordination_files_may_change":True,
           "immutable_or_nolock_used":False,"counts":COUNTS}
    phase="source_and_config"
    try:
        before={}
        for name,pin in PINS.items():
            before[name]=read_bound(RELEASE/name,131072,pin)[1]
        config_raw,config_id=read_bound(CONFIG,65536)
        config=json.loads(config_raw,object_pairs_hook=unique,
                          parse_constant=lambda _:need(False,"NONFINITE_CONFIG"))
        need(type(config) is dict and type(config.get("accounts")) is dict,
             "ACCOUNTS_CONFIG_SCHEMA")
        entry=config["accounts"].get(ACCOUNT)
        need(type(entry) is dict and type(entry.get("state_dir")) is str,
             "EXACT_ACCOUNT_STATE_SOURCE")
        state_root=pathlib.Path(entry["state_dir"])
        need(state_root.is_absolute() and state_root.is_dir()
             and str(state_root.resolve(strict=True))==str(state_root)
             and state_root.is_relative_to(pathlib.Path("/home/qian-qi")),
             "CANONICAL_ACCOUNT_STATE_DIRECTORY")
        jobs=state_root/"jobs"
        need(jobs.is_dir() and str(jobs.resolve(strict=True))==str(jobs),
             "CANONICAL_ADAPTER_JOBS_DIRECTORY")
        dbpath=jobs/"jobs.sqlite3"
        sidecars={"database":dbpath,"wal":pathlib.Path(str(dbpath)+"-wal"),
                  "shm":pathlib.Path(str(dbpath)+"-shm")}
        state["configuration"]={"path":str(CONFIG),**config_id}
        state["adapter_db_path"]=str(dbpath)
        state["path_derivation"]="accounts[tomas].state_dir / jobs / jobs.sqlite3"
        state["database_before"]={k:metadata(p,k!="database") for k,p in sidecars.items()}
        phase="single_row_select"
        db=sqlite3.connect(dbpath.as_uri()+"?mode=ro",uri=True,timeout=1.0,isolation_level=None)
        try:
            db.execute("PRAGMA query_only=ON")
            COUNTS["pragma_statements_returned"]+=1
            db.execute("PRAGMA trusted_schema=OFF")
            COUNTS["pragma_statements_returned"]+=1
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,1<<20)
            db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH,8192)
            db.set_authorizer(authorizer)
            db.set_progress_handler(progress,1000)
            db.row_factory=sqlite3.Row
            COUNTS["select_attempts"]+=1
            rows=db.execute(SQL,(JOB,KEY)).fetchmany(2)
            COUNTS["select_returns"]+=1
            need(len(rows)==1,"EXACTLY_ONE_ORIGINAL_ROW")
            row=dict(rows[0])
        finally:
            db.close()
        need(all(row.get(k)==v for k,v in EXPECTED.items()),"ORIGINAL_ROW_IDENTITY")
        need(type(row["state"]) is str and re.fullmatch(r"[a-z_]{1,40}",row["state"]),
             "STATE_VOCABULARY")
        length=row["private_input_text_length"]
        need(length is None or type(length) is int and 0<=length<=262144,
             "PRIVATE_INPUT_METADATA_LENGTH")
        capture_type=row["capture_type"]
        need(capture_type in {None,"null","object","array","text","integer","real","true","false"},
             "CAPTURE_TYPE")
        policy={"schema":row["capture_schema"],
                "adapter_source_sha256":row["capture_adapter"],
                "sink_source_sha256":row["capture_sink"]}
        for value in policy.values():
            need(value is None or type(value) is str and len(value)<=128,
                 "SMALL_CAPTURE_POLICY")
        state["row"]={k:row[k] for k in (*EXPECTED,"state","cancel_requested_at",
                                           "private_input_nonnull","private_input_text_length",
                                           "private_input_type")}
        state["phase_capture_key_present"]=(capture_type is not None)
        state["phase_capture_type"]=capture_type
        state["phase_capture_policy"]=policy
        state["phase_capture_policy_equal"]=(capture_type=="object" and policy==CAPTURE_POLICY)
        state["full_capture_payload_binding_checked"]=False
        state["historical_phase_receipts_assumed_present"]=False
        state["phase_receipt_expected_path_if_capture_bound"]=(
            str(jobs/(JOB+".stage-receipts-v1.jsonl")) if capture_type is not None else None)
        phase="postcheck"
        state["database_after"]={k:metadata(p,k!="database") for k,p in sidecars.items()}
        after={name:read_bound(RELEASE/name,131072,pin)[1] for name,pin in PINS.items()}
        config_after=read_bound(CONFIG,65536)[1]
        state["source_before"]=before;state["source_after"]=after
        state["configuration_after"]=config_after
        need(before==after and config_id==config_after,"SOURCE_CONFIG_UNCHANGED")
        state["runtime"]={"python":sys.version,"sqlite":sqlite3.sqlite_version}
        state["completed"]=True
        state["elapsed_seconds"]=time.monotonic()-START
        due()
        raw=json.dumps(state,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n"
        need(len(raw.encode())<=32768,"SMALL_METADATA_OUTPUT")
        sys.stdout.write(raw);sys.stdout.flush();due()
        return 0
    except BaseException as exc:
        state["phase"]=phase
        state["failure_class"]=type(exc).__name__
        state["failure_code"]=(exc.args[0] if type(exc) in (ValueError,StopObservation)
            and len(exc.args)==1 and type(exc.args[0]) is str
            and re.fullmatch(r"[A-Z0-9_]{1,80}",exc.args[0]) else None)
        state["automatic_retry"]=False
        sys.stdout.write(json.dumps(state,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
        sys.stdout.flush()
        return 1

if __name__=="__main__":
    raise SystemExit(main())
