from datetime import timedelta
from prefix import root
from ..direct_repeated.study import check,IDS,bit
from ..direct_tick_skip.code import encode,decode,POLL,REPORT,PLAIN
from ..direct_tick_fold.codec import pack,unpack
from ..direct_queue.replay import usec
from .game import Game


MODES = ("mass","parallel","polls","bytes")


def play(tasks,dates,prior,anchor,keyed,lag,mode):
    pending = [[],[],[]]
    known,previous = {},[-1]*3
    remaining = 5
    steps,actions,received = [],[],[]
    poll_count = raw_bytes = tail = 0

    def transfer(i,j,final=False):
        actual = []
        for pos,seq in enumerate(pending[i]):
            if lag is not None and (final or dates[seq][4][i]+timedelta(seconds=lag)<=dates[j][0]):
                k,t = actions[seq][:2]
                actual.append((pos,bit(tasks[k][i][t])))
        message = pack(len(pending[i]),actual,True)
        for pos,z in reversed(unpack(len(pending[i]),message,True)):
            seq = pending[i].pop(pos)
            known[seq] = z
            received.append((j,seq,z))
        return len(message)

    def command(i,j,kind):
        raw = encode(previous[i],j,kind)
        check(decode(previous[i],raw)==(j,kind),"clock")
        previous[i] = j
        return len(raw)

    for j,(now,k,t,starts,ends) in enumerate(dates):
        def weight(seq):
            return 1+int(keyed and actions[seq][0]==k)
        def fixed(i):
            own = [s for s in known if actions[s][2]==i]
            return prior[i]+sum(weight(s)*known[s] for s in own),1+sum(weight(s) for s in own)
        inputs = []
        for i in IDS:
            double = sum(weight(s)==2 for s in pending[i])
            inputs.append((*fixed(i),len(pending[i])-double,double))
        game = Game(inputs,previous,j,mode,None if remaining else anchor)
        result,cap = game.begin()
        estimated = result[:2]
        alive,best = game.pending,game.initial
        cost = asked = 0
        while result[2] is not None:
            i = result[2]
            cost += command(i,j,POLL)+transfer(i,j)
            asked += 1
            u,v = fixed(i)
            alive = tuple(h for h in alive if h!=i)
            best = max(best,(u/v,-i))
            cap -= 1
            result = game.solve(alive,best,cap)
            check(result is not None,"local policy")
        i = result[3]
        remaining -= int(i!=anchor)
        check(remaining>=0,"budget")
        subscribe = remaining>0
        cost += command(i,j,REPORT if subscribe else PLAIN)
        if subscribe:
            pending[i].append(j)
        check(cost<=estimated[0] and asked<=estimated[1],"minimax")
        actions.append((k,t,i,usec(starts[i]-now),usec(ends[i]-starts[i])))
        steps.append((estimated[0],estimated[1],cost,asked))
        raw_bytes += cost
        poll_count += asked
    for i in IDS:
        if pending[i]:
            tail += 1+transfer(i,len(dates),True)
    frozen = dict(actions=root(actions),delivery=root(received),steps=root(steps))
    return frozen,dict(summary=steps,polls=poll_count,wire=raw_bytes+tail+33,drain=tail,
                       delivered=root(sorted(known.items())))
