"""Trusted stop-and-wait simulator on one task-specific teacher link."""
from collections import Counter
from struct import pack,unpack
import zlib
from ..direct_repeated.study import check

MAX = 32768
MODES = ("raw","zlib","history","mixed")


def history_bytes(data,tail):
    if not tail:
        return zlib.compress(data,6)
    stream = zlib.compressobj(level=6,zdict=tail)
    return stream.compress(data)+stream.flush()


def compress(data,tail,mode):
    check(mode in MODES,"mode")
    if mode=="raw":
        return 0,data
    if mode=="zlib" or mode=="history" and not tail:
        return 1,zlib.compress(data,6)
    if mode=="history":
        return 2,history_bytes(data,tail)
    choices = (data,zlib.compress(data,6))
    if tail:
        choices += (history_bytes(data,tail),)
    k = min(range(len(choices)),key=lambda i:len(choices[i]))
    return k,choices[k]


def expand(payload,tag,tail):
    if tag==0:
        return payload
    check(tag in (1,2) and (tag==1 or tail),"history missing")
    stream = zlib.decompressobj(zdict=tail) if tag==2 else zlib.decompressobj()
    value = stream.decompress(payload)+stream.flush()
    check(stream.eof and not stream.unused_data,"stream")
    return value


def append(tail,value):
    return (tail+value)[-MAX:]


class Link:
    """Both endpoints in one local process, with distinct state variables."""
    def __init__(self):
        self.tx = b""
        self.rx = b""
        self.sequence = 0
        self.applied = 0
        self.closed = False

    def control(self,cost,event,tag):
        packet = pack(">BH",tag,self.sequence)
        cost[event] += len(packet)
        check(unpack(">BH",packet)==(tag,self.sequence),"frame")
        return packet

    def reset(self,cost):
        check(not self.closed and self.sequence<65536,"lifetime")
        self.control(cost,"reset",16)
        self.rx = b""
        self.control(cost,"reset_echo",17)
        self.tx = b""
        cost["resets"] += 1

    def close(self):
        self.tx = b""
        self.rx = b""
        self.closed = True
        return False

    def send(self,value,mode,cost,fault=None):
        check(not self.closed and self.sequence<65536,"session end")
        check(bool(value),"nonempty canonical state")
        check(self.tx==self.rx and self.applied==self.sequence,"initial synchronization")
        # Sender and receiver have an already agreed stop-and-wait slot.
        # No simulation of cross-session recovery or reordered packets.
        remember = mode in ("history","mixed")
        if fault=="missing":
            self.rx = b""
        elif fault=="wrong":
            self.rx = bytes(x^1 for x in self.rx)
        pending = None
        previous = self.tx
        for attempt in range(2):
            tag,payload = compress(value,self.tx,mode)
            packet = pack(">BHI",tag+4*bool(self.tx),self.sequence,len(payload))+payload
            cost["headers"] += 7
            cost["payload"] += len(payload)
            cost["attempts"] += 1
            cost["format/"+str(tag)] += 1
            cost["larger_than_raw"] += len(payload)>len(value)
            cost["peak"] = max(cost["peak"],len(packet))
            raw = packet[:-1] if fault=="twice" else packet
            try:
                code,seq,n = unpack(">BHI",raw[:7])
                check(seq==self.applied and len(raw)==n+7,"wire length")
                check(bool(code&4)==bool(self.rx),"receiver tail")
                if pending is None:
                    decoded = expand(raw[7:],code&3,self.rx)
                    check(len(decoded)==len(value),"raw size")
                    # Independent local fixture check, unavailable to a remote decoder.
                    check(decoded==value,"decoded bytes")
                    pending = (raw,decoded)
                else:
                    check(pending[0]==raw,"retry differs")
            except (ValueError,zlib.error):
                self.control(cost,"refuse",21)
                if attempt:
                    return self.close()
                self.reset(cost)
                pending = None
                previous = self.tx
                mode = "zlib"
                continue
            self.control(cost,"ack",18)
            if fault=="ack" and not attempt:
                check(self.tx==previous,"advanced on missing ack")
                continue
            break
        for attempt in range(2):
            self.control(cost,"commit",19)
            if self.applied==self.sequence:
                self.rx = append(self.rx,pending[1]) if remember else b""
                self.applied += 1
            else:
                check(self.applied==self.sequence+1,"commit")
            self.control(cost,"receipt",20)
            if fault in ("receipt","unconfirmed") and not attempt:
                check(self.tx==previous,"advanced without receipt")
                continue
            if fault=="unconfirmed":
                return self.close()
            self.tx = append(self.tx,value) if remember else b""
            self.sequence += 1
            check(self.tx==self.rx and self.applied==self.sequence,"committed")
            cost["confirmed"] += 1
            cost["peak_tail"] = max(cost["peak_tail"],len(self.tx))
            return True
        return self.close()


def tally(cost):
    return sum(cost[k] for k in ("reset","reset_echo","headers","payload","refuse","ack","commit","receipt"))


def isolated(link,value,mode,fault):
    other = Link()
    other.tx,other.rx = link.tx,link.rx
    other.sequence = other.applied = link.sequence
    fee = Counter()
    success = other.send(value,mode,fee,fault)
    check(success==(fault not in ("twice","unconfirmed")),"recovery")
    check(other.applied-link.applied==int(fault!="twice"),"at most once")
    return fee
