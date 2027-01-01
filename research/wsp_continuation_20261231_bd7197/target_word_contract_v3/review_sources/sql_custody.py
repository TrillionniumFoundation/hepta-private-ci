"""Read-only baselines and append-only SDK custody; no target execution."""
from __future__ import annotations
import json,os,sqlite3,stat,time
from pathlib import Path
from fullnorm_common import need,sha,wire,create,read_exact

TABLES=("artifacts","profiles","contexts","requests","costs","cursors","slots",
        "versions","leases","execution_budgets")
APPEND_TABLES={"artifacts","profiles","requests","costs","cursors","leases"}
FIXED_TABLES=set(TABLES)-APPEND_TABLES
MAX_ROWS=12000
MAX_STORE_BYTES=64*1024*1024

def snapshot(db):
    actual={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    need(actual==set(TABLES)|{"sqlite_sequence"},"FIXED_329F_SQL_TABLE_SET")
    result={}
    for name in TABLES:
        info=list(db.execute("PRAGMA table_info("+name+")"))
        columns=[r[1] for r in info]
        keys=[r[1] for r in sorted((r for r in info if r[5]),key=lambda r:r[5])]
        need(keys and all(type(k) is str for k in columns),"SQL_PRIMARY_KEY")
        rows=[dict(zip(columns,tuple(r))) for r in db.execute("SELECT * FROM "+name)]
        need(len(rows)<=MAX_ROWS,"BOUNDED_SQL_ROWS")
        rows.sort(key=lambda r:tuple(str(r[k]) for k in keys))
        result[name]={"columns":columns,"primary_key":keys,"rows":rows}
    return result

def readonly_baseline(b):
    d=b.config["retained_SQL_before"]
    raw=read_exact(d)
    saved=create(b.out/"RETAINED_SQL_BEFORE.private.sqlite3",raw)
    p=Path(d["path"])
    # SQL is quiescent and read through the original inode; no WAL/SHM exists.
    db=sqlite3.connect("file:"+str(p)+"?mode=ro&immutable=1",uri=True)
    try:
        db.execute("PRAGMA query_only=ON")
        state=snapshot(db)
        need(db.execute("PRAGMA integrity_check").fetchone()==("ok",),"BASELINE_SQL_INTEGRITY")
    finally:db.close()
    need(read_exact(d)==raw,"READONLY_BASELINE_DID_NOT_MUTATE_SQL")
    need(len(state["leases"]["rows"])==2 and
      all(r["active"]==0 for r in state["leases"]["rows"]),"OLD_TWO_LEASES_ALREADY_RELEASED")
    expected=b.qualification_review["SQL"]["table_counts"]
    for table,count in expected.items():
        need(len(state[table]["rows"])==count,"EXACT_AUDITED_BASELINE_TABLE_COUNT")
    artifacts=[]
    for row in state["artifacts"]["rows"]:
        p=b.service_root/"artifacts"/row["sha256"]
        s=p.stat();d={"path":str(p),"bytes":s.st_size,"sha256":row["sha256"]}
        read_exact(d,retain=False);b.add(d);artifacts.append(d)
    frozen=create(b.out/"SQL_BASELINE.private.json",wire(state))
    return state,{"original_SQL_copy":saved,"logical_rows":frozen,
      "old_artifact_rows":len(artifacts),"unique_old_artifact_files":len({d["path"] for d in artifacts}),
      "old_artifact_hashes_bound":True,"readonly_mode_immutable":True}

def compare_after(b,before,leases):
    db=b.service.store.db;after=snapshot(db);added={}
    for name in TABLES:
        a=before[name];z=after[name]
        need(a["columns"]==z["columns"] and a["primary_key"]==z["primary_key"],"SQL_SCHEMA_UNCHANGED")
        key=lambda r:tuple(r[k] for k in a["primary_key"])
        old={key(r):r for r in a["rows"]};new={key(r):r for r in z["rows"]}
        need(all(k in new and new[k]==r for k,r in old.items()),"OLD_LOGICAL_ROWS_UNCHANGED_"+name)
        additions=[new[k] for k in new if k not in old];added[name]=len(additions)
        if name in FIXED_TABLES:need(not additions,"NO_NEW_"+name)
        if name=="leases":
            need(len(additions)==2 and {r["id"] for r in additions}=={v["id"] for v in leases.values()}
              and all(r["active"]==0 for r in additions),"EXACT_TWO_NEW_RELEASED_LEASES")
        if name=="requests":
            need(all(r["state"]=="completed" and r["response"] is not None and
              r["tool"] in ("hia_describe","hia_read","hia_artifact") for r in additions),
              "ONLY_COMPLETED_READ_OR_CAPTURE_REQUESTS")
        if name=="costs":
            need(all(r["status"]=="completed" and r["tool"] in
              ("hia_describe","hia_read","hia_artifact") for r in additions),"NO_HIDDEN_SCIENTIFIC_TOOLS")
        if name=="profiles":
            need(len(additions)==1,"ONLY_ONE_NEW_ARTIFACT_ROOT_PROFILE")
            profile=additions[0]
            need(profile["id"]==b.service.profiles["artifact"]["id"]
              and profile["sha256"]==b.service.profiles["artifact"]["sha256"],
              "NEW_PROFILE_IS_EXPLICIT_FINITE_ROOT")
        if name=="artifacts":
            need(all(r["kind"] in ("profile","discovery","input","invocation-buffer") for r in additions),
              "NO_NEW_NATIVE_CODE_OR_EVALUATION_ARTIFACT")
    need(all(r["active"]==0 for r in after["leases"]["rows"]),"NO_ACTIVE_LEASE_AT_SUCCESS")
    need(after["execution_budgets"]==before["execution_budgets"],
      "INVOKE_LEASE_DOES_NOT_CHARGE_EVALUATE_BUDGET_LEDGER")
    logical=create(b.out/"SQL_AFTER.private.json",wire(after))
    return {"old_rows_unchanged":True,"added_row_counts":added,"after_logical_rows":logical,
      "new_leases_released":True,"old_released_leases_not_reused":True,
      "no_new_context_slot_generation_or_evaluate_budget":True,
      "SDK_evaluate_budget_ledger_charges_582_claimed":False,
      "582_calls_bounded_by_new_owner_and_each_original_invoke_cap":True}

def preserve_closed_store(b):
    need(getattr(b,"service_closed",False),"CLOSE_SQL_BEFORE_CUSTODY")
    root=b.service_root
    need(not (root/"state.sqlite3-wal").exists() and
         not (root/"state.sqlite3-shm").exists(),"CLOSED_STORE_HAS_NO_UNBOUND_WAL")
    dest=b.out/"RETAINED_SDK_AFTER.private";dest.mkdir(mode=0o700,exist_ok=False)
    records=[];total=0
    for base,dirs,names in os.walk(root,followlinks=False):
        b.due(2)
        for name in dirs:need(not (Path(base)/name).is_symlink(),"NO_STORE_DIRECTORY_SYMLINK")
        for name in sorted(names):
            p=Path(base)/name
            need(not p.is_symlink(),"NO_STORE_FILE_SYMLINK")
            a=p.stat();need(stat.S_ISREG(a.st_mode),"REGULAR_STORE_FILE")
            rel=p.relative_to(root);need(rel.parts[0] in ("artifacts","state.sqlite3"),"FIXED_STORE_LAYOUT")
            raw=p.read_bytes();z=p.stat()
            identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
            need(identity(a)==identity(z) and len(raw)==a.st_size,"STABLE_CLOSED_STORE_FILE")
            total+=len(raw);need(total<=MAX_STORE_BYTES and len(records)<4096,"BOUNDED_COMPLETE_STORE_CUSTODY")
            copy=create(dest/rel,raw)
            need(p.read_bytes()==raw,"ORIGINAL_STORE_UNCHANGED_DURING_COPY")
            records.append({"relative_path":rel.as_posix(),"original_path":str(p),**copy})
    receipt={"schema":"hepta.full-image-exact-norm582.retained-store-custody.v1",
      "original_root":str(root),"files":records,"file_count":len(records),"bytes":total,
      "SQL_closed":True,"all_original_bytes_readback_equal":True,
      "contains_private_SQL_and_capabilities":True,"no_SDK_or_target_call_during_copy":True}
    return create(b.out/"STORE_CUSTODY.private.json",wire(receipt))
