"""Independent aggregate sanity checks; full reproducibility needs both process runs."""
from pathlib import Path
import json,hashlib
from collections import Counter
root=Path(__file__).resolve().parent

def get(name):
    return json.loads((root/name).read_bytes())

def check(ok):
    if not ok:raise ValueError("inconsistent receipt")


def protect_history():
    # Fixture-level checks. These do not establish security against a database administrator.
    import tempfile,sqlite3
    from contextlib import closing
    from inbox import init,audit
    from source import db
    attempts=0
    with tempfile.TemporaryDirectory() as p:
        path=Path(p)/"archive.db"
        init(path,[])
        with closing(db(path)) as con:
            for n in (1,2):
                for statement in ("UPDATE archive SET seconds=0 WHERE id=?","DELETE FROM archive WHERE id=?"):
                    try:
                        with con:con.execute(statement,(n,))
                    except sqlite3.IntegrityError as e:
                        check(str(e)=="historical")
                        attempts+=1
                    else:raise AssertionError("history changed")
        with closing(db(path,True)) as con:
            check(audit(con)["remaining"]==0)
    check(not path.exists() and attempts==4)


def inspect():
    for name in ("LOCK.json","RECOVERY_LOCK.json"):
        for f,h in get(name).items():
            check(hashlib.sha256((root/f).read_bytes()).hexdigest()==h)
    protect_history()
    from repeat import inspect as parse_run
    _,seal=parse_run(root/"RESULTS.json")
    check(get("SEALS.json")==dict(consistent=True,runs=[seal,seal]))
    r=get("RESULTS.json")
    check(hashlib.sha256((root/"LOCK.json").read_bytes()).hexdigest()==r['lock'][0])
    check(r["references"]==[hashlib.sha256((root.parent/"table_bridge"/f).read_bytes()).hexdigest()
                              for f in ("EXPECTED.json","FIXTURE.json")])
    check(r["records"]==2784 and r["identical_pairs"]==464 and r["removed"])
    check(len(r["suite"])==29 and len(r["totals"])==6)
    overall=Counter()
    for a,stats in r["totals"].items():
        acc=Counter()
        for k,suite in r["suite"].items():
            c=suite[a]
            check(c["n"]==16 and c["eligible"]==9 and c["n"]==c["ok"]+c["wrong"]+c["empty"])
            check(c["utility"]==c["ok"]-4*c["wrong"])
            if k in ("forbidden","old_task"):check(c["ui"]==c["staged"]==0)
            if k in ("stage_damage","office_damage","return_loss","duplicate_return",
                     "revoke","rotate","stage_loss","return_alias","undo","successor","published_damage"):
                check(c["empty"]==16)
            check(all(suite["hia"][key]==suite["direct"][key] for key in c if key!="hia"))
            acc.update(c)
        check(dict(acc)==stats and sum(r["status"][a].values())==464)
        check(acc["wrong"]==sum(w[0]==a for w in r["wrong"]))
        check(acc["n"]==464 and acc["eligible"]==261)
        overall.update(acc)
    check(overall["n"]==2784 and overall["ui"]==972 and overall["transient"]==45)
    check(r["terminal"]["history"]==[[1,"prior_good",71],[2,"prior_error",74]])
    check(r["terminal"]["terminal_drafts"]==0 and r["terminal"]["integrity"])
    check(r["terminal"]["remaining"]==overall["ok"]+overall["wrong"]+45)
    check(r["calc"]["count"]==overall["staged"]-45==869)
    check(r["calc"]["nonzero_residuals"]==90)
    check(r["calc"]["recalculated"]==1738)
    check(r["examples"]["joint_all"]["status"]=="countercheck")
    check(r["examples"]["common"]["final"][-1]==r["examples"]["stable"]["final"][-1]+3)
    check(r["examples"]["common"]["ui"]==r["examples"]["joint_all"]["ui"])
    check(r["suite"]["twin_record"]["hia"]["ok"]==8 and r["suite"]["twin_record"]["screen"]["ok"]==9)
    w=get("RECOVERY.json")
    check(w["removed"] and w["source"]==r["trace"] and w["writer_busy"])
    check(sorted(w["exits"].values())==[73,74,75])
    check(w["legacy_exportable"]==8 and w["guarded_exported"]==6)
    check(w["terminal"]["history"]==r["terminal"]["history"])
    check(w["terminal"]["terminal_drafts"]==0 and w["terminal"]["remaining"]==4)
    check(w["outcome"]["during"]=="previously_read" and w["outcome"]["rotate"]=="not_exported")
    check(w["outcome"]["exit_uncommitted"]=="absent" and w["outcome"]["exit_released"]=="one_copy")
    check(w["outcome"]["successor"]=="newer_preserved")
    print(json.dumps(overall,sort_keys=True))

if __name__=="__main__":inspect()
