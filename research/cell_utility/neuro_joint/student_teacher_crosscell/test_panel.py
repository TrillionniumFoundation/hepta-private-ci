import unittest

import numpy as np

from . import act,judge,score

source=act.gen
policy=act.policy
Record=source.Record


class Panel(unittest.TestCase):
    def setUp(self):
        self.library=(Record("item0","earth","cedar",True),Record("item1","earth","birch",False),
                      Record("item2","sky","cedar",True),Record("item3","sky","pine",False),
                      Record("item4","sky","birch",False))
        self.equipment=(Record("gear0","lathe","amber",True),Record("gear1","drill","amber",False),
                        Record("gear2","drill","cobalt",True),Record("gear3","lathe","cobalt",False))

    def test_reader(self):
        case=source.Case(self.library,"review all earth except item1",2,False)
        reader=source.Reader(case,case.text)
        with self.assertRaises(Exception):
            reader.detail(0)
        reader.roster()
        with self.assertRaises(Exception):
            reader.detail(1)
        for i in range(3):
            self.assertEqual(reader.detail(i),self.library[i])
        with self.assertRaises(Exception):
            reader.detail(3)

    def test_hidden_suffix(self):
        text="review all earth or cedar"
        one=source.Case(self.library,text,1,False)
        other=source.Case(self.library[:-1]+(Record("item4","earth","cedar",True),),text,1,False)
        views=[policy.observe(source.Reader(q,text),text) for q in (one,other)]
        self.assertTrue(np.array_equal(views[0][0],views[1][0]))
        self.assertEqual(views[0][1:],views[1][1:])
        self.assertNotEqual(judge.outcomes(one),judge.outcomes(other))

    def test_upper(self):
        for records,promote,words in [
                (self.library,False,["review one earth at cedar","review all earth or cedar",
                    "review all sky except item2","return all loans","cancel both holds",
                    "review all loans except item1 item3 item4","cancel all sky except item4",
                    "review one sky or pine"]),
                (self.equipment,True,["review booking gear3","review both bookings gear1 gear3",
                    "review drill at cobalt","review all lathe","review all at amber",
                    "review one drill","cancel all drill","return all at cobalt"])]:
            for i,sentence in enumerate(words):
                case=source.Case(records,sentence,i,promote)
                support=judge.outcomes(case)
                winners=[]
                for text in case.requests():
                    _,_,action=policy.observe(source.Reader(case,text),text)
                    self.assertEqual(action in support,any(k!=7 for k in support))
                    winners.append(action)
                self.assertEqual(winners[0],winners[1])

    def test_controls(self):
        hits=np.zeros((16,len(act.METHODS)),bool)
        for j in range(3):
            hits[:,act.METHODS.index(f"phase{j}/routed")]=True
        for stats in score.compare(hits).values():
            self.assertEqual(stats["gap"],1.)
            self.assertEqual(stats["wins"],16)
