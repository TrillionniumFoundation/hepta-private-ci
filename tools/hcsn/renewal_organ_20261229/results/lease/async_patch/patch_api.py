"""Payload-only checkpoint operations. The owner associates metadata outside this code."""
from patch_hia import build
from async_native import coordinates
from async_bound import need

def pack(values):
    raw=bytearray((len(values)+3)//4)
    for i,q in enumerate(values):
        need(type(q)==int and 0<=q<4,'bad register')
        raw[i//4]|=q<<(2*(i%4))
    return bytes(raw)
def unpack(data,n):
    need(len(data)==(n+3)//4 and n>=0,'bad payload size')
    if n%4:need(data[-1]>>(2*(n%4))==0,'bad padding')
    return [(data[i//4]>>(2*(i%4)))&3 for i in range(n)]

class Port:
    """No external stimulus arguments. Always pass the current post-transition state."""
    def __init__(self,tmp):
        self.step,u=build(tmp,'patchstep')
        self.undo,v=build(tmp,'patchundo')
        self.tri,w=build(tmp,'patchtri')
        self.receipts=dict(patchstep=u,patchundo=v,patchtri=w)
    def after(self,post,live):
        q,token=self.step(coordinates(post),live)
        need(q>=0,'update rejected')
        return q,token
    def reverse(self,post,live,token):
        q=self.undo(coordinates(post),live,token)
        need(q>=0,'undo rejected')
        return q
