from unittest import TestCase

import numpy as np

from ..direct_observe.test_measures import transcript
from ..direct_registry.catalog import choose,masks,results
from .path import select_paths
from .run import compare,paths,replay,table


class TableTests(TestCase):
    def test_masking_and_ties(self):
        ep = transcript(0,0)
        items = [("a",ep)]
        params = np.zeros((15,65),np.int64)
        self.assertEqual(replay("airline",items,params),[(None,{0:None,4:None})])
        params[4,64] = 1
        params[0,7] = 2
        self.assertEqual(replay("airline",items,params),[(None,{0:4,4:0})])
        ep["messages"][0]["content"] = "hidden status"
        ep["messages"][1]["tool_calls"][0]["arguments"] = "ignored"
        ep["reward_info"]["reward"] = 0
        self.assertEqual(replay("airline",items,params),[(None,{0:4,4:0})])

    def test_scores(self):
        ep = transcript(1,0)
        bits = masks(["book_reservation","calculate","cancel_reservation","get_flight_status"])
        params = np.zeros((15,65),np.int64)
        params[4,64] = 1
        params[0,7] = 2
        hist,values,d,_,_ = table("airline",[("a",ep)],params,bits)
        info = select_paths([(values,d)]*3)
        order = choose(hist,values,4)
        static = results(hist,values,d,order,4)
        seen = compare(values,d,paths(info,order),2,static)
        self.assertEqual(info["rows"]["path"][0],8)
        self.assertEqual(info["correct"]["mean"],1)
        self.assertEqual(seen["records"]["correct"]["mean"]["charged"],0)
        self.assertEqual(seen["records"]["official"]["mean"]["charged"],.75)
        self.assertEqual(seen["records"]["uniform"]["mean"]["charged"],.375)
