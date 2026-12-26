"""Reference relay and independent trace check for the four-participant run."""
import json
from pathlib import Path
import sys

from peer_agent import canonical,digest,require
from peer_device import CUT,ROUNDS,Participant,empty,initial
from peer_pack import shards
from peer_protocol import load,replay
from ticket_env import runtime


def route(t,out):
    # Return a sum of independent two-way links, without decoding the payloads.
    return [[[out[i^(1<<(t%2))][g][0],out[i^(1<<((t-1)%2))][g][1]]
             for g in range(8)] for i in range(4)]


def four(simulator,book):
    api = runtime(simulator)
    nodes = [Participant(s,api) for s in shards(book)]
    state = [initial() for _ in nodes]
    inbox = [empty() for _ in nodes]
    history = [[] for _ in nodes]
    barriers = []
    traffic = []
    for t in range(ROUNDS+2):
        out = []
        for i,p in enumerate(nodes):
            state[i],wire,items = p.advance(t,state[i],inbox[i])
            history[i].append(items)
            out.append(wire)
            require(t<CUT or wire==empty(),"nonempty suffix")
        if t<CUT or t==ROUNDS+1:
            barriers.append([dict(node=i,turn=t+1,history=digest(history[i]),state=digest(state[i]),
                                  out=out[i]) for i in range(4)])
        traffic.append(sum(len(v)//2 for node in out for group in node for v in group))
        inbox = route(t,out)
    world = load()
    reports = []
    for g in range(8):
        steps = []
        reports.append(replay(world,"stream",g,4,"cached",steps.append))
        for t,record in enumerate(steps):
            send = []
            for i in range(4):
                prior,event,after,trace,msg,_ = history[i][t][g]
                nxt = history[i][t+1][g][0]
                require(event==record["events"][i] and prior==event[1],"task")
                require(tuple(after)==record["local"][i] and nxt==record["states"][i],"barrier")
                if msg:
                    j = nodes[i].peer(t)
                    ack = history[j][t+1][g][-1]
                    send.append([i,j,msg,ack])
            require(sorted(send)==sorted(record["wire"]),"wire")
    require(sum(traffic)==sum(r[12] for r in reports),"bytes")
    return dict(barriers=barriers,traffic=traffic[:CUT],reports=reports)


if __name__=="__main__":
    print(canonical(four(sys.argv[1],sys.argv[2])).decode())
