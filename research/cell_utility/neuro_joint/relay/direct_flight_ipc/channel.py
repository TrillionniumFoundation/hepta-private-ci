"""Pre-agreed dedicated stream. Counts application writes and bytes by direction."""
from struct import Struct
from ..direct_flight.simulator import check
from ..direct_flight_socket.protocol import Link
from ..direct_flight_carry.codec import BASE, SUPPORT, encode, receive
from ..direct_flight_fused.channel import Ledger, terminal
from ..direct_flight_mux.code import END
from ..direct_flight_evidence.evidence import WORD, BIT, ITEM
from ..direct_flight_short.codec import encode as pack, decode as unpack, LIMIT

LEVEL = BASE+5
MARK = LEVEL*256
check(MARK+8*576 == 65536, "event range")
PHASES = ("open","support","finish","audit","close","buyer","seller","buyer_result","seller_result")
PAIR = Struct("!HI")


def label(event):
    check(0 <= event < 4608, "event")
    return MARK+event


def next_item(read, seq):
    start = read(1)
    if start[0] < LEVEL:
        return start, None
    key = WORD.unpack(start+read(1))[0]-MARK
    check(key//32 == seq-1, "stale command")
    return start, key


def after(read, start):
    def prefix(n):
        nonlocal start
        if start:
            check(n == 1, "first octet")
            s, start = start, None
            return s
        return read(n)
    return prefix


def disclosure(read, mode, directory):
    lead = read(1)
    header, h = divmod(lead[0],4)
    a, b = divmod(header,13)
    check(a < 4, "notice header")
    if h == 3:
        raw = read(2)
        h = WORD.unpack(raw)[0]
        check(3 <= h <= LIMIT, "extended count")
        lead += raw
    d = 16 if mode == "absolute" else directory.bits
    tail = read((b*(19+8*(a+1))+h*(d+8*(a+1))+7)//8)
    return unpack(3,mode,lead+tail,directory)


class Lane(Link):
    def __init__(self, stream, local, remote):
        super().__init__(stream,local,remote,{})
        self.phase = "open"
        self.count = {s:[0,0] for s in PHASES}
        self.price = 0
        self.ledger = Ledger(local == 0,144)

    def send(self, raw):
        super().send(raw)
        self.count[self.phase][0] += len(raw)
        self.count[self.phase][1] += 1

    def write(self, phase, raw):
        self.phase = phase
        self.send(raw)

    def announce(self, seq, mask, bids):
        body = encode(seq, mask, bids)
        self.ledger.propose(seq)
        self.write("support",body)
        self.price += len(body)-len(SUPPORT.encode(seq,mask))

    def install(self, seq, head):
        value, bids, _ = receive(seq,after(self.read,head))
        self.ledger.accept(seq)
        return value, bids

    def finish(self, interrupt=False):
        if self.local:
            self.ledger.require(self.ledger.summary() == [144,144,144,0,0])
            if interrupt:
                self.stream.close()
                raise EOFError("experimental final receipt omitted")
            self.write("finish",END)
        else:
            self.ledger.require(self.read(2) == END)
            self.ledger.finish(terminal(144))
        self.ledger.require(self.ledger.summary() == [144,144,144,0,0])

    def request(self, e, k, v):
        self.write("buyer", ITEM.pack(label(e),k,v))

    def invite(self, e, k, v):
        self.write("seller", ITEM.pack(label(e),k,v))
        return self.answer("seller",e,(0,1))

    def decision(self, e, winner):
        self.tell("buyer",e,winner)

    def tell(self, phase, e, code):
        self.write(phase,BIT.pack(label(e),code))
        check(self.read(2) == WORD.pack(label(e)), "missing command receipt")

    def answer(self, phase, e, legal):
        word, code = BIT.unpack(self.read(3))
        check(word == label(e) and code in legal, "response")
        self.write(phase,WORD.pack(word))
        return code

    def disclose(self, mode, directory, notices, hidden):
        query = WORD.pack(3)
        if self.local:
            check(self.read(2) == query, "combined inquiry")
            self.write("audit",pack(3,mode,notices,hidden,directory))
            check(self.read(2) == query, "combined receipt")
        else:
            self.write("audit",query)
            fields = disclosure(self.read,mode,directory)
            self.write("audit",query)
            return fields

    def close(self, context):
        self.phase = "close"
        if self.local:
            self.consume(6,context)
        else:
            self.publish(6,context)
        self.stream.close()
        check(self.stats["sent"] == sum(n for n,_ in self.count.values()), "send ledger")
        return dict(phases=self.count,price=self.price,received=self.stats["received"],
                    confirmations=self.ledger.summary())
