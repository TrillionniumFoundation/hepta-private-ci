"""A participant executes its own simulator shard. No NumPy or policy lookup outcomes."""
import json
from pathlib import Path
import sys

from peer_agent import Codec,accept,acknowledge,canonical,digest,require,response
from ticket_env import Goal,Scenario,Session,STOP,LIST,expert,runtime

CUT = 10
ROUNDS = 128


def keys(view,choices):
    """Independent packed encoding of View.features."""
    for c in choices:
        if c.pos<0:
            mask = 1 | (int(view.loaded)<<1) | (int(bool(view.stale))<<2)
        else:
            g = view.goals[c.pos]
            seen = view.known.get(g.title,{})
            flags = [True,view.loaded,g.title in view.stale,view.loaded and not seen,
                     seen.get("status")=="Open",seen.get("status")=="Resolved",
                     g.state=="Resolved",g.state=="Closed",seen.get("priority")==g.priority]
            mask = sum(1<<j for j,x in enumerate(flags) if x)
        yield (mask<<(9*c.op)) | (int(c.op==LIST and view.failure)<<63)


class Participant:
    def __init__(self,shard,api):
        self.node = shard["node"]
        self.groups = shard["groups"]
        self.api = api
        self.models = []
        for policy in shard["policies"]:
            table = {k:(addr,score) for k,addr,score in policy["rows"]}
            for j,(a,b,sa,sb) in enumerate(policy["basis"]):
                require(table[a]==(1<<j,sa) and table[b]==(0,sb),"local scores")
            self.models.append((table,Codec(policy["basis"])))

    def execute(self,group,t,weights):
        src = self.groups[group]
        v = src["tasks"][t]
        table,codec = self.models[src["model"]]
        c = Scenario(tuple(Goal(**g) for g in v["requests"]),v["start"],v["style"],tuple(v["faults"]))
        s = Session(self.api,c)
        asked = 0
        offset = {0:0,1:weights[0],2:weights[1]}
        for _ in range(3+8*len(c.requests)):
            choices = s.view.candidates()
            masks = list(keys(s.view,choices))
            data = [table[k] for k in masks]
            j = max(range(len(data)),key=lambda i:data[i][1]+offset[data[i][0]])
            if j==STOP and any(k for k,_ in data):
                y = choices.index(expert(s.view,c.style))
                asked = data[y][0]
                require(asked in (1,2) and not codec.inspect(weights)&asked,"query")
                require(codec.rows[asked]==masks[y].to_bytes(8,"little")+masks[STOP].to_bytes(8,"little"),
                        "preference")
            s.apply(choices[j])
            if s.stopped:
                break
        z = s.evaluate()
        require(z["stopped"] and not any(z[k] for k in ("outside","duplicate","bad_close","errors")),"execution")
        log = [512*group+4*t+self.node,codec.inspect(weights),z["success"],asked,z["calls"],z["writes"]]
        return codec.update(weights,asked),log,digest([s.actions,dict(z)])

    def peer(self,t):
        return self.node^(1<<(t%2))

    def advance(self,t,state,inbound):
        # The previous packet and the acknowledgement of our packet two rounds ago
        # arrive together. A partner is never revisited sooner in the four-node cycle.
        require(state["turn"]==t and len(inbound)==len(state["local"])==8 and 0<=t<ROUNDS+2,"barrier")
        local,outgoing,records = [],[],[]
        i = self.node
        for g,(old,(packet,receipt)) in enumerate(zip(state["local"],inbound)):
            weights,cache,prev,late = old
            cache = list(cache)
            codec = self.models[self.groups[g]["model"]][1]
            if late:
                require(t>=2 and bytes.fromhex(receipt)==acknowledge(i,self.peer(t-2),t-2),"receipt")
                cache[self.peer(t-2)] |= late
            else:
                require(not receipt,"unsolicited receipt")
            ack = b""
            if packet:
                require(0<t<=ROUNDS,"delivery")
                j = self.peer(t-1)
                weights,bits,ack = accept(codec,weights,j,i,t-1,bytes.fromhex(packet))
                cache[j] |= bits
            pre = codec.inspect(weights)
            sent,wire = 0,b""
            log = trace = None
            if t<ROUNDS:
                weights,log,trace = self.execute(g,t,weights)
                j = self.peer(t)
                wire = response(codec,weights,i,j,t,cache[j])
                if wire:
                    sent = codec.decode(i,j,t,wire)
            local.append([list(weights),cache,sent,prev])
            outgoing.append([wire.hex(),ack.hex()])
            records.append([pre,log,list(weights),trace,wire.hex(),ack.hex()])
        return dict(turn=t+1,local=local),outgoing,records


def empty():
    return [["",""] for _ in range(8)]


def initial():
    return dict(turn=0,local=[[[0,0],[0]*4,0,0] for _ in range(8)])


def drive(node,turn,inbox):
    state = initial() if turn==0 else json.loads(Path(f"s{turn}.json").read_bytes())
    require(turn<=CUT,"barrier")
    for t in range(turn,ROUNDS+2 if turn==CUT else turn+1):
        state,out,records = node.advance(t,state,inbox)
        if turn==CUT:
            require(out==empty(),"unexpected tail traffic")
        inbox = empty()
        with Path(f"log{t}.json").open("xb") as f:
            f.write(canonical(records))
    with Path(f"s{state['turn']}.json").open("xb") as f:
        f.write(canonical(state))
    if turn==CUT:
        require(all(w and min(w)>0 and prev==late==0 for w,_,prev,late in state["local"]),"incomplete")
    history = [json.loads(Path(f"log{t}.json").read_bytes()) for t in range(state["turn"])]
    return dict(node=node.node,turn=state["turn"],out=out,history=digest(history),state=digest(state))


if __name__=="__main__":
    node = Participant(json.loads(Path("shard.json").read_bytes()),runtime("ticket_api.py"))
    print(canonical(drive(node,int(sys.argv[1]),json.load(sys.stdin))).decode())
