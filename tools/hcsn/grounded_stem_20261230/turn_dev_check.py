"""Offline evidence checks for the first Alarm_1 evaluation. No network or execution."""
from pathlib import Path
import json,sys
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import turn_trial as trial,turn_probe as probe


def read(name):
    return json.loads((HERE/name).read_bytes())


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def verify():
    record=HERE/"turn_seal_dev.json"
    pin="54dd513e4e4cd01d1715ae02afffd15423158b44251addbabae903bcff557e6a"
    seal=read(record)
    results=read("turn_dev_results.json")
    check(trial.digest(record)==pin==results["seal"] and seal["lock"]==trial.protocol(),"dev seal")
    check(seal["split"]==results["split"]=="dev" and seal["device_actions"]==0,"scope")
    c=results["counts"]
    check(c.keys()==seal["reports"].keys()==trial.ARMS.keys(),"arms")
    for arm,r in c.items():
        a=seal["reports"][arm]
        check(a["model"]==seal["clients"][arm] and a["mode"]==trial.ARMS[arm],"client")
        check(a["user_turns"]==r["user_turns"]==r["target_turns"]+r["nontarget_turns"]==24363 and
              r["dialogues"]==a["dialogues"]==2482 and r["target_dialogues"]==37,"totals")
        check(r["commit_hit"]==r["commit_and_time_hit"]+r["incorrect_binding_on_commit"],"commit split")
        check(r["target_turns"]==r["set"]+r["query"]+r["other"]==229,"groups")
        check(r["commit"]==40 and r["bound"]==123 and r["correction"]==7 and
              r["carry"]==42 and r["repeated"]==r["distant"]==0,"support")
        check(r["exact_target_dialogue_all_turns"]<=r["exact_target_dialogue"]<=37,"bounds")
    gates=trial.decide(c)
    check(gates==results["gates"] and {k for k,v in gates.items() if not v}=={"recent","single","passed"},"gate")
    check(c["theta"]==c["single"] and dict(c["theta"],query_pred=65,service_hit=229)==c["recent"],
          "recent differs in two counts")
    q=c["theta"]
    check((q["exact_target_turn"],q["commit_and_time_hit"],q["correction_hit"],
           q["service_false_positive"],q["exact_target_dialogue"])==(196,31,6,0,21),"dev")
    rows=probe.prepare(HERE/"turn_probe_blind.jsonl")
    raw=(HERE/"turn_probe_predictions.json").read_bytes()
    check(sha256(raw).hexdigest()=="36062746bc79f8c2aa76674bce44d1ed9511c51ea24c347fc2410d658c857af2","synthetic seal")
    p=json.loads(raw)
    check(set(p)==set(c)-{"null"},"probe arms")
    table=probe.report(rows,p)
    check(table==read("turn_probe_results.json"),"synthetic recompute")
    m=table["theta"]
    check(m["exact"]==10 and m["miss"]==10 and m["corrected"]==2 and m["extra"]==0,"missed calls")
    return dict(dev=q["exact_target_turn"],probe=m["exact"],passed=False)


def compare(work):
    seal=read("turn_seal_dev.json")
    def lines(arm):
        data=(work/(arm+".jsonl")).read_bytes()
        check(sha256(data).hexdigest()==seal["reports"][arm]["predictions_sha256"],"dev predictions")
        items=data.splitlines()[1:-1]
        check(len(items)==24363,"dev turns")
        return items
    base=lines("theta")
    return {arm:sum(x!=y for x,y in zip(base,lines(arm),strict=True)) for arm in trial.ARMS}


if __name__=="__main__":
    data=verify()
    if len(sys.argv)==2:
        data["different"]=compare(Path(sys.argv[1]))
    print(json.dumps(data,sort_keys=True))
