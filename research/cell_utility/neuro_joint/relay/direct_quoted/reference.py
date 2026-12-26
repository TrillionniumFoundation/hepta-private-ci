"""Recover every transcript from an arbitrary-precision oracle and the declared four-byte field."""
from hashlib import sha256
from struct import Struct

from ..direct_bids.bids import PRIMARY,Offer,account
from ..direct_bids.replay import prices
from ..direct_process.protocol import BILL
from ..direct_process.reference import replay
from ..direct_shrink.schedule import roster
from ..model import check


CHECK = Struct("<10I")


def expected(waves,prior=None,ledger=None):
    original = replay(waves,prior)
    costs = [prices(items)[0] for items in waves]
    results = []
    for root,panel in enumerate(original):
        before = 0
        examples = []
        for i,record in enumerate(panel):
            fresh = [costs[i][k] for k in roster(root)[1:]]
            lengths = [BILL.unpack(link)[0] for link in record.links]
            offers = [Offer(c,n,0,False,b"") for c,n in zip(fresh,lengths,strict=True)]
            info = account(PRIMARY,before,offers)
            check(info["take"] and info["credit"]==record.ledger[0],"fully active local reference")
            if ledger is not None:
                saved = ledger[root]["ledger"][i]
                check(not saved["pending"] and not saved["suffix"] and
                      all(saved[k]==v for k,v in info.items()),"local budget reference")
            before = info["balance"]
            examples.append((record,info,fresh))
        results.append(examples)
    return results


def digest(proofs):
    h = sha256()
    for record,bill,credits in proofs:
        h.update(record.digest())
        h.update(CHECK.pack(*credits,bill["charged"],bill["balance"],bill["exposure"]))
    return h.hexdigest()
