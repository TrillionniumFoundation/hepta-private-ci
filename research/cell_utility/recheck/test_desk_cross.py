import unittest
from .desk_cross import terms,route,choose,step,connect,STOP
from .desk_fit import episodes


class Circuit(unittest.TestCase):
    def test_link(self):
        log = [[((0,"order","item"),0),((1,"order","item"),1)],
               [((0,"item","other"),1),((1,"item","order"),0)]]
        wire,local,record = route(log)
        self.assertEqual(record["history"][0],0)
        self.assertEqual(wire,(0,1))
        bank = connect(local,{})
        self.assertEqual(step((1,"item","order"),wire,bank),0)
        self.assertEqual(step((0,"item","order"),wire,bank),1)

    def test_split(self):
        self.assertEqual([len(list(episodes(p))) for p in ("train","length","novel")],[768,576,576])

    def test_conflict(self):
        key = "w/one"
        a,b = {key:{0}},{key:{1}}
        self.assertEqual(connect(a,b),{})
        self.assertEqual(connect(a,a,mode="joint"),{key:0})
        self.assertEqual(connect(a,{},mode="joint"),{})
        self.assertEqual(connect(a,b,perm=(1,0,2,3)),{key:0})
        self.assertEqual(choose(terms("one two"),{key:0,"w/two":1}),STOP)
        self.assertEqual(choose({},{}),STOP)

    def test_boundaries(self):
        v = terms("ORDER my 订单")
        self.assertEqual(v["w/order"],4)
        self.assertEqual(v["h/单"],1)
        self.assertEqual(v["2/订单"],2)
        self.assertNotIn("2/rm",v)
        self.assertEqual(route([])[0],(0,0))
