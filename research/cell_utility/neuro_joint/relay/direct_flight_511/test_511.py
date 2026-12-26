from unittest import TestCase
from .register import prices, candidates, register, CAPS, LOCAL
from .study import assess


def blank():
    return ({t: [{} for _ in range(8)] for t in range(1,145) if t % 12}, [[] for _ in range(8)])


def tight():
    frames, notices = blank()
    for i in range(8):
        frames[i+1][i][i] = 1
        if i:
            notices[i].append((40+i, i-1, 1 << 24))
    return frames, notices, {8*(40+i)+i: True for i in range(1,8)}


class Bound(TestCase):
    def test_tight(self):
        frames, notices, actual = tight()
        for mode in ("both", "remote"):
            point = assess(frames, notices, actual, mode, True)
            self.assertEqual((point["up"],point["down"],point["hidden"]),(42,294,0))
            self.assertEqual(point["fees"],{"context":84,"absolute":84})
            self.assertEqual(point["route"]["wire"],[91,78,35,30])
            for data in point["details"].values():
                self.assertEqual(data["background"],511)
                for when in ("instant","close"):
                    rows = data["funding"][when]
                    self.assertEqual(rows[CAPS.index(510)][19],1)
                    self.assertEqual(rows[CAPS.index(511)][16],-511)
                    self.assertEqual(rows[CAPS.index(511)][7],7)
                    self.assertEqual(rows[CAPS.index(20000)][8],7 if when == "instant" else 2)
        frames[9][0][8] = 1
        uncapped = assess(frames, notices, actual, "free", False)
        self.assertEqual(uncapped["details"]["absolute"]["background"],553)
        self.assertEqual(assess(frames,notices,actual,"both",False)["details"]["absolute"]["background"],511)

    def test_empty_and_boundary(self):
        f,n = blank()
        point = assess(f,n,{},"remote",True)
        self.assertEqual(point["details"]["context"]["background"],35)
        f[11][3][15] = 7
        self.assertEqual(candidates([(43,15,9),(44,15,9),(47,15,7),(48,15,9)],prices(f)),[(44,15,9)])
        f[13][3].update({17:1, 16:2})
        r,_,_,_ = register(f,n,"both")
        self.assertEqual(r[13][3],{})
        f[11][3].clear()
        self.assertEqual(register(f,n,"both")[0][13][3],{16:2})

    def test_hidden_and_ties(self):
        f,n = blank()
        f[1][1][20] = 30
        f[1][2][20] = 30
        f[2][3][20] = 30
        f[3][3][23] = 1
        n[4] = [(12,20,80)]
        n[3] = [(13,24 | LOCAL,1 << 24)]
        v = assess(f,n,{100:True},"both",False)
        self.assertEqual((v["hidden"],v["backups"],v["public"],v["tied"]),(1,[14],[6],1))
        self.assertEqual(v["senders"][3],1)
        self.assertEqual(v["route"]["owners"],[1])
        self.assertEqual(v["fees"]["absolute"],35+7+6+4)

    def test_scope(self):
        f,n = blank()
        f[1][0][0], f[13][1][1] = 10,20
        n[4] = [(8,0,25),(56,1,25)]
        first = register(f,n,"both")[1][4]
        self.assertEqual(first,[(8,0,25)])
        f[1][0].clear()
        self.assertEqual(candidates(first,prices(f)),[])
        self.assertEqual(register(f,n,"both")[1][4],[(56,1,25)])
        n[4][0] = (8,0 | LOCAL,25)
        self.assertEqual(register(f,n,"both")[1][4],[n[4][0]])
        self.assertEqual(register(f,n,"remote")[1][4],[(56,1,25)])
        self.assertEqual(register(f,n,"remote")[3][4],[1,1,0,1,0,0,1])
