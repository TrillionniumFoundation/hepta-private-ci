"""Check the controlled host's action and prediction digests from the trial, with no Rust build."""
import json
from pathlib import Path
import sys
from quote_bind import bind
from sense_prepare import HERE,check,digest,dump,pin
from year_clock import outcome


def verify(trial,source):
    row = json.loads((HERE/"year_host.json").read_bytes())
    report = row["record"]
    data = report["details"]
    for path,h in report["code"].items():
        check(digest(HERE/path)==h,"version "+path)
    name = HERE/"year_test.json"
    check(digest(name)==report["trial"],"trial")
    sample = json.loads(name.read_bytes())["sample"]
    check(sample["orders"]==digest(trial/"jobs")==report["jobs"],"jobs")
    jobs = json.loads((trial/"jobs").read_bytes())
    check(len(jobs)==sample["n"]==data["actions"]==30,"denominator")
    trace,paid = [],[]
    old_loss = total_loss = net = 0
    for k,(i,t,g,s,x,y,z,read,delta) in enumerate(jobs):
        check(t==k%5 and i==sample["ids"][k//5] and read in (0,1),"case")
        a,b,d = outcome(x,y,z,s)
        check(d==delta,"credit")
        old_loss += a
        total_loss += b if read else a
        net += read*d
        if read:
            paid.append(k)
        trace.append([i,t,read,y if read else x])
    check(pin(dump(paid))==data["commands"] and pin(dump(trace))==data["applied"],"decisions and outputs")
    check(net==sample["net"]==data["net"]==old_loss-total_loss-64*len(paid),"realized")
    check(data["baseline"]==old_loss and data["loss"]==total_loss and data["fee"]==64*len(paid),"loss")
    check(sample["buys"]==len(paid)==data["buys"]==data["dispatches"]==data["results"]==
          data["reopens"]==data["terminal_replays"]==25,"effects")
    check(data["cold_policies"]==6 and data["skips"]==5 and data["skip_calls"]==data["duplicates"]==0,"skip")
    check((data["lost"],data["lookups"],data["unavailable"])==(2,3,1),"recovery")
    check(row["source"]==digest(HERE/"year_case.rs") and row["passed"]==[["1","272"]],"scope")
    body,case = bind(source.read_bytes(),(HERE/"year_case.rs").read_text())
    check(pin(body)==row["basefile"] and pin(case)=="f685761ea29e0ae2731d4299ace69b20a2d39a320468fd0832ad9b659505d980",
          "test insertion before formatting")
    return dict(n=len(jobs),purchases=len(paid),net=net,full_build=False)


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True))
