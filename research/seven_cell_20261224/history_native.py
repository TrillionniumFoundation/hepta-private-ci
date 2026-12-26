"""Streaming validity of one public method's list cardinality. Never authorize a call."""
from ctypes import CDLL,c_uint64
from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import pack
import sys

from batch_view import visible,DETAILS,LISTS
from repeat_view import lists
from room_data import check,digest,encode
from site_data import HERE,read

BAD=(1<<64)-1
REVOKE=("book_","update_","modify_","exchange_","return_","cancel_")


class State:
    def __init__(self,lib):
        p=Path(lib).resolve()/"list_state.so"
        pin=read(HERE/"history_build.json")["modules"]["list_state"]["shared_sha256"]
        check(digest(p.read_bytes())==pin,"freshness module")
        self.fn=CDLL(str(p)).list_state
        self.fn.argtypes=[c_uint64]*3
        self.fn.restype=c_uint64
        self.calls=self.reject=0
        self.trace=sha256()

    def tick(self,last,op,n,edge=False):
        check(all(type(x) is int and 0<=x<=BAD for x in (last,op,n)),"unsigned words")
        z=self.fn(last,op,n)
        self.calls+=1
        self.trace.update(pack("<4Q",last,op,n,z))
        if ((last==0 or 2<=last<=12) and (op==1 and n<=13 or op in (0,2) and n==0)):
            want=last if not op else n if op==1 and 2<=n<=12 else 0
            check(z==want,"renewal")
            return z
        self.reject+=1
        check(edge and z==BAD,"invalid list")
        return None

    def stats(self):
        return dict(calls=self.calls,invalid=self.reject,trace=self.trace.hexdigest())


def stream(api,d,messages):
    old=0
    prev=None
    for m in messages:
        if not visible(m):
            continue
        role=m["role"]
        if role=="assistant" and prev in ("user","tool"):
            yield old
        op=n=0
        if role=="assistant" and any(t["name"]==DETAILS[d] or t["name"].startswith(REVOKE)
                                     for t in m.get("tool_calls") or ()):
            op=2
        if role=="tool":
            contents=lists(m)
            if LISTS[d] in contents:
                op,n=1,contents[LISTS[d]]
        old=api.tick(old,op,n)
        prev=role


def cases(api):
    u=dict(role="user",content="help")
    a=dict(role="assistant",tool_calls=[])
    t=dict(role="tool",requestor="assistant",content={"orders":[0,1]})
    revoke=dict(a,tool_calls=[dict(name="get_order_details")])
    update=dict(a,tool_calls=[dict(name="modify_user_address")])
    hidden=dict(t,requestor="user",content={"orders":[1,2,3]})
    empty=dict(t,content={"orders":[]})
    for action in (revoke,update):
        messages=[u,a,t,hidden,a,u,action,u,a,t,a,empty,a]
        check(list(stream(api,1,messages))==[0,2,2,0,2,0],"lifetime")
        check(list(stream(api,0,messages))==[0]*6,"domain")
    check(list(stream(api,1,[u,a,t,a]))==list(stream(api,1,[u,a,t,revoke])),"current action")


def edges(lib):
    api=State(lib)
    cases(api)
    alphabet=list(range(15))+[BAD]
    for old,op,n in product(alphabet,(0,1,2,3,BAD),alphabet):
        api.tick(old,op,n,True)
    return api.stats()


if __name__=="__main__":
    sys.stdout.buffer.write(encode(edges(Path(sys.argv[1]))))
