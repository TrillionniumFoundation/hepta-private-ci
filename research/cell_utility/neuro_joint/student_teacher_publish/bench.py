"""Measure successful and interrupted publications with independent post-hoc archive controls."""
from collections import Counter,defaultdict
from contextlib import ExitStack
import json
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from prefix import encoded
from ..student_teacher_dynamic import bench as sim
from . import channel,codec,fast

old,check = sim.old,sim.check
HERE = Path(__file__).parent
FILES = ("PLAN.md","bench.py","codec.py","viewer.py","channel.py","fast.py","test_codec.py","test_fast.py",
         "../student_teacher_integer/results.json","../student_teacher_integer/table.py",
         "../student_teacher_dynamic/results.json","../student_teacher_dynamic/worker.py",
         "../student_teacher_dynamic/bench.py","../student_teacher_dynamic/control.py",
         "../student_teacher_dynamic/transport.py","../student_teacher_dynamic/rolling.py",
         "../student_teacher_withdraw/bench.py","../student_teacher_suffix/delta.py",
         "../student_teacher_equivalence/classes.py")


def cold_compare(hub,devices,packets,cold,actual):
    active = set(hub.links)
    bank = old.new_bank({k:p for k,p in packets.items() if k[0] in active})
    check(hub.bank.present==bank.present and hub.bank.n==bank.n and
          set(hub.bank.totals)==set(bank.values))
    for key,row in hub.bank.totals.items():
        check([v*hub.bank.denominator for v in bank.values[key]]==row)
    replies,_ = fast.m.assemble(bank,{i:devices[i] for i in active},{})
    policies,fit = cold.compare(bank,replies)
    for i,(req,res,_) in replies.items():
        check(hub.records[i].raw==req and encoded(fast.d.pack(hub.records[i].reply))==encoded(fast.d.pack(res)))
    check(policies==actual[0] and encoded(fit)==encoded(actual[1]))
    return policies,fit


def run(repo):
    clock,tally = fast.Clock(),defaultdict(Counter)
    with TemporaryDirectory() as tmp,ExitStack() as stack:
        directory = Path(tmp)
        with clock.phase("preparation"):
            prior = json.loads((sim.HERE/"results.json").read_bytes())
            integer = json.loads((HERE/"../student_teacher_integer/results.json").read_bytes())
            devices,packets,_,cold,heldout = old.collect(repo)
            slots = sorted(devices)
            meta,sizes = sim.fixtures(repo,directory,slots)
            check(sizes==prior["fixtures"])
            evaluator = sim.Independent(heldout,meta)
            view = directory/"viewer"
        with clock.phase("coordinator_setup"):
            hub = fast.Fast(stack,tally,view)
        phases = []
        history = []
        for op,i in sim.schedule(slots):
            current = fast.Clock()
            hub.change(op,i,directory/str(i),current)
            contacts,offline = hub.refresh(op,current)
            answer,value,observation,fault = hub.publish(current)
            kind,candidates,options,previous = observation
            with current.phase("consumer_score"):
                result = hub.predict()
            with current.phase("independent_checks"):
                hub.audit()
                check(previous is None or op=="join")
                check(kind in codec.FULL or (op=="join" and previous is not None))
                channel.compare(options,previous,value)
                policies,fit = cold_compare(hub,devices,packets,cold,answer)
                expected,net = evaluator.score(policies,fit)
                check(expected==result)
                state = dict(epoch=hub.epoch,operation=op,active=len(hub.links),requests=contacts,
                             offline=offline,net=float(net),switched=result["reasons"].get("switch",0),
                             **result["totals"])
                check(state==prior["versions"][hub.epoch-1])
                check(contacts==integer["versions"][hub.epoch-1]["contacts"])
                if op=="withdraw":
                    dev,ticket = devices.pop(i)
                    dev.revoke(ticket)
                history.append(dict(epoch=hub.epoch,operation=op,active=len(hub.links),
                                    requests=contacts,kind=kind,costs=candidates,
                                    publication_fault=fault,turns=result["totals"]["turns"],net=float(net)))
            del observation,options,previous,value,answer,policies,fit
            clock.cpu.update(current.cpu)
            clock.wall.update(current.wall)
            phases.append(dict(epoch=hub.epoch,**current.report()))
            print(f"verified publication {hub.epoch} ({kind})",file=sys.stderr,flush=True)
        with clock.phase("viewer_control"):
            hub.feed.close()
            view.unlink()
        check(not list(directory.iterdir()) and not devices and hub.epoch==40 and not net)
        check(not hub.records and not hub.links and not hub.bank.totals and hub.bank.denominator==1)
        check(dict(hub.cost)==prior["activities"] and hub.waited==set(prior["offline_cases"]))
        check(tally["calibration"]==prior["pipe"]["calibration"] and
              tally["enrolment"]==prior["pipe"]["enrolment"])
        check(hub.feed.costs["sent"]==tally["publication"]["sent"] and
              tally["publication"]["requests"]==40 and tally["retry"]["requests"]==1)
        check(hub.feed.costs["eligible"]==19 and len(cold.memo)==prior["fold_sets"])
    report = dict(versions=history,training=hub.cost,publication=hub.feed.costs,methods=hub.feed.choices,
                  candidate_checks=sum(len(v["costs"]) for v in history),
                  pipe=tally,fixtures=sizes,turn_checks=len(history)*5420,fold_sets=len(cold.memo),
                  device_processes=len(slots),consumer_processes=2,cleared=True,discrepancies=0,
                  files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})
    return report,dict(versions=phases,**clock.report())


if __name__=="__main__":
    report,costs = run(Path(sys.argv[1]))
    if len(sys.argv)>2:
        with open(sys.argv[2],"x") as out:
            print(json.dumps(costs,sort_keys=True,indent=2),file=out)
    print(json.dumps(report,sort_keys=True,indent=2))
