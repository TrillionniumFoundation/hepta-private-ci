"""Construct an isolated local turn model package, seal all inputs before scoring."""
from pathlib import Path
import argparse,json,sys,shutil,subprocess
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
HERE=Path(__file__).resolve().parent
FILES=("turn_clock.py","turn_roles.py","turn_role_physical.json","turn_policy.py",
       "turn_checks.py","turn_events.py","hia_action.py","turn_probe.py")
ARMS={"theta":"history","single":"history","recent":"history","current":"current",
      "last":"last","never":"history","null":"current"}


def require(ok,n):
    if not ok:
        raise ValueError(n)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def protocol(vm=None):
    for lock in ("TURN_FROZEN.sha256","sgd_frozen.sha256","turn_calendar.sha256"):
        for line in (HERE/lock).read_text().splitlines():
            h,name=line.split()
            require(digest(HERE/name)==h,"changed "+name)
    if vm:
        for line in (HERE/"hia-vm-sources.sha256").read_text().splitlines():
            h,name=line.split()
            require(digest(vm/name)==h,"changed VM")
    return digest(HERE/"TURN_FROZEN.sha256")


def run(command):
    result=subprocess.run([sys.executable,"-ISB",*map(str,command)],stdout=subprocess.PIPE,check=True)
    return json.loads(result.stdout)


def install(folder,vm,domain="alarm"):
    require(domain in ("calendar","alarm"),"scope")
    lock=protocol(vm)
    folder.mkdir(mode=0o700)
    for f in FILES:
        shutil.copyfile(HERE/f,folder/f)
    (folder/"turn_vm").symlink_to(vm.resolve(),target_is_directory=True)
    sources={}
    for name in ARMS:
        strategy=name if name in ("single","recent","never") else "theta"
        expr='clear()' if name=="null" else f'evaluate(history,utterance,"{domain}","{strategy}")'
        path=folder/(name+".py")
        path.write_text("from turn_policy import evaluate,clear\ndef predict(history,utterance):\n    return "+expr+"\n")
        sources[name]=digest(path)
    return dict(checks=run([folder/"turn_checks.py"]),clients=sources,lock=lock)


def invoke_sgd(action,split,cache,params):
    common=["--split",split,"--cache",cache]
    if split=="train":
        common.extend(["--shards",16,"--limit",2048])
    return run([HERE/"sgd_eval.py",action,*common,*params])


def seal(work,vm,split,cache):
    folder=work/"model"
    work.mkdir(mode=0o700)
    state=install(folder,vm,"calendar" if split=="train" else "alarm")
    def execute(k):
        report=invoke_sgd("predict",split,cache,["--model",folder/(k+".py"),"--mode",ARMS[k],
                            "--out",work/(k+".jsonl")])
        require(report["model"]==state["clients"][k],"model change")
        report.pop("elapsed_seconds")
        return report
    with ThreadPoolExecutor(4) as executor:
        reports=dict(zip(ARMS,executor.map(execute,ARMS),strict=True))
    for f in FILES:
        require(digest(HERE/f)==digest(folder/f),"candidate changed")
    require(protocol(vm)==state["lock"],"protocol drift")
    return dict(split=split,production=False,device_actions=0,**state,reports=reports)


def score(work,cache,source,pin):
    require(digest(source)==pin,"seals changed")
    state=json.loads(source.read_bytes())
    require(state["lock"]==protocol(),"program drift")
    split=state["split"]
    def one(k):
        report=state["reports"][k]
        key=report["predictions_sha256"]
        data=invoke_sgd("score",split,cache,["--pred",work/(k+".jsonl"),"--sha256",key])
        require(data["model"]==report["model"] and data["config"]["mode"]==ARMS[k] and
                data["counts"]["user_turns"]==report["user_turns"],"wrong arm")
        return data["counts"]
    with ThreadPoolExecutor(4) as executor:
        counts=dict(zip(ARMS,executor.map(one,ARMS),strict=True))
    return dict(split=split,seal=pin,counts=counts,gates=decide(counts))


def decide(counts):
    q=counts["theta"]
    n=q["exact_target_turn"]
    fields=("commit","bound","correction")
    gates=dict(support=all(q[f]>0 for f in fields),
        target=10*n>=7*q["target_turns"]>0,
        outside=q["nontarget_turns"]>0 and 200*q["service_false_positive"]<=q["nontarget_turns"],
        exact_commit=q["commit"]>0 and 5*q["commit_and_time_hit"]>=3*q["commit"],
        no_spurious=(q["commit_false_positive"]==q["incorrect_binding_on_commit"]==0),
        current=n>counts["current"]["exact_target_turn"],recent=n>counts["recent"]["exact_target_turn"],
        single=n>counts["single"]["exact_target_turn"])
    return dict(**gates,passed=all(gates.values()))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("seal","score"))
    parser.add_argument("directory",type=Path)
    parser.add_argument("cache",type=Path)
    parser.add_argument("--vm",type=Path)
    parser.add_argument("--split",choices=("train","dev","test"))
    parser.add_argument("--record",type=Path)
    parser.add_argument("--pin")
    a=parser.parse_args()
    if a.action=="seal":
        require(a.vm and a.split,"vm and split required")
        result=seal(a.directory,a.vm,a.split,a.cache)
    else:
        require(a.record and a.pin,"sealed reference required")
        result=score(a.directory,a.cache,a.record,a.pin)
    print(json.dumps(result,sort_keys=True))
