"""Behavioral limits of the frozen card_v2 APIs. Scratch DBs only; no service or GUI."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import os
import sqlite3
import subprocess
import sys


def check(ok,why):
    if not ok:
        raise ValueError(why)


def state(path):
    t,field=reg.read(path)
    with closing(sqlite3.connect(path)) as conn:
        versions=conn.execute("SELECT count(*) FROM versions").fetchone()[0]
        journal=conn.execute("SELECT count(*) FROM journal").fetchone()[0]
    return t,f.digest(field),versions,journal


def proposal(eng):
    parent=f.parent()
    x,y=f.EXTRA[:2]
    records=[(k,2*i+j,reg.EXPECTED[k]) for i,k in enumerate((x,y)) for j in range(2)]
    left=f.propose(eng,parent,records[:2])
    right=f.propose(eng,parent,records[2:])
    joint=f.propose(eng,left,records[2:])
    check(joint==f.propose(eng,right,records[:2])==f.propose(eng,parent,records),"field order")
    first=f.propose(eng,parent,records[:1])
    check(first==parent and f.propose(eng,first,records[1:2])==parent,"stateless proposal")
    wrong=[(k,t,label%7+1) for k,t,label in records[:2]]
    bad=f.propose(eng,parent,wrong)
    check(f.propose(eng,parent,wrong+records[:2])==parent and
          f.propose(eng,bad,records[:2])==bad,"conflicting rounds")
    check(reg.verify(eng,parent,bad)=="incorrect_rule","spec")
    return parent,left,right,joint,bad


def crash_worker(path,point):
    # This code runs only in a dedicated child process, in a new scratch directory.
    eng=f.h.CarryAssembly()
    old=f.parent()
    k=f.EXTRA[0]
    proposal=f.propose(eng,old,[(k,i,reg.EXPECTED[k]) for i in (0,1)])
    connect=sqlite3.connect
    class ExitAtJournal(sqlite3.Connection):
        def execute(self,statement,*args,**kwargs):
            cursor=super().execute(statement,*args,**kwargs)
            if point=="before" and statement.startswith("INSERT INTO journal"):
                os._exit(75)
            return cursor
    reg.sqlite3.connect=lambda *args,**kw:connect(*args,factory=ExitAtJournal,**kw)
    check(reg.transaction(path,eng,0,proposal)=="accepted","child commit")
    if point=="after":
        os._exit(76)
    raise RuntimeError("injection did not fire")


def crash_pair(root,folder,eng,old,left):
    path=folder/"crash.db"
    reg.initial(path)
    before=state(path)
    cases=[]
    for point,code,want in [("before",75,before),("after",76,(1,f.digest(left),2,1))]:
        proc=subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),str(root),
                             "--worker",point,"--scratch",str(path)],cwd=folder,
                            capture_output=True,timeout=60,check=False)
        check(proc.returncode==code and state(path)==want,"process exit "+point)
        cases.append(dict(point=point,token=want[0],versions=want[2],journal=want[3]))
    check(reg.transaction(path,eng,0,left)=="stale","lost response retry")
    check(reg.transaction(path,eng,1)=="reverted" and reg.read(path)==(2,old),"whole rollback")
    return cases


def lineage(folder,eng,old,a,b,ab,bad):
    table=folder/"lineage.db"
    reg.initial(table)
    check(reg.transaction(table,eng,0,bad)=="incorrect_rule","bad table")
    for token,candidate in enumerate((a,ab,None,None,b)):
        result=reg.transaction(table,eng,token,candidate)
        check(result==("reverted" if candidate is None else "accepted"),"branch")
    before=state(table)
    check(reg.verify(eng,b,ab)=="accepted","would pass elementwise")
    reason=None
    try:
        reg.transaction(table,eng,5,ab)
    except ValueError as ex:
        reason=str(ex)
    check(reason=="lineage collision" and state(table)==before and reg.read(table)==(5,b),
          "lineage conflict must not commit")
    # Positive specification alone satisfies the original transaction API.
    # No demonstrations are submitted to this separate registry.
    direct=folder/"spec.db"
    reg.initial(direct)
    by_table=f.compile_field(reg.EXPECTED)
    result=reg.transaction(direct,eng,0,by_table)
    check(result=="accepted" and reg.read(direct)==(1,by_table),"direct canonical field")
    return dict(separate_one_record_calls_preserve_parent=True,combined_two_records_add_alias=True,
                proposal_commutes=True,alternative_parent_reason=reason,
                unchanged_after_conflict=True,spec_only_result=result,
                spec_only_field=f.digest(by_table),wrong_votes_rejected=True)


def framing(folder):
    items=[(i+1,i%2,s) for i,s in enumerate((b"A",b"B",b"C",b"D"))]
    rows=[f.frame(i%2,x) for i,x in enumerate(items)]
    shifted=rows[2:]+rows[:2]
    check([f.unframe(i%2,w) for i,w in enumerate(shifted)]==items[2:]+items[:2] and
          items[2:]+items[:2]!=items,"pair-order scope")
    for i,w in enumerate(rows):
        try:
            f.unframe(1-i%2,w)
        except ValueError:
            continue
        raise AssertionError("wrong slot accepted")
    check(f.frame(False,(True,True,b"A"))==f.frame(0,(1,1,b"A")),"primitive typing")
    # The byte assembler permits a non-literal, unlike the parser/unframer.
    out_of_grammar=[f.frame(i,(1,0,b"-")) for i in (0,1)]
    for i,row in enumerate(out_of_grammar):
        try:
            f.unframe(i,row)
        except ValueError:
            continue
        raise AssertionError("literal gate")
    raw=store.validate(sql.run_local(store.packet(out_of_grammar)),out_of_grammar)
    check(raw==[(1,0,b"-")]*2,"raw SQL roundtrip only")
    program,query=store.packet(rows)
    path=folder/"drafts.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(program)
    with closing(sqlite3.connect(path)) as conn:
        check(store.validate(conn.execute(query).fetchall(),rows)==items,"reopen")
        changed=conn.execute("SELECT count(*) FROM (SELECT * FROM incoming EXCEPT SELECT * FROM draft)").fetchone()[0]
        check(changed==1,"intentionally changed fixture")
        try:
            conn.executescript(program)
        except sqlite3.OperationalError as ex:
            error=str(ex)
            conn.rollback()
        else:
            raise AssertionError("expected one-shot setup")
        check("already exists" in error and store.validate(conn.execute(query).fetchall(),rows)==items,
              "same-file retry")
    return dict(pair_reordering_preserves_slot_tags=True,wrong_slot_rejected=4,
                boolean_aliases_int_in_frame=True,raw_store_not_literal_validator=True,
                repeated_program_on_same_file=error,unchanged_drafts=True,fixture_incoming_differences=changed)


def main():
    global f,reg,store,sql
    ap=argparse.ArgumentParser()
    ap.add_argument("package",type=Path)
    ap.add_argument("--worker",choices=("before","after"),help=argparse.SUPPRESS)
    ap.add_argument("--scratch",type=Path,help=argparse.SUPPRESS)
    args=ap.parse_args()
    root=args.package.resolve()
    sys.path.insert(0,str(root))
    import card_field as f,card_registry as reg,card_store as store,edge_sql as sql,edge_demo
    edge_demo.verify()
    if args.worker:
        check(args.scratch==Path.cwd()/"crash.db" and Path.cwd().name.startswith("draft_qa_"),"worker scope")
        crash_worker(args.scratch,args.worker)
        return
    engine=f.h.CarryAssembly()
    old,a,b,ab,bad=proposal(engine)
    with TemporaryDirectory(prefix="draft_qa_") as temp:
        folder=Path(temp)
        report=dict(manifest=sha256((root/"SHA256SUMS").read_bytes()).hexdigest(),
                    lineage=lineage(folder,engine,old,a,b,ab,bad),
                    crash_reopen=crash_pair(root,folder,engine,old,a),
                    framing=framing(folder),device_actions=0,service_actions=0)
    print(json.dumps(report,sort_keys=True,indent=2))


if __name__=="__main__":
    main()
