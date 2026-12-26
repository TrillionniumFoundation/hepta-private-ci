"""Run the frozen binary probe. Keep truth and population scores outside the switch."""
from hashlib import sha256
import json
from pathlib import Path

from . import panel

p,m,d,check = panel.p,panel.m,panel.d,panel.check
HERE = Path(__file__).parent
FILES = ("PLAN.md","protocol.py","test_protocol.py","panel.py","test_panel.py","train.py",
         "law.py","test_law.py","evaluate.py","test_evaluate.py",
         "../student_teacher_peer/basis.py","../student_teacher_peer/results.json",
         "../student_teacher_grouping/selection.json","../student_teacher_feedback/server.py",
         "../student_teacher_feedback/client.py","../student_teacher_sharing/devices.py",
         "../student_teacher_probe/optimal.py","../student_teacher_posterior/population.py")


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def grant(seed,mode,k,row,model,codec):
    length = p.PREFIX+p.FIT
    data = d.snapshot(panel.sequence(seed,mode,k,row),(p.PREFIX,length),model)
    boundary = p.n.ROW.size+d.BILL.size
    front = d.Block.unpack(data[:boundary],p.PREFIX).scores
    all_events = d.Block.unpack(data[boundary:],length)
    tail = tuple(x-y for x,y in zip(all_events.scores,front,strict=True))
    packets = (codec.encode(front,p.PREFIX),codec.encode(tail,p.FIT))
    bill = [all_events.correct,all_events.reads,all_events.bits,all_events.points,
            all_events.scores[p.BASE]-10*length]
    return packets,bill


def session(seed,mode,k,model,codec):
    source = panel.cohort(seed,mode,k)
    pairs = [grant(seed,mode,k,row,model,codec) for row in source]
    first = [codec.restore(pair[0],p.PREFIX) for pair,bill in pairs]
    rest = [codec.restore(pair[1],p.FIT) for pair,bill in pairs]
    actions = p.fit(first,rest)
    invoices = [bill for pair,bill in pairs]
    totals = list(map(sum,zip(*invoices,strict=True)))
    return dict(actions=actions,bills=totals,ledger=p.n.root(invoices),
                training=p.n.root([first,rest]),source=p.n.root(source))


def run():
    files = identity()
    seed_bytes = (HERE/"seed.txt").read_bytes()
    fresh = m.t.parse(seed_bytes)
    old,_ = m.prior()
    check(fresh!=old)
    prior = json.loads((m.HERE/"selection.json").read_bytes())
    check(prior["files"]==m.identity())
    model = d.frozen()
    codec = p.basis.certified(model)
    peer = json.loads((HERE/"../student_teacher_peer/results.json").read_bytes())
    check(p.n.root(codec.reconstruction)==peer["basis"]["inverse"])
    choices = {}
    for mode,runs in panel.COUNTS.items():
        seed = old if mode==panel.EXPOSED else fresh
        choices[mode] = [session(seed,mode,k,model,codec) for k in range(runs)]
    known = choices[panel.EXPOSED][0]["actions"]
    check(known["local"]["actions"]["all_erm"]==prior["local"]["all"])
    check(known["sorted"]["actions"]["all_erm"]==
          bytes(m.choices(prior["groups"]["all"]["request_48"][0])).hex())
    check(files==identity())
    return dict(files=files,seed=sha256(seed_bytes).hexdigest(),choices=choices,
                limits={str(k):p.limits(k) for k in (1,16)},bytes_per_device=[
                    codec.bytes(n)["basis"] for n in (p.PREFIX,p.FIT)])


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
