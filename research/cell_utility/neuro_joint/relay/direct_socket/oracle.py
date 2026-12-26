"""Separate in-memory arbitrary-integer trajectory, with a transcript per simulated endpoint."""
from dataclasses import dataclass

import numpy as np

from ..direct_line.dyadic import U,prepare
from ..direct_line.solver import accumulate,decide,initial,quadratic
from ..direct_line.wire import Ledger,vector,wire_plan
from ..direct_pcg.certificate import M
from ..model import check
from .wire import ACK,ORDER,TERMINAL,Transcript,plan


class Witness(Ledger):
    def __init__(self,cap):
        super().__init__(wire_plan(8,8,True,cap))
        self.links = [Transcript(k) for k in range(1,8)]

    def transfer(self,op,node,raw,seq=0):
        body = super().transfer(op,node,raw,seq)
        self.links[node-1].mark(op,seq,body)
        return body


@dataclass
class Expected:
    state: bytes
    links: list
    paid: dict
    count: int


def reference(rows,cap,model,expected):
    count,base = plan(cap)
    link = Witness(cap)
    encoded = [prepare(a,y) for a,y in rows]
    local,d = initial(rows,link,8,True)
    installed = [local[0]]
    decisions = bytearray()
    for i in range(1,count+1):
        center,_,_,residuals = accumulate(encoded,local,link,8,i)
        raw = vector(-np.asarray([x/M for x in center])/d,8)
        directions,losses,_,exact,alpha = quadratic(encoded,local,link,residuals,raw,8,i)
        take,actual,_ = decide(encoded,local,link,directions,losses,alpha,i)
        check([float(alpha),take,exact/U,actual/U]==expected["steps"][i-1][:4],"locked trajectory")
        installed.append(local[0])
        decisions.append(take)
    bill = link.receipt(count)
    check(len(expected["steps"])==count and bill["spent"]==base==expected["spent"] and
          bill["costs"]==expected["costs"] and installed[-1].tobytes()==model.tobytes(),"old solver")
    state = bytes(decisions)+np.stack(installed).astype("<f4").tobytes()
    for peer in link.links:
        peer.mark(ACK,count,bytes([decisions[-1]]))
    paid = {str(k):sum(t.cost[k] for t in link.links) for k in ORDER}
    check(sum(paid.values())==base+TERMINAL<=cap,"paid reference")
    return Expected(state,[peer.export() for peer in link.links],paid,count)
