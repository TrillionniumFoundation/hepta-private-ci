"""Independent read-only conservation and sequence audit of retained trial DBs."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import sqlite3


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def check(root):
    summary=json.loads((root/"SUMMARY.json").read_text())
    assert summary["passed"] and summary["tests_run"] == 13 and summary["source_unchanged"]
    counts={"databases":0,"trials":0,"history_rows":0,"pending_trials":0,"terminal_trials":0,"sequence_invocations":0,"native_sequence_invocations":0,"host_sequence_invocations":0,"training_step_contribution":0}
    cases=[]
    for path in sorted((root/"cases").rglob("*.sqlite")):
        with sqlite3.connect("file:"+str(path)+"?mode=ro", uri=True) as db:
            db.row_factory=sqlite3.Row
            assert [tuple(x) for x in db.execute("PRAGMA integrity_check")] == [("ok",)]
            counts["databases"]+=1
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='learning_trial_meta_v1'").fetchone():
                continue
            meta=db.execute("SELECT * FROM learning_trial_meta_v1").fetchone()
            envelope=json.loads(meta["envelope"])
            assert meta["digest"] == digest(envelope)
            meters=envelope["meters"]
            names=sorted(meters)
            expected={name:{"total":meters[name]["total_calls"],"held":0,"charged":0} for name in names}
            rows=db.execute("SELECT * FROM learning_trials_v1 ORDER BY rowid").fetchall()
            assert len(rows)<=envelope["max_trials"]
            records=[]
            for row in rows:
                counts["trials"]+=1
                request=json.loads(row["request"])
                admission=json.loads(row["admission"])
                assert row["request_digest"] == digest(request)
                assert request["trial_id"] == row["trial_id"]
                assert request["allowance_digest"] == digest(envelope)
                assert request["source"]["trial_allowance_digest"] == digest(envelope)
                assert admission["request_digest"] == row["request_digest"]
                assert admission["source_digest"] == digest(request["source"])
                assert admission["evaluator_digest"] == envelope["evaluator_digest"]
                assert admission["admission_authority_digest"] == envelope["admission_authority_digest"]
                assert admission["profile_digest"] == request["profile_digest"]
                assert request["profile_digest"] in envelope["profiles"]
                semantic_work={"work":request["work"],"source_artifacts":{cell:digest(binding["identity"]) for cell,binding in request["components"].items()}}
                assert row["work_digest"] == request["work_digest"] == admission["work_digest"] == digest(semantic_work)
                maximum=request["maximum"]
                assert set(maximum) == set(names) and sum(maximum.values()) <= envelope["max_invocations_per_trial"]
                reserved={cell:sum(maximum[name]*meters[name]["train_steps_by_cell"][cell] for name in names) for cell in envelope["semantic_caps"]}
                assert reserved == request["training_steps_reserved"]
                for cell, amount in reserved.items():
                    assert amount <= request["learning"].get(cell,{}).get("train_steps",0)
                    assert amount <= envelope["semantic_caps"][cell]["max_train_steps"]
                history=db.execute("SELECT * FROM learning_trial_history_v1 WHERE trial_id=? ORDER BY rowid",(row["trial_id"],)).fetchall()
                assert sum(x["kind"] == "reserved" for x in history) == 1
                assert sum(x["kind"] == "readback-start" for x in history) <= envelope["max_readbacks"]
                counts["history_rows"]+=len(history)
                if row["status"] == "pending":
                    counts["pending_trials"]+=1
                    assert row["receipt"] is None and not any(x["kind"] == "terminal" for x in history)
                    for name in names: expected[name]["held"]+=maximum[name]
                else:
                    counts["terminal_trials"]+=1
                    receipt=json.loads(row["receipt"])
                    outcome=receipt["outcome"]
                    assert outcome["status"] == row["status"] and receipt["request_digest"] == row["request_digest"] == outcome["request_digest"]
                    assert sum(x["kind"] == "terminal" for x in history) == 1
                    terminal=next(json.loads(x["record"]) for x in history if x["kind"] == "terminal")
                    assert terminal["receipt_digest"] == digest(receipt)
                    sequence=base64.b64decode(outcome["sequence_b64"],validate=True)
                    assert hashlib.sha256(sequence).hexdigest() == outcome["sequence_sha256"]
                    assert len(sequence)%2 == 0 and len(sequence)<=2*sum(maximum.values())
                    issued,returned=dict.fromkeys(names,0),dict.fromkeys(names,0)
                    for position in range(0,len(sequence),2):
                        start,end=sequence[position:position+2]
                        assert start%3 == 0 and start//3<len(names) and end in (start+1,start+2)
                        name=names[start//3]
                        issued[name]+=1
                        returned[name]+=int(end == start+1)
                    assert outcome["issued"] == issued and outcome["returned_successfully"] == returned
                    charged_steps={cell:sum(issued[name]*meters[name]["train_steps_by_cell"][cell] for name in names) for cell in envelope["semantic_caps"]}
                    assert charged_steps == receipt["training_steps_issued"]
                    assert receipt["training_steps_reserved"] == reserved
                    for cell in charged_steps: assert charged_steps[cell] <= reserved[cell]
                    counts["training_step_contribution"]+=sum(charged_steps.values())
                    for name in names:
                        assert issued[name]<=maximum[name]
                        assert receipt["released_proven_unused"][name] == maximum[name]-issued[name]
                        expected[name]["charged"]+=issued[name]
                        counts["sequence_invocations"]+=issued[name]
                        counts["native_sequence_invocations" if meters[name]["unit"] == "native_invocation" else "host_sequence_invocations"]+=issued[name]
                records.append({"trial_id":row["trial_id"],"status":row["status"],"request_digest":row["request_digest"]})
            actual={row["meter"]:{key:row[key] for key in ("total","held","charged")} for row in db.execute("SELECT * FROM learning_trial_budget_v1")}
            assert actual == expected
            assert all(value["held"]+value["charged"] <= value["total"] for value in actual.values())
            assert db.execute("SELECT count(*) FROM learning_trial_history_v1").fetchone()[0] <= envelope["max_trials"]*(2+2*envelope["max_readbacks"])
            cases.append({"database":str(path.relative_to(root)),"allowance":actual,"trials":records})
    parent_calls=sum(json.loads(path.read_text())["parent_process_native_calls"] for path in (root/"cases").rglob("FINAL_ACCOUNTING.json"))
    child_calls=sum(json.loads(path.read_text())["native_calls"] for path in (root/"cases").rglob("*.native.json"))
    interruptions=[json.loads(path.read_text()) for path in (root/"cases").rglob("*.process.json")]
    assert len(interruptions)==5 and all(row["returncode"] == row["expected"] for row in interruptions)
    counts.update(parent_native_calls=parent_calls,child_native_calls=child_calls,actual_native_calls=parent_calls+child_calls,process_interruptions=len(interruptions))
    assert counts["databases"]==26 and counts["trials"]==15 and counts["history_rows"]==40
    assert counts["actual_native_calls"]==12 and counts["training_step_contribution"]==64
    return {"schema":"hepta.learning-trial-ledger-independent-check.v1","passed":True,"source_commit":summary["source_commit"],"development_only":summary["development_only"],"counts":counts,"cases":cases,"limits":"Trusted host and immutable per-meter contribution map; no FLOP, energy, OS resource enforcement, or RSI claim."}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    report=check(args.root)
    with args.output.open("x") as stream: json.dump(report,stream,sort_keys=True,indent=2)
    print(json.dumps(report["counts"],sort_keys=True,indent=2))
