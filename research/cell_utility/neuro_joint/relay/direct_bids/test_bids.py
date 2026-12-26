from unittest import TestCase
from unittest.mock import patch

import numpy as np

from ..direct_history.wire import RAW,encode,stats
from ..direct_lexical.wire import attach,encode as lexical
from ..direct_schur.exact import P
from ..direct_shards.wire import COUNT,frame
from ..direct_stream.test_stream import synthetic
from .bids import (BASE,FIXED,LOW,MAXIMUM,MODES,RESERVE,RESPONSE,Offer,account,confirm,
                   eligible,open_bid,read)
from .replay import panel


def message(node,seq):
    raw = encode(stats(np.ones((2,P)),np.zeros(2)),2,node,seq)[0]
    return attach(raw,lexical(np.zeros(256),4),node,seq,4)


class Bids(TestCase):
    def test_roundtrip(self):
        packet = message(1,2)
        for mode in MODES:
            raw = open_bid(mode,1,2,1000,len(packet),packet)
            got = read(mode,1,2,raw)
            self.assertEqual(got.credit,1000)
            self.assertFalse(got.denied)
            if mode=="separate":
                self.assertEqual(got.later,len(packet))
            else:
                self.assertEqual(got.summary,packet)
                self.assertEqual(len(raw)-len(packet),4 if mode.startswith("attached") else 0)
            for bad in (raw[:-1],raw+b"a"):
                with self.assertRaises(ValueError):
                    read(mode,1,2,bad)
            with self.assertRaises(ValueError):
                read(mode,1,1,raw)

    def test_frontier(self):
        self.assertEqual(MAXIMUM,508)
        self.assertEqual(LOW,23)
        record = frame(RAW,1,2,COUNT.pack(2)+bytes(340+144),bits=4,seq=1)
        for mode,r in RESERVE.items():
            raw = open_bid(mode,1,1,BASE,MAXIMUM,record)
            offer = read(mode,1,1,raw)
            self.assertLessEqual(offer.opening+RESPONSE,BASE+r)
            self.assertEqual(offer.denied,mode.endswith("_low"))
            info = account(mode,0,[offer]*7)
            self.assertFalse(info["take"])
            self.assertGreater(info["draw"],0)
            self.assertLessEqual(info["draw"],7*r)
            confirm(info,1)
            if not offer.denied:
                self.assertEqual(info["draw"],7*r)
        self.assertFalse(eligible("replaced_low",505,508))
        self.assertTrue(eligible("replaced_low",506,508))

    def test_funds(self):
        mode = "replaced"
        packet = message(1,2)
        offer = read(mode,1,2,open_bid(mode,1,2,100,len(packet),packet))
        threshold = 7*(offer.opening-100)+sum(FIXED.values())
        self.assertTrue(account(mode,threshold,[offer]*7)["take"])
        rejected = account(mode,threshold-1,[offer]*7)
        self.assertFalse(rejected["take"])
        self.assertEqual(rejected["draw"],0)
        too_large = Offer(24,MAXIMUM+1,0,False,b"")
        with self.assertRaises(ValueError):
            account(mode,10**7,[too_large]*7)

    def test_actions(self):
        waves = synthetic()
        data = [waves[1],waves[3],waves[1],waves[0]]
        outputs,_ = panel(data)
        self.assertTrue(all(c["ledger"][0]["take"] for c in outputs["replaced"]))
        with patch(__package__+".replay.prices",return_value=([24]*8,[0]*8)):
            # The fully admitted reference requires natural credits. Test forced retirement
            # separately by substituting tiny credits only for the local bid calculation.
            with self.assertRaises(ValueError):
                panel(data)

    def test_delayed(self):
        from .replay import settlement
        def delay(mode,root,seq,rows,seen,credits,before):
            adjusted = list(credits)
            if seq==1:
                adjusted[(root+1)%8] = 24
            return settlement(mode,root,seq,rows,seen,adjusted,before)
        waves = synthetic()
        with patch(__package__+".replay.settlement",side_effect=delay):
            outputs,_ = panel([waves[1],waves[3]]*2)
        for case in outputs["replaced_low"]:
            first,second,*_ = case["ledger"]
            self.assertEqual(first["partial"],1)
            self.assertGreater(first["pending"],0)
            self.assertFalse(first["draw"] or first["take"])
            self.assertTrue(second["take"])
            self.assertEqual(second["pending"],0)

    def test_retire(self):
        from .replay import settlement
        def tiny(mode,root,seq,rows,seen,credits,before):
            return settlement(mode,root,seq,rows,seen,[24]*8,before)
        waves = synthetic()
        with patch(__package__+".replay.settlement",side_effect=tiny):
            outputs,_ = panel([waves[1]]*4)
        for mode in MODES:
            for row in outputs[mode]:
                first,*later = row["ledger"]
                self.assertGreater(first["draw"],0)
                self.assertTrue(all(v["suffix"] and not v["credit"] and not v["charged"] for v in later))
