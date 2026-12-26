"""Equal support-only path for the two price formats."""
from io import BytesIO
from ..direct_flight.simulator import check
from ..direct_flight_meter.codec import BASE,SUPPORT,narrow,read16
from ..direct_flight_windowcode.codec import old_frame,previous,frame,decode,pack,unpack,skip


def literal(t,edges,up,parts,answers,full,mask,due):
    return old_frame(t,edges,True,up,parts,answers,full,mask)[0]


def receive(t,edges,up,wire,due):
    return previous(t,edges,True,up,wire)


def short(old):
    def send(t,edges,up,parts,answers,full,mask,due):
        check(1<=t<=144 and t%12,"active window")
        if not parts and not answers:
            support = SUPPORT.encode(t,mask)
            if not full:
                return support
            return (narrow(full) if old else pack(full,due))+support
        if old or not full:
            return literal(t,edges,up,parts,answers,full,mask,due)
        return frame(t,edges,up,parts,answers,full,mask,due)

    def read(t,edges,up,wire,due):
        check(1<=t<=144 and t%12 and wire,"active frame")
        first = wire[0]
        if first<BASE:
            parser = BytesIO(wire)
            full = {}
        elif first<BASE+4:
            if old:
                parser = BytesIO(wire)
                parser.seek(1)
                full = read16(first,parser.read)
            else:
                full,n = unpack(wire,due)
                check(n<len(wire) and wire[n]<BASE,"support")
                parser = BytesIO(wire)
                parser.seek(n)
        else:
            if old:
                return receive(t,edges,up,wire,due)
            n = skip(wire,up)
            check(len(wire)>n,"prefix")
            if wire[n]<BASE:
                return receive(t,edges,up,wire,due)
            return decode(t,edges,up,wire,due)
        mask,_ = SUPPORT.receive(t,parser.read)
        check(not parser.read(),"trailing")
        return (),{},full,mask

    return send,read


CODECS = {"literal":(literal,receive), "ordinal":(frame,decode),
          "literal_fast":short(True), "ordinal_fast":short(False)}
