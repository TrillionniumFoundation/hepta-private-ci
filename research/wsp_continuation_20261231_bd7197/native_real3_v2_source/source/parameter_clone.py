"""Byte-exact closed-store cloning; no existing store is modified."""
import json
import os
import sqlite3
import stat
import zipfile
from pathlib import Path
from qualification_common import need, sha, wire, create, read_exact, regular_identity

ARCHIVE={"bytes":13671012,"sha256":"2599fd4a29c06d5a09c52ed0023f6f2f74a7f7407f2223e02c109971c6b1d67e"}
PREFIX="original_run/phase/RETAINED_STORES_AFTER.private/parameter/"
QUAL_MEMBER="inherited_metadata/006_RESULT.json"
QUAL={"bytes":72385,"sha256":"9a54f8bd11a062106350f7be51468cf86a547ab84a90838070d14bfc604646ab"}
SQL_MEMBER="original_run/phase/PARAMETER_SQL_AFTER.private.json"
SQL_JSON={"bytes":132061,"sha256":"4b83e5618e034fa907d1d5ad5131b4701fd2cb6a502889b6d66a9f738b6b4f84"}
TABLES=("artifacts","contexts","costs","cursors","execution_budgets","leases",
        "profiles","requests","slots","versions")

def _table(connection,name):
    need(name in TABLES,"FIXED_SQL_TABLE")
    info=connection.execute('PRAGMA table_info("'+name+'")').fetchall()
    columns=[r[1] for r in info]
    primary=[r[1] for r in sorted((r for r in info if r[5]),key=lambda r:r[5])]
    need(columns and primary,"FIXED_SCHEMA_HAS_PRIMARY_KEY")
    rows=[dict(zip(columns,row)) for row in connection.execute('SELECT * FROM "'+name+'"').fetchall()]
    need(len(rows)<=100000,"BOUNDED_RETAINED_TABLE")
    need(all(type(v) in (str,int,float,type(None)) for row in rows for v in row.values()),
         "FROZEN_LOGICAL_SQL_VALUE_TYPES")
    rows.sort(key=lambda r:wire([r[k] for k in primary]))
    return {"columns":columns,"primary_key":primary,"rows":rows}

def tables(connection):
    return {name:_table(connection,name) for name in TABLES}

def normalize_expected(value):
    need(type(value) is dict and set(value)==set(TABLES),"EXACT_ARCHIVED_SQL_PROJECTION")
    out={}
    for name,item in value.items():
        need(type(item) is dict and set(item)=={"columns","primary_key","rows"},
             "EXACT_SAVED_SQL_TABLE_SCHEMA")
        out[name]={**item,"rows":sorted(item["rows"],key=lambda r:wire([r[k] for k in item["primary_key"]]))}
    return out

def check_retained(before,after,lease_ids):
    need(set(before)==set(after)==set(TABLES),"SAME_TEN_LOGICAL_TABLES")
    added={}
    for name,left in before.items():
        right=after[name]
        need(left["columns"]==right["columns"] and left["primary_key"]==right["primary_key"],
             "OLD_SQL_COLUMN_AND_PK_IDENTITY")
        pk=left["primary_key"];keyed={wire([r[k] for k in pk]):r for r in right["rows"]}
        need(len(keyed)==len(right["rows"]),"UNIQUE_AFTER_PRIMARY_KEYS")
        for row in left["rows"]:
            need(keyed.get(wire([row[k] for k in pk]))==row,"ALL_OLD_SQL_ROWS_UNCHANGED_"+name)
        oldkeys={wire([r[k] for k in pk]) for r in left["rows"]}
        added[name]=[r for r in right["rows"] if wire([r[k] for k in pk]) not in oldkeys]
    need(not added["slots"] and not added["versions"] and not added["contexts"] and
         not added["execution_budgets"],"NO_PARAMETER_CODE_ADOPTION_OR_NEW_CONTEXT")
    need(len(added["leases"])==2 and {r["id"] for r in added["leases"]}==set(lease_ids) and
         all(r["active"]==0 for r in added["leases"]),"EXACT_TWO_NEW_RELEASED_PARAMETER_LEASES")
    need(all(r["active"]==0 for r in before["leases"]["rows"]),"OLD_SIX_RELEASED_LEASES")
    need(len(added["profiles"])<=1 and not added["cursors"] and not added["requests"] and
         not added["costs"],"ONLY_NEW_ARTIFACT_ROOT_PROFILE_AND_CALL_ARTIFACTS")
    allowed={"profile","discovery","invocation-buffer","wsp-f32-paged-candidate",
             "wsp-native-complete-restoration","real3-private-current-field",
             "real3-engineering-rejection"}
    need(all(r["kind"] in allowed for r in added["artifacts"]),
         "ONLY_DECLARED_PARAMETER_ARTIFACT_KINDS")
    return added

