"""Small in-memory companion head. Its owner checks the extra purpose before projection."""
from collections import Counter
from itertools import product
import struct

from mcp_binding import TOOLS,ensure
from teachers import HERE


def source(lanes):
    ensure(lanes==2,"binary")
    return (HERE/"bit_count.hepta").read_bytes()


def check_op(kernel):
    counts=Counter()
    for trials in (*range(21),65534,65535):
        for hits in sorted(set((*range(min(20,trials)+1),trials,trials//2,65535))):
            for op in range(3):
                code,data=kernel.call(struct.pack("<BHH",op,trials,hits),5)
                if hits>trials or (trials==65535 and op):
                    ensure(code==102 and data==b"\xa5"*5,"rejected counts")
                    counts["rejected"]+=1
                else:
                    value=2 if 2*hits==trials else int(2*hits>trials)
                    ensure(code==0 and data==struct.pack("<BHH",value,trials+(op!=0),hits+(op==2)),
                           "before and after")
                    counts["ok"]+=1
    for n in range(3,256):
        ensure(kernel.call(bytes((n,0,0,0,0)),5)==(102,b"\xa5"*5),"opcode")
        counts["rejected"]+=1
    for m,n in product((0,4,5,6),repeat=2):
        if (m,n)!=(5,5):
            ensure(kernel.call(bytes(m),n)==(101,b"\xa5"*n),"frame sizes")
            counts["rejected"]+=1
    return dict(counts)


class Cell:
    """One owner, one source, one lifetime. Does not authorize tools or persist a grant."""
    def __init__(self,op,uses_bit,*,learn=False,allow_bit=False):
        ensure(type(uses_bit) is bool and learn is True,"learning approval")
        ensure(allow_bit is uses_bit,"separate availability approval")
        self.op=op
        self.uses_bit=uses_bit
        self.phase="learn"
        self.state=[bytes(4) for _ in range(4 if uses_bit else 2)]
        self.used=set()
        self.updated=0
        self.predicted=0
        self.inspected=0

    def _address(self,tool,read,approved):
        ensure(type(tool) is str and tool in TOOLS,"first tool")
        i=TOOLS.index(tool)
        if not self.uses_bit:
            ensure(read is None and approved is False,"unrequested context")
            return i
        ensure(approved is True and callable(read),"one bit not approved")
        flag=read()
        ensure(type(flag) is bool,"only availability")
        self.inspected+=1
        return 2*i+int(flag)

    def accept(self,unit,tool,more,receipt,*,read=None,approved=False):
        ensure(self.phase=="learn" and type(unit) is str and len(unit)==64 and
               type(more) is bool and receipt in ("learned","duplicate","failed"),"fit")
        if receipt!="learned" or unit in self.used:
            return False
        i=self._address(tool,read,approved)
        ensure(self.phase=="learn","revoked")
        code,record=self.op.call(bytes((1+int(more),))+self.state[i],5)
        ensure(code==0 and len(record)==5,"native update")
        self.state[i]=record[1:]
        self.updated+=1
        self.used.add(unit)
        return True

    def freeze(self,*,shadow=False,allow_bit=False):
        ensure(self.phase=="learn" and shadow is True and allow_bit is self.uses_bit,"shadow approval")
        self.phase="shadow"

    def wants_more(self,tool,*,read=None,approved=False):
        ensure(self.phase=="shadow","not frozen")
        i=self._address(tool,read,approved)
        ensure(self.phase=="shadow","revoked")
        code,data=self.op.call(bytes(1)+self.state[i],5)
        ensure(code==0 and data[1:]==self.state[i] and data[0] in (0,1,2),"native read")
        self.predicted+=1
        return None if data[0]==2 else bool(data[0])

    def report(self):
        ensure(self.phase=="shadow","frozen counts")
        return dict(updates=self.updated,native_reads=self.predicted,inspected=self.inspected,
                    bins=[list(struct.unpack("<HH",x)) for x in self.state])

    def remove(self):
        self.state[:]=[bytes(4) for _ in self.state]
        self.used.clear()
        self.phase="closed"
