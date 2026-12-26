"""Self-delimiting support, partial quotes or compact complete prices."""
from ..direct_flight.simulator import check
from ..direct_flight_meter.codec import SUPPORT,exact,BASE,read16,SLOTS
from ..direct_flight_hintcode.codec import BASE as GENERAL,decode
from ..direct_flight_half.codec import MARKER
from ..direct_flight_farecode.codec import CODES
from .command import read_command


class Capture:
    def __init__(self,first,read):
        self.first = first
        self.read = read
        self.raw = bytearray()

    def get(self,n):
        out = bytearray()
        if self.first and n:
            out.extend(self.first)
            self.first = b""
        while len(out)<n:
            block = self.read(n-len(out))
            check(block and len(block)<=n-len(out),"truncated item")
            out.extend(block)
        self.raw.extend(out)
        return bytes(out)


def after(first,read):
    return Capture(bytes([first]),read).get


def partial(t,edges,up,cursor):
    head = cursor.get(1)[0]
    if head>=GENERAL:
        cursor.get(8 if head==GENERAL else 5)
        head = cursor.get(1)[0]
    elif head==MARKER:
        two = cursor.get(2)
        word = int.from_bytes(two,"big")
        if word&32768:
            if up:
                check(word<33792 and (word&511)<=SLOTS,"answers")
                cursor.get(8*int(bool(word&512))+4*(word&511))
            else:
                count = word&32767
                check(1<=count<=SLOTS,"notification count")
                cursor.get(8*count)
            head = cursor.get(1)[0]
        else:
            # The two bytes already belong to the ordinary extended count.
            check(4<=word<=SLOTS,"ordinary count")
            cursor.get((25*word+7)//8)
            head = cursor.get(1)[0]
            check(head<BASE,"support follows")
    if head>=BASE:
        read16(head,cursor.get)
        SUPPORT.receive(t,cursor.get)
    else:
        SUPPORT.receive(t,after(head,cursor.get))
    return decode(t,edges,True,up,bytes(cursor.raw))


def item(i,t,up,family,edges,read,terminal=False):
    check(i in range(1,8) and t in range(1,145) and
          (family=="partial" or family in CODES),"session")
    first = exact(read,1)
    if first==b"\xff":
        return read_command(i,t,up,Capture(b"",read).get,terminal)
    check(not terminal,"end expected")
    cursor = Capture(first,read)
    if not t%12:
        mask,_ = SUPPORT.receive(t,cursor.get)
        return "data",(),{},{},mask
    if family=="partial":
        return ("data",*partial(t,edges,up,cursor))
    full,mask = CODES[family].receive(t,cursor.get)
    return "data",(),{},full,mask
