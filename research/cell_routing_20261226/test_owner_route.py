import unittest
from itertools import combinations

from byte_cell import contexts,events,merge,remove,train
from byte_mix import Head,allowed
from owner_route import Deployment,packet


class Assignment(unittest.TestCase):
    def setUp(self):
        self.c=[train([w,"hello"]) for w in ("green","blue","é界","ماء")]
        self.table=merge(self.c)
        self.model=Deployment(self.table)

    def test_all_legal_symbols_one_failure(self):
        ref=Head(self.table)
        count=0
        for word in ("hello","blue room","é界","ماء","世",""):
            for keys,_ in events(word):
                valid=allowed(keys[-1])
                want=[ref.values(keys,valid,y) for y in sorted(valid)]
                for offline in ((),(0,),(1,),(2,),(3,)):
                    answer=self.model.read(keys,offline)
                    if answer is None:
                        local=self.model.short
                    else:
                        slot,local,query,response=answer
                        self.assertNotIn(slot,offline)
                        self.assertGreater(response,query)
                        count+=1
                    self.assertEqual(want,[local.values(keys,valid,y) for y in sorted(valid)])
        self.assertGreater(count,0)

    def test_missing_replicas_wrong_version_and_wrong_path(self):
        keys=contexts(b"hello")
        pair=self.model.routes[b"lo"]
        a,b=pair
        with self.assertRaisesRegex(ValueError,"no replica"):
            self.model.read(keys,pair)
        self.assertEqual(self.model.read(keys,(a,))[0],b)
        req=packet(self.model.version,b"hello")
        payload=self.model.servers[a].get(req)
        with self.assertRaisesRegex(ValueError,"wrong reply"):
            self.model.accept(keys,b,payload)
        with self.assertRaisesRegex(ValueError,"wrong reply"):
            self.model.accept(contexts(b"yellow"),a,payload)
        with self.assertRaisesRegex(ValueError,"wrong reply"):
            self.model.accept(contexts(b"xello"),a,payload)
        with self.assertRaises(ValueError):
            self.model.accept(keys,a,payload[:-1])
        new=Deployment(remove(self.table,self.c[0]))
        with self.assertRaisesRegex(ValueError,"current route"):
            new.servers[a].get(req)

    def test_reordering_empty_and_retraction(self):
        self.assertEqual(Deployment(merge(self.c[::-1])).version,self.model.version)
        self.assertIsNone(Deployment({}).read(contexts(b"xx")))
        for count in range(5):
            for subset in combinations(range(4),count):
                x=self.table
                for j in subset:
                    x=remove(x,self.c[j])
                y=merge([t for j,t in enumerate(self.c) if j not in subset])
                self.assertEqual(Deployment(x).version,Deployment(y).version)

    def test_snapshot_does_not_borrow_training_counters(self):
        orig=self.model.short.table[b""][-1]
        self.table[b""][-1]=0
        self.assertEqual(self.model.short.table[b""][-1],orig)
        with self.assertRaises(ValueError):
            Deployment(self.table)


if __name__=="__main__":
    unittest.main()
