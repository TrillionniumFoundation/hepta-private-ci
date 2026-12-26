"""One-way disclosure phases and incremental byte accounting for a trusted replay client."""
from struct import Struct

import numpy as np

from ..direct_line.wire import wire_plan
from ..direct_rows.measure import measure
from ..direct_shards.wire import N
from ..direct_socket.wire import TERMINAL
from ..model import check


ASK,ANSWER,FEED = range(85,88)
CONFIG = Struct("<BB")
ROUND = wire_plan(8,8,False,0)["step"]
SCHEDULE = 8
WAVES = 4


def start():
    beta = np.zeros(N,"<f4")
    beta[0] = .5
    return beta


def allocate(before,credit):
    check(before>=0 and credit>=0 and before+credit>=SCHEDULE,"funds")
    available = before+credit-SCHEDULE
    count = max(0,(available-TERMINAL)//ROUND)
    check(0<=count<=255,"schedule byte")
    spent = SCHEDULE+ROUND*count+(TERMINAL if count else 0)
    balance = before+credit-spent
    check(0<=balance<ROUND+TERMINAL,"remaining funds")
    return dict(before=before,credit=credit,count=count,spent=spent,balance=balance)


def schedule(before,blocks):
    check(len(blocks)==8,"all owners")
    # Only the new remote rows generate hypothetical comparison bytes.
    sizes = []
    for node,(x,y,_) in enumerate(blocks[1:],1):
        _,info,_ = measure(node,x,y)
        sizes.append(min(info["lengths"].values()))
    return allocate(before,sum(sizes))


def feedback(y,count):
    check(0<=count<=255 and 0<len(y)<=512 and np.isin(y,(0,1)).all(),"feedback")
    return bytes([count])+np.packbits(y.astype("u1"),bitorder="little").tobytes()


def restore(payload,n):
    check(0<n<=512 and len(payload)==1+(n+7)//8,"labels")
    y = np.unpackbits(np.frombuffer(payload,"u1",offset=1),bitorder="little")
    check(not y[n:].any(),"padding")
    return payload[0],y[:n].astype(float)
