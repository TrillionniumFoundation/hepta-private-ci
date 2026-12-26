"""Evaluate binary, exact and interval credit, keeping the current presentation out of its own update."""
from collections import Counter
import json
import os
from pathlib import Path
import sys

from episode_fit import data
from quarter_bare import mapped
from sense_prepare import HERE,check,digest

MID = 1<<50
M = 1088
LOCK = "bda9d4853f96e5c791ba1a16b87cea070aa257fa391174c3caa32b75bccbbb24"
WIDTHS = (1,2,3,4,5,6,7,8,9,10,11)


class Channel:
    def __init__(self,folder):
        self.fds = []
        try:
            ops = mapped(folder,LOCK,"pulse",self.fds)
            self.issue = ops["pulse_issue"]
            self.step = ops["pulse_step"]
            self.resolve = ops["pulse_resolve"]
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.fds:
            os.close(self.fds.pop())


class Link:
    def __init__(self,hw,width):
        self.hw = hw
        self.scale = (1<<width)-1
        self.private = M
        self.public = MID
        self.extra = 0
        self.fixed = False
        self.certain = False
        self.uses = 0

    def send(self,diff):
        issued = self.hw.issue(self.private,M+diff,self.scale)
        code,self.private = divmod(issued,4096)
        check(0<=code<=self.scale and 0<=self.private<2*M,"payload")
        self.uses += 1
        self.public = self.hw.step(self.public,code,self.scale)
        decision = self.hw.resolve(self.public)
        check(0<=self.public<=2*MID and decision in (0,1,2),"estimate")
        self.certain = decision==1
        self.fixed = self.certain
        if decision==2:
            self.extra += 1
            self.fixed = M*(self.public-MID)+self.private>M


def row(bus,rows,original):
    exact = [0,0]
    signs = [0,0]
    current = [False,False]
    links = [[Link(bus,b) for b in WIDTHS] for _ in range(2)]
    tally = Counter()
    measured = {k:Counter() for k in WIDTHS}
    for labels,g,_ in rows:
        a,b,c,*rest = labels
        p = int(a+b==2)
        # The transaction fixes each next proposition before opening d and g.
        official = exact[p]>0
        brief = signs[p]>0
        received = current[p]
        compressed = [(ch.public>MID,ch.certain,ch.fixed) for ch in links[p]]
        check(received==official,"one cumulative bit")
        d = rest[-1]
        common = g*p*d
        possible = g*(p!=d)
        oracle = common+max(0,possible)
        def utility(flip):
            action = d if flip else p
            reward = action*g
            check(reward==common+(p^int(flip))*possible and reward<=oracle,"strict comparison")
            return reward
        tally.update(n=1,eligible=int(p!=d),exact=utility(official),binary=utility(brief),
                     prefix=utility(received),different=int(brief!=official),
                     affected=int(brief!=official and d!=p),common=common,upper=oracle,
                     forced_loss=max(0,-common),missed=max(0,g-oracle))
        for width,(estimate,sure,replay) in zip(WIDTHS,compressed,strict=True):
            check(replay==official,"bounded prefix")
            measured[width].update(unconfirmed=utility(estimate),guard=utility(sure),corrected=utility(replay),
                                   disagrees=int(estimate!=official),actions=int(estimate!=official and p!=d))
        if p!=d:
            signed = (d-p)*g
            exact[p] += signed
            signs[p] += (d-p)*(2*int(g>0)-1)
            current[p] = exact[p]>0
            for ch in links[p]:
                ch.send(signed)
                check(exact[p]*ch.scale==M*(ch.public-MID)+ch.private-M,"telescoping")
    check(tally["exact"]==original["simple"]["leader"] and tally["n"]==original["n"],"earlier calibration")
    for i,w in enumerate(WIDTHS):
        states = [links[p][i] for p in (0,1)]
        check(sum(s.uses for s in states)==tally["eligible"],"transitions")
        measured[w].update(extra=sum(s.extra for s in states),payload=sum(s.uses*w+s.extra for s in states))
    return tally,measured


def main(bus,repo):
    known = json.loads((HERE/"episode_fit.json").read_bytes())["folds"]
    combined = Counter()
    counts = {b:Counter() for b in WIDTHS}
    files = []
    for k,group in data(repo).items():
        for (oid,r),obs in zip(group,known[k]["files"],strict=True):
            check(obs["oid"]==oid,"file")
            tally,measure = row(bus,r,obs)
            files.append(dict(oid=oid,group=k,**tally))
            combined.update(tally)
            for b in WIDTHS:
                counts[b].update(measure[b])
    check(len({f["oid"] for f in files})==47,"distinct")
    largest = max(files,key=lambda t:t["exact"])
    return dict(totals=combined,widths=counts,files=files,largest=largest["oid"],
                rest=combined["exact"]-largest["exact"],
                code={f:digest(HERE/f) for f in ("episode_fit.json","pulse_kernel.json","pulse_study.py",
                                                   "pulse_scan.cpp","pulse_scan.json")})


if __name__=="__main__":
    bus = Channel(Path(sys.argv[1]))
    try:
        print(json.dumps(main(bus,Path(sys.argv[2])),indent=2,sort_keys=True))
    finally:
        bus.close()
