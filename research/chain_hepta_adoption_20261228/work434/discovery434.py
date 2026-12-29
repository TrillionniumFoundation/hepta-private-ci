"""Lease records and content-first retrieval for pinned HSD2 role packages.

No address or network API. Each synchronous call is call(peer_id, request_bytes).
The caller supplies the original stripe codec and a monotone logical clock.
"""
from hashlib import sha256
from heapq import heappush, heappop, nlargest
from struct import Struct
from typing import NamedTuple

KEY = Struct(">4s32s")
ROW = Struct(">HcI32sI")
ACK = Struct(">4sI")
LIST = Struct(">4sH")


def check(condition, why):
    if not condition:
        raise ValueError(why)


class Offline(Exception):
    """No reply for this peer on this pass. Refresh on a later pass."""


class Pending(Exception):
    """Not enough current information or coverage to finish."""


class Entry(NamedTuple):
    peer: int
    role: str
    mask: int
    package: bytes
    lifetime: int

    def wire(self):
        return ROW.pack(self.peer, self.role.encode(), self.mask, self.package, self.lifetime)

    @classmethod
    def parse(cls, b):
        who, tag, mask, pin, ticks = ROW.unpack(b)
        check(tag in (b"A",b"B",b"C") and mask and ticks, "lease fields")
        return cls(who, tag.decode(), mask, pin, ticks)


def key(root, sequence, frame):
    """The selector is known independently, including the target snapshot digest."""
    check(len(root)==len(frame)==32 and 1<=sequence<=4, "release")
    return sha256(b"HSD2/release/1" + root + sequence.to_bytes(4,"big") + frame).digest()


def replicas(release, peers, count=3):
    check(1<=count<=len(set(peers)), "replica group")
    def score(i):
        return sha256(b"HSD2/registry/1"+release+i.to_bytes(2,"big")).digest(),i
    return nlargest(count,set(peers),key=score)


class Endpoint:
    """One serial event loop with its own directory records and its own role(s)."""
    def __init__(self, codec):
        self.codec = codec
        self.indices = {}
        self.packages = {}
        self.leases = {}
        self.deadlines = []
        self.now = 0

    def install(self, index, package):
        c = self.codec
        root, role, sizes, _ = c["package_header"](package)
        rx = c["Receiver"](index,root.hex())
        check(rx.widths==sizes, "geometry")
        all_bits=(1<<len(sizes))-1
        req=rx.request(role,all_bits)
        rx.accept(c["serve"](package,req),req)
        self.indices[root] = index
        self.packages[root,role] = package
        return role

    def offer(self, owner, root, role, sequence, ticks):
        c = self.codec
        package=self.packages[root,role]
        rx=c["Receiver"](self.indices[root],root.hex())
        end=c["ENDS"][sequence-1]
        mask=sum(1<<i for i,pos in enumerate(rx.cuts) if pos<=end)
        return Entry(owner,role,mask,sha256(package).digest(),ticks)

    def _advance(self, now):
        check(now>=self.now, "monotone time")
        self.now=now
        while self.deadlines and self.deadlines[0][0]<=now:
            deadline,k,label=heappop(self.deadlines)
            row=self.leases.get(k,{}).get(label)
            if row is not None and row.lifetime==deadline:
                del self.leases[k][label]
                if not self.leases[k]:
                    del self.leases[k]

    def handle(self, now, request):
        self._advance(now)
        tag=request[:4]
        if tag==b"HSQ2":
            _,root,role,_=self.codec["FRAME"].unpack(request)
            return self.codec["serve"](self.packages[root,role.decode()],request)
        _,k=KEY.unpack_from(request)
        if tag==b"HDQ1":
            return KEY.pack(b"HDR1",k)+self.indices[k]
        if tag==b"HLA1":
            row=Entry.parse(request[KEY.size:])
            # Store an absolute, local expiry and transmit remaining time only.
            entry=row._replace(lifetime=now+row.lifetime)
            self.leases.setdefault(k,{})[row.peer,row.role]=entry
            heappush(self.deadlines,(entry.lifetime,k,(row.peer,row.role)))
            return ACK.pack(b"HLK1",row.lifetime)
        check(tag==b"HLQ1", "lease request")
        items=self.leases.get(k,{})
        return LIST.pack(b"HLR1",len(items))+b"".join(
            row._replace(lifetime=row.lifetime-now).wire() for row in sorted(items.values()))


