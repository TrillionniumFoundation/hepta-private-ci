"""One local observer. No teacher names, hidden law, peer future or replay seed are provided."""
from array import array
from struct import Struct
from time import process_time_ns

from ..student_teacher_predictable import router as r

x,check = r.x,r.check
N,P,B = r.N,r.P,r.B
METHODS = r.METHODS
K = len(x.RATES)
M = len(METHODS)
ALPHABET = x.ALPHABET
FIX = x.FIX
WEIGHT = tuple(tuple(map(int,row)) for row in x.weights())
FWD,REV = b"F",b"R"
ENROLL,EVENT,READ,CLEAR,EXIT = b"G",b"E",b"D",b"X",b"Q"
YES,NO,NEED,DONE = b"y",b"n",b"m",b"d"
STEP = Struct("<cHB")
READY = Struct(f"<H{M}s{M}s")
STOPS = Struct(f"<{M}H")
BILL = Struct("<6Q")
FINAL = STOPS.size+8*M*N
ALL = tuple(range(P))
ZERO = (0,)*5


def dot(h,w):
    return h[0]*w[0]+h[1]*w[1]+h[2]*w[2]+h[3]*w[3]+h[4]*w[4]


def best(h,extra=ZERO):
    counts = tuple(v+j+k for v,j,k in zip(h,x.PRIOR,extra,strict=True))
    values = tuple(dot(counts,row) for row in WEIGHT)
    return values.index(max(values))


def neighbors(me,community,uniform,delivered):
    check(tuple(sorted(delivered))==ALL)
    hist = {i:r.restore(raw) for i,raw in delivered.items()}
    orders = (sorted(ALL,key=lambda i:(community[i],i)),list(uniform),
              sorted(ALL,key=lambda i:(dot(hist[i],WEIGHT[FIX]),i)))
    result = []
    for order in orders:
        index = order.index(me)
        for degree in r.DEGREES:
            size = degree+1
            start = index//size*size
            ids = set(order[start:start+size])-{me}
            check(len(ids)==degree)
            total = [0]*5
            # Sum in arrival order, with each sender counted once.
            for who,h in hist.items():
                if who in ids:
                    for j,v in enumerate(h):
                        total[j] += v
            check(sum(total)==degree*B)
            result.append(tuple(total))
    return tuple(result)


class Strategy:
    def __init__(self):
        self.h = [0]*5
        self.offset = 0
        self.sharing = None
        self.running = [0]*M
        self.first = [0]*M
        self.history = [array("q") for _ in range(M)]
        self.choice = list(range(K))+[FIX]*(M-K)

    def store(self,extra):
        check(self.offset==B and self.sharing is None and len(extra)==M-K-2)
        self.sharing = extra
        self.epoch()

    def epoch(self):
        check(self.sharing is not None)
        self.choice[K] = best(self.h)
        self.choice[K+2:] = [best(self.h,peer) for peer in self.sharing]

    def consume(self,index,code):
        check(self.offset+1==index<=N and code in ALPHABET)
        check(self.sharing is not None or index<=B)
        symbol = ALPHABET.index(code)
        for j,k in enumerate(self.choice):
            total = self.running[j]+WEIGHT[k][symbol]
            self.running[j] = total
            self.history[j].append(total)
            if not self.first[j] and total>x.TARGET:
                self.first[j] = index
        self.h[symbol] += 1
        self.offset = index
        if index<N:
            self.choice[K+1] = best(self.h)
            if index>B and index%B==0:
                self.epoch()

    def finish(self):
        check(self.offset==N)
        result = STOPS.pack(*self.first)+b"".join(row.tobytes() for row in self.history)
        check(len(result)==FINAL)
        return result


def exchange(me,links,raw,reverse):
    order = [i for i in ALL if i!=me]
    if reverse:
        order.reverse()
    check(set(order)==set(links))
    for who in order:
        links[who].send_bytes(raw)
    packets = {me:raw}
    for who in order:
        channel = links[who]
        check(channel.poll(60))
        packets[who] = channel.recv_bytes(6)
    return packets


class Member:
    def __init__(self,me,links):
        self.me,self.links = me,links
        self.last = -1
        self.cpu = [0,0]
        self.sent = [0,0]
        self.wipe()

    def wipe(self):
        self.pair = self.community = self.uniform = None
        self.may_share = False
        self.published = False
        self.direction = 0

    def ready(self):
        a,b = self.pair
        check(a.choice==b.choice and a.offset==b.offset)
        return READY.pack(a.offset+1,bytes(a.choice),bytes(b.choice))

    def handle(self,msg):
        try:
            return self.apply(msg)
        except (ArithmeticError,EOFError,OSError,ValueError):
            self.wipe()
            return NO

    def apply(self,msg):
        if msg==CLEAR:
            self.wipe()
            return YES
        if msg[:1]==ENROLL:
            check(self.pair is None and len(msg)==3+2*P and msg[1]==self.last+1 and msg[2] in (0,1))
            self.last = msg[1]
            self.may_share = bool(msg[2])
            self.community,self.uniform = msg[3:3+P],msg[3+P:]
            check(sorted(self.community)==[j//16 for j in ALL] and sorted(self.uniform)==list(ALL))
            self.pair = Strategy(),Strategy()
            return self.ready()
        check(self.pair is not None)
        if msg[:1]==EVENT:
            check(len(msg)==STEP.size)
            _,index,code = STEP.unpack(msg)
            for agent in self.pair:
                agent.consume(index,code)
            return NEED if index==B else DONE if index==N else self.ready()
        if msg in (FWD,REV):
            reverse = int(msg==REV)
            check(self.may_share and self.direction==reverse)
            strategy = self.pair[reverse]
            check(strategy.offset==B)
            start = process_time_ns()
            packet = x.codec.pack(r.MODEL,tuple(strategy.h),0)
            entries = exchange(self.me,self.links,packet,reverse)
            strategy.store(neighbors(self.me,self.community,self.uniform,entries))
            self.cpu[reverse] += process_time_ns()-start
            self.sent[reverse] += len(entries)-1
            self.direction += 1
            return self.ready() if reverse else YES
        check(msg==READ and not self.published)
        a,b = self.pair
        reply = a.finish()
        check(reply==b.finish())
        self.published = True
        return reply