def clone_saved_store(b):
    need(not getattr(b,"parameter_clone",None),"ONE_CREATE_ONLY_PARAMETER_CLONE")
    d=b.input_bindings["parameter_archive"]
    need({k:d[k] for k in ("bytes","sha256")}==ARCHIVE,"EXACT_ORIGINAL587_ARCHIVE")
    read_exact(d,b.counts,False)
    snapshot=json.loads(b.bytes(b.source_root/"PARAMETER_STORE_SNAPSHOT.public.json"))
    need(snapshot["prefix"]==PREFIX and snapshot["source_archive"]==ARCHIVE and
         snapshot["file_count"]==97 and snapshot["total_bytes"]==2182229,"EXACT_SNAPSHOT")
    root=b.out/"parameter_sdk_clone"
    need(not root.exists(),"FRESH_ISOLATED_PARAMETER_STORE")
    root.mkdir(mode=0o700);(root/"artifacts").mkdir(mode=0o700);b.parameter_clone=root
    fd=os.open(d["path"],os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        held=os.fstat(fd);need(regular_identity(held)[2]==d["bytes"],"HELD_ARCHIVE_EXTENT")
        with os.fdopen(os.dup(fd),"rb") as stream:
            with zipfile.ZipFile(stream,"r") as archive:
                members=archive.infolist()
                need(len(members)==2644 and len({x.filename for x in members})==2644,"ARCHIVE_DIRECTORY")
                by={x.filename:x for x in members}
                actual={x.filename for x in members if x.filename.startswith(PREFIX) and not x.is_dir()}
                expected={x["archive_member"] for x in snapshot["files"]}
                need(actual==expected and len(expected)==97,"ENTIRE_PARAMETER_SUBTREE")
                total=0;copied=[]
                def get(name,description):
                    b.due();info=by[name]
                    need(not info.is_dir() and not info.flag_bits&1 and
                         not stat.S_ISLNK(info.external_attr>>16) and
                         info.file_size==description["bytes"] and info.file_size<=2*1024**2,
                         "BOUNDED_ORIGINAL_ZIP_MEMBER")
                    raw=archive.read(info)
                    need(len(raw)==description["bytes"] and sha(raw)==description["sha256"],
                         "EXACT_MEMBER_CRC_AND_SHA")
                    return raw
                for item in snapshot["files"]:
                    rel=Path(item["path"])
                    need(not rel.is_absolute() and ".." not in rel.parts and
                         rel.as_posix()==item["path"] and
                         item["archive_member"]==PREFIX+item["path"],"EXACT_CLONE_PATH")
                    raw=get(item["archive_member"],item)
                    desc=create(root/rel,raw);copied.append(desc);total+=len(raw)
                    if rel.parts[0]=="artifacts":b.add(desc)
                need(total==2182229 and len(copied)==97,"COMPLETE_CLONE_BYTES")
                qraw=get(QUAL_MEMBER,QUAL);sqlraw=get(SQL_MEMBER,SQL_JSON)
                b.write_bytes("parameter_origin/QUALIFICATION_RESULT.private.json",qraw)
                b.write_bytes("parameter_origin/SQL_AFTER.original.private.json",sqlraw)
        need(regular_identity(os.fstat(fd))==regular_identity(held) and
             regular_identity(os.stat(d["path"],follow_symlinks=False))==regular_identity(held),
             "ARCHIVE_FD_AND_LEAF_UNCHANGED")
    finally:os.close(fd)
    read_exact(d,b.counts,False)
    before=sqlite3.connect("file:"+str(root/"state.sqlite3")+"?mode=ro",uri=True)
    try:
        observed=tables(before)
        need(observed==normalize_expected(json.loads(sqlraw)),"EXACT_SQL_BEFORE_CONSTRUCTOR")
    finally:before.close()
    need(len(observed["leases"]["rows"])==6 and
         all(row["active"]==0 for row in observed["leases"]["rows"]),"OLD_RELEASED_LEASES")
    b.parameter_before=observed;b.parameter_qualification=json.loads(qraw);b.parameter_seed_files=copied
    b.write_json("parameter_origin/CLONE_BASELINE.private.json",{
       "schema":"hepta.original379-real3.closed-clone.v1","source_archive":d,
       "all_files":copied,"tables":observed,"original_store_mutated":False,
       "current_live_store_state_claimed":False,"before_any_service_constructor":True})
    return root

def final_clone_check(b,lease_ids):
    after=tables(b.parameter_service.store.db)
    added=check_retained(b.parameter_before,after,lease_ids)
    for d in b.parameter_seed_files:
        if Path(d["path"]).name!="state.sqlite3":read_exact(d,b.counts,False)
    return b.write_json("PARAMETER_CLONE_AFTER.private.json",{
      "schema":"hepta.original379-real3.parameter-clone-after.v1",
      "before":b.parameter_before,"after":after,"added":added,
      "all_old_logical_rows_unchanged":True,"old_artifact_bytes_unchanged":True,
      "database_file_bytes_unchanged_claimed":False,
      "DDL_equivalence_beyond_columns_and_primary_key_claimed":False,
      "sqlite_sequence_internal_table_not_compared":True})