class Directory:
    """Static membership. Each operation targets only the selected replicas."""
    def __init__(self, call, peers, copies=3, write=2, read=2):
        check(1<=write<=copies and 1<=read<=copies and write+read>copies, "overlap")
        self.call=call
        self.peers=tuple(peers)
        self.copies,self.write,self.read=copies,write,read

    def publish(self, release, row):
        req=KEY.pack(b"HLA1",release)+row.wire()
        replies=0
        for peer in replicas(release,self.peers,self.copies):
            try:
                reply=self.call(peer,req)
            except Offline:
                continue
            check(ACK.unpack(reply)==(b"HLK1",row.lifetime), "lease reply")
            replies+=1
        if replies<self.write:
            raise Pending("publish needs more replicas")
        return replies

    def lookup(self, release):
        req=KEY.pack(b"HLQ1",release)
        items={}
        replies=0
        for peer in replicas(release,self.peers,self.copies):
            try:
                reply=self.call(peer,req)
            except Offline:
                continue
            tag,n=LIST.unpack_from(reply)
            check(tag==b"HLR1" and len(reply)==LIST.size+n*ROW.size, "lookup reply")
            for i in range(LIST.size,len(reply),ROW.size):
                row=Entry.parse(reply[i:i+ROW.size])
                label=(row.peer,row.role)
                last=items.get(label)
                check(last is None or last[:4]==row[:4], "immutable offer")
                if last is None or last.lifetime<row.lifetime:
                    items[label]=row
            replies+=1
            if replies==self.read:
                return sorted(items.values())
        raise Pending("lookup needs more replicas")


class Fetch:
    """A receiver needs a bootstrap set and independent pins, never a role-to-peer map."""
    def __init__(self, codec, directory, root, frames):
        self.codec=codec
        self.directory=directory
        self.root,self.frames=root,tuple(frames)
        self.index=self.receiver=None
        self.selected=0
        self.history=[]

    def _attempt(self, peer, request):
        try:
            return self.directory.call(peer,request)
        except Offline:
            self.skipped.add(peer)
            return None

    def discover(self, sequence):
        release=key(self.root,sequence,self.frames[sequence-1])
        self.offers=self.directory.lookup(release)
        self.skipped=set()
        self.selected=sequence
        self.end=self.codec["ENDS"][sequence-1]
        if self.receiver is None:
            for row in self.offers:
                if row.peer in self.skipped:
                    continue
                reply=self._attempt(row.peer,KEY.pack(b"HDQ1",self.root))
                if reply is None:
                    continue
                check(KEY.unpack_from(reply)==(b"HDR1",self.root),"index reply")
                data=reply[KEY.size:]
                receiver=self.codec["Receiver"](data,self.root.hex())
                self.index,self.receiver=data,receiver
                break
            else:
                raise Pending("index unavailable")
        return self.offers

    def missing(self):
        return self.receiver.missing(0,self.end)

    def fill(self, limit=None):
        """Request only new shares. Refresh leases with discover() after Pending."""
        done=0
        while self.missing() and (limit is None or done<limit):
            options=[]
            for row in self.offers:
                if row.peer not in self.skipped:
                    bit=1<<"ABC".index(row.role)
                    mask=sum(1<<i for i,missing,_ in self.missing()
                             if missing&bit and row.mask&(1<<i))
                    if mask:
                        options.append((-mask.bit_count(), row.peer, row.role, mask))
            if not options:
                raise Pending("wait for a new offer")
            _,peer,role,mask=min(options)
            query=self.receiver.request(role,mask)
            response=self._attempt(peer,query)
            if response is None:
                continue
            cost=self.receiver.accept(response,query)
            check(cost["new_share_B"]==cost["payload_B"], "progress")
            self.history.append((self.selected,peer,role,mask))
            done+=1
        return not self.missing()

    def restore_role(self, role, package_digest):
        """Full cold repair. This helper can see the archive during reconstruction."""
        check(self.selected==len(self.frames) and not self.missing(), "whole release")
        archive=self.receiver.full()
        index,parts=self.codec["pack"](archive,self.receiver.layout)
        check(index==self.index and sha256(parts[role]).digest()==package_digest, "repaired identity")
        return parts[role]

    def repair_offline_role(self, destination, owner, ticks):
        """Repair one departed full role while its announcement is still visible."""
        full=(1<<len(self.receiver.cuts))-1
        live={r.role for r in self.offers if r.peer not in self.skipped and r.mask==full}
        candidates=[r for r in self.offers if r.peer in self.skipped and
                    r.role not in live and r.mask==full]
        if not candidates:
            raise Pending("no departed full role observed")
        departed=min(candidates)
        replacement=self.restore_role(departed.role,departed.package)
        actual=destination.install(self.index,replacement)
        offer=destination.offer(owner,self.root,actual,self.selected,ticks)
        check(offer.package==departed.package, "identity on installation")
        return offer
