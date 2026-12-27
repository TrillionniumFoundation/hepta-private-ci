"""One healthy binary-tree reduction of counts and sender-size squares."""
from struct import Struct
from ..direct_repeated.study import check
from ..direct_cancel_graph.edges import CELLS,PERIODS,merge,packet,parse,STAMPS
from ..direct_cancel_outside.tree import Network
from ..direct_cancel_prior_clock8.schedule import PRIMARY


EXTRA = Struct(">HH")
ACTIVE = PERIODS[:2]


def lifted(table):
    sizes = tuple(sum(table[p]) for p in ACTIVE)
    check(max(sizes)<=PRIMARY,"quota")
    return table,tuple(x*x for x in sizes)


def join(rows):
    return (merge([v[0] for v in rows]),
            tuple(sum(v[1][j] for v in rows) for j in (0,1)))


def send(row,stamp):
    counts,squares = row
    request = STAMPS.pack(stamp)
    body = packet("period",0,{"period":counts})
    check(max(squares)<=8*PRIMARY**2,"sum")
    response = request+body+EXTRA.pack(*squares)
    check(len(response)==42,"length")
    echo = STAMPS.unpack(response[:4])[0]
    decoded = parse("period",0,response[4:-4]),EXTRA.unpack(response[-4:])
    check(echo==stamp and decoded==row,"echo")
    receipt = STAMPS.pack(echo)
    return decoded,len(request)+len(response)+len(receipt)


class Plus(Network):
    def __init__(self):
        super().__init__("tree",8,"ok","partial")
        self.lifted = [join([]) for c in CELLS]
        self.extra_wire = 0

    def exchange(self,epoch,own):
        # Exercise both the original and extended alternative on the same snapshots.
        super().apply(epoch,own)
        local = list(map(lifted,own))
        last = [join([]) for c in CELLS]
        outside = [join([]) for c in CELLS]
        start = self.extra_wire
        for i in reversed(CELLS[1:]):
            row = join([local[i]]+[last[k] for k in self.children[i]])
            last[i],n = send(row,16*epoch+i)
            self.extra_wire += n
        for c in CELLS:
            kids = self.children[c]
            self.lifted[c] = join([outside[c]]+[last[i] for i in kids])
            for i in kids:
                row = join([outside[c],local[c]]+[last[j] for j in kids if j!=i])
                outside[i],n = send(row,16*epoch+8+i)
                self.extra_wire += n
            check(self.lifted[c]==join(local[:c]+local[c+1:]),"aggregate")
            check(self.remote[c]==self.lifted[c][0],"unchanged counts")
        check(self.extra_wire-start==700,"wire")
