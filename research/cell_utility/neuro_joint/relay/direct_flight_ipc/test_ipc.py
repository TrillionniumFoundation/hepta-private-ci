from io import BytesIO
from unittest import TestCase

from ..direct_flight_fused.channel import Ledger
from ..direct_flight_evidence.evidence import WORD
from .channel import label,next_item,END
from .workers import launch
from .market import Work,Local,NONE,DENIED
from .ledger import summarize


def blank():
    return [Work(1 << 3*i, [({},)*4]*144, {}, {}, {}) for i in range(8)]


def put(work, j, buyer, slot, success=True):
    work[buyer].direct[j//4+1] = [(j,slot,1 << 24,1 << 24)]
    work[buyer].outcomes[8*j+buyer] = success


def tight():
    work = blank()
    for i in range(8):
        work[i].proposals[i+1] = {i:1}
        if i:
            put(work,40+i,i,i-1)
    return work


class IPC(TestCase):
    def test_full_range(self):
        for i in range(4608):
            read = BytesIO(WORD.pack(label(i))).read
            self.assertEqual(next_item(read,i//32+1)[1],i)
        with self.assertRaises(ValueError):
            next_item(BytesIO(WORD.pack(label(4607))).read,143)
        ledger = Ledger(True,144,144,144,143)
        with self.assertRaises(ValueError):
            ledger.finish(b"")
        self.assertEqual(ledger.summary(),[144,144,143,1,1])
        self.assertEqual(END,WORD.pack(label(4607)))
        self.assertEqual(next_item(BytesIO(WORD.pack(label(4607))).read,144)[1],4607)

    def test_threshold(self):
        for tag in ("absolute","joint","incremental","deny","support"):
            work = tight()
            if tag == "deny":
                for item in work:
                    item.outcomes.clear()
            reports,_ = launch(work,tag,False)
            scope = summarize(reports,tag)
            if tag == "support":
                self.assertEqual((scope["wire"],scope["writes"]),(5110,2079))
                continue
            self.assertEqual(scope["prices"],[42,294])
            self.assertEqual(scope["background"],511)
            if tag == "deny":
                self.assertEqual((scope["owners"],scope["tools"],scope["net"]),([DENIED]*7,0,-511))
            else:
                self.assertEqual(scope["owners"],list(range(7)))
                self.assertEqual(scope["sales"],7)

    def test_seller(self):
        work = blank()
        work[1].proposals[1] = {0:30}
        work[2].proposals[1] = {0:30}
        put(work,8,7,0)
        work[1].enabled = False
        rows,_ = launch(work,"joint",True)
        self.assertEqual(summarize(rows,"joint")["owners"],[2])
        work[2].enabled = False
        rows,_ = launch(work,"joint",True)
        result = summarize(rows,"joint")
        self.assertEqual((result["owners"],result["sales"],result["tools"]),([NONE],0,1))
        work[2].enabled = work[1].enabled = True
        work[7].outcomes[71] = False
        rows,_ = launch(work,"joint",False)
        result = summarize(rows,"joint")
        self.assertEqual((result["owners"],result["sales"],result["tools"]),([1],0,1))

    def test_reprice_and_final(self):
        work = blank()
        peer = Local(3,work[3],"free")
        peer.install(142,{0:30},{})
        self.assertTrue(peer.valid(4607,0,30))
        self.assertFalse(peer.valid(4607,0,25))
        peer.install(143,{0:25},{})
        self.assertTrue(peer.valid(4607,0,25))
        work[3].proposals = {142:{0:40_000_000},143:{0:25}}
        put(work,575,7,0)
        rows,_ = launch(work,"unlimited",False)
        self.assertEqual(summarize(rows,"unlimited")["owners"],[3])
        rows,_ = launch(work,"joint",False)
        self.assertEqual(summarize(rows,"joint")["owners"],[])

    def test_final_cut(self):
        work = tight()
        work[1].interrupt = True
        with self.assertRaises((EOFError,OSError)):
            launch(work,"joint",False)

    def test_hidden_order(self):
        work = blank()
        work[0].proposals[1] = {8:4,7:3}
        work[1].proposals[2] = {8:5,7:6}
        peer = Local(1,work[1],"free")
        peer.prepare(1)
        peer.install(1,{},work[0].proposals[1])
        peer.prepare(2)
        self.assertEqual(peer.hidden,[(2,7,6),(2,8,5)])
        rows,_ = launch(work,"unlimited",False)
        self.assertEqual(summarize(rows,"unlimited")["prices"],[0,84])
