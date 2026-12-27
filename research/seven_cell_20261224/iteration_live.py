"""One process per call. Producer and confirmation never share coordinator memory."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from iteration_review import STAGES,ports,validate,check,read,digest

HERE=Path(__file__).resolve().parent


def tree(path):
    return {str(p.relative_to(path)):digest(p.read_bytes()) for p in sorted(path.rglob("*")) if p.is_file()}


def produce(exe,code,libs,data,target):
    plan="af406e7d8c3dbb814a1d3beab9a4d4b15213707d"
    target.mkdir()
    (target/"host").mkdir()
    (target/"witness").mkdir()
    launches=[]
    def invoke(g,index,phase,root=target,valid=True):
        execute=valid and phase=="start"
        args=[exe,"handoff",sys.executable if execute else "/no-stage-port",code,libs,
              data if execute else "/no-public-data",root/"host",root/"witness",str(g),str(index),phase]
        result=subprocess.run(args,capture_output=True,timeout=300)
        if not valid:
            check(result.returncode and not result.stdout.strip(),"unexpected acceptance")
            if phase=="start":
                expected=b"unique generation" if not index else b"ReadBack"
                check(expected in result.stderr,"rejection happened at wrong boundary")
            return
        if result.returncode:
            raise ValueError(result.stderr.decode(errors="replace")[-750:])
        launches.append(digest(result.stdout))
        return json.loads(result.stdout)

    phases=[]
    denied=[]
    for g,name in enumerate(("first","second"),1):
        base=target/"host"/name
        witness=target/"witness"/name
        for index,stage in enumerate(STAGES[g-1]):
            start=invoke(g,index,"start")
            state=base/"receipts.bin"
            pre=state.read_bytes()
            pin=witness.read_bytes()
            check(len(pre)==512*index,"no receipt before readback")
            check(start["ports"]==ports(g,stage) and start["stage"]==stage,"stage ports")
            # Repeat Start with no interpreter or data. It must fail before issuing a second call.
            before=tree(target)
            invoke(g,index,"start",valid=False)
            check(before==tree(target),"duplicate start wrote files")
            denied.append([g,index])
            end=invoke(g,index,"read")
            after=state.read_bytes()
            check(after[:len(pre)]==pre and len(after)==len(pre)+512,"single appended record")
            check(witness.read_bytes().startswith(pin) and len(witness.read_bytes())==len(pin)+112,
                  "single confirmation")
            check(end["receipt"]==digest((base/f"s{index}.receipt").read_bytes())==
                  (base/f"s{index}.head").read_bytes().hex(),"original signing payload")
            check(after[-504:-472].hex()==end["receipt"],"same header pin")
            phases.append(dict(producer=start,consumer=end,payload=digest(after),witness=digest(witness.read_bytes())))
        seal=invoke(g,len(STAGES[g-1]),"seal")
        snapshot=tree(target)
        review=invoke(g,len(STAGES[g-1]),"review")
        check(snapshot==tree(target) and seal["cycles"]==review["cycles"] and
              not seal["ports"] and not review["ports"],"terminal recovery")
        check(len(witness.read_bytes())==(2+2*len(STAGES[g-1]))*112,"witness length")
    preserved=tree(target)
    # Replay the old entry against the new files, excluding any live role.
    old=subprocess.run([exe,"replay","/no-stage-port",code,libs,"/no-data",target/"host"],
                       capture_output=True,check=True,timeout=120)
    check(json.loads(old.stdout)["cycles"]==review["cycles"],"original replay")
    cases=[]
    with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
        for i,(key,label) in enumerate((("host/first/receipts.bin","earlier"),
             ("host/second/receipts.bin","latest"),("witness/first","earlier_ack"),
             ("witness/second","latest_ack"),("host/first/s2.receipt","training"),
             ("host/second/next.bin.readback","consumed"))):
            replica=Path(scratch)/str(i)
            shutil.copytree(target,replica)
            p=replica/key
            blob=p.read_bytes()
            p.write_bytes(blob[:-1])
            invoke(2,6,"review",replica,False)
            cases.append(label)
    check(preserved==tree(target),"original artifacts overwritten")
    record=dict(plan=plan,phases=phases,cycles=review["cycles"],rejected=cases,duplicate_start=denied,
                producer_consumer_processes=2*len(phases),successful_handoffs=len(launches),
                output_trace=digest("".join(launches).encode()),files=len(preserved),
                inventory=digest(json.dumps(preserved,sort_keys=True).encode()),original_replay=True,
                executable=digest(exe.read_bytes()),code=json.loads(old.stdout)["code"],
                entry=digest((HERE/"iteration_live.py").read_bytes()),production=False)
    validate(record,read(HERE/"observed.json"))
    return record


if __name__=="__main__":
    print(json.dumps(produce(*map(lambda arg:Path(arg).resolve(),sys.argv[1:])),indent=2,sort_keys=True))
