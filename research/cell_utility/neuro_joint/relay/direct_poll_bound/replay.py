from prefix import root
from ..direct_repeated.study import check,IDS
from ..direct_tick_skip.code import encode,decode,POLL,REPORT,PLAIN
from ..direct_needed_bits.certificate import forced
from ..direct_tick_fold.codec import pack,unpack


def replay(flow,path):
    available = {}
    pending = [[],[],[]]
    previous = [-1]*3
    log = []
    def send(i,j,kind):
        packet = encode(previous[i],j,kind)
        check(decode(previous[i],packet)==(j,kind),"command replay")
        previous[i] = j
        log.append(packet.hex())
    def collect(i,j):
        items = [(h,flow.byseq[s][1]) for h,s in enumerate(pending[i])
                 if s in flow.byseq and flow.byseq[s][0]<=j]
        raw = pack(len(pending[i]),items,True)
        log.append(raw.hex())
        for pos,z in reversed(unpack(len(pending[i]),raw,True)):
            seq = pending[i].pop(pos)
            check(seq not in available,"new")
            available[seq] = z
    check(len(path)==flow.n,"steps")
    for j,mask in enumerate(path):
        check(0<=mask<8,"mask")
        for i in IDS:
            if mask>>i&1:
                check(pending[i],"nonempty")
                send(i,j,POLL)
                collect(i,j)
        unseen = [s for i in IDS if not mask>>i&1 for s in pending[i]]
        source = list(available)+unseen
        items = [(s,flow.actions[s][2],flow.weight(j,s)) for s in source]
        actual = forced(flow.prior,items,available,flow.left[j],flow.anchor)
        if actual is None:
            return None
        check(actual==flow.actions[j][2],"unchanged assignment")
        send(actual,j,REPORT if flow.send[j] else PLAIN)
        if flow.send[j]:
            pending[actual].append(j)
    for i in IDS:
        if pending[i]:
            log.append("fa")
            collect(i,flow.n)
    check(set(available)==set(flow.byseq),"same terminal returns")
    return sum(v.bit_count() for v in path),33+sum(len(frame)//2 for frame in log),root(log)
