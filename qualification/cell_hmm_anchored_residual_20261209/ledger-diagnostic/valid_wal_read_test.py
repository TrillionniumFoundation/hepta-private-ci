"""One well-formed, account-free database. Test three normal SQLite states; no cloud calls."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import sys
import time


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec);sys.modules[name]=obj;spec.loader.exec_module(obj)
    return obj


def main(root):
    manifest=json.loads((root/"PLAN.json").read_bytes())
    active=Path(manifest["reader_path"]);writer_path=Path(manifest["writer_reference_path"])
    assert hashlib.sha256(active.read_bytes()).hexdigest()==manifest["reader_sha256"]
    assert hashlib.sha256(writer_path.read_bytes()).hexdigest()==manifest["writer_sha256"]
    original=module("scientific_ledger_fixture_original",active)
    candidate=module("scientific_ledger_fixture_candidate",root/"candidate_dispatcher.py")
    writer=module("scientific_ledger_fixture_writer",writer_path)
    # Ordinary supported writer API registers only a local synthetic job. It never provisions or starts any worker.
    ledger=writer.Ledger(root/"private-fixture")
    profile=writer.Profile("local-fixture","never-started",str(root/"no-credentials-read"),"synthetic.invalid","synthetic-kernel","synthetic-session")
    job=ledger.submit(profile,"one-synthetic-event","print('this fixture is never executed')",artifacts=("a.json","b.json"),wall_seconds=1)
    expected=job["runner_sha256"];result=[]
    def lookup(phase):
        for label,reader in (("installed",original),("diagnostic_copy",candidate)):
            start=time.perf_counter()
            try:
                got=reader._ledger_runner(ledger.root,"job_id",job["job_id"])
                assert got==expected
                value="VALID"
            except reader.DispatchError as error:value=str(error)
            result.append(dict(phase=phase,reader=label,outcome=value,wall_s=time.perf_counter()-start))
    lookup("quiescent_valid_wal")
    with ledger.connection() as normal:
        normal.execute("BEGIN IMMEDIATE")
        lookup("normal_writer_immediate_transaction")
        normal.rollback()
    # In this isolated fixture only, an offline maintenance connection holds an exclusive SQLite file lock.
    lock=sqlite3.connect(ledger.path,timeout=2,isolation_level=None)
    try:
        lock.execute("PRAGMA locking_mode=EXCLUSIVE")
        lock.execute("BEGIN EXCLUSIVE")
        lock.execute("SELECT job_id FROM jobs WHERE job_id=?",(job["job_id"],)).fetchone()
        lookup("maintenance_exclusive_lock")
        lock.rollback()
    finally:lock.close()
    lookup("after_lock_closed")
    assert [r["outcome"] for r in result]==["VALID","VALID","VALID","VALID","DISPATCH_LEDGER_INVALID","DISPATCH_LEDGER_BUSY","VALID","VALID"],result
    return {"rows":result,"installed_reader_sha256":manifest["reader_sha256"],"candidate_sha256":hashlib.sha256((root/"candidate_dispatcher.py").read_bytes()).hexdigest(),
            "writer_reference":manifest["writer_sha256"],"source_calls_to_external_providers":0,"cloud_or_real_account_rows_read":0,"actual_blocking_attached_to_live_request":False,
            "scope":"Transient lock on a well-formed isolated database reproduces the generic error, with authentic writer schema. A normal WAL immediate transaction still permits reads. The candidate only makes a refused read more specific. No production source/deployment or ledger changed."}


if __name__=="__main__":
    out=main(Path(sys.argv[1]));print(json.dumps(out,indent=2))
