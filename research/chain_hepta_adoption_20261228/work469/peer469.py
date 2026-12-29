"""Local peer. No fixture generator, location map, peer directory or socket listener."""
import hashlib
import json
import os
import select
import socket
import sys

def check(ok, why):
    if not ok:
        raise ValueError(why)

def digest(b):
    return hashlib.sha256(b).digest()

def tag(name, b):
    return digest(b'trnm.cell-' + name + b'.v1\0' + b)

class Cursor:
    def __init__(self, raw):
        self.raw, self.pos = raw, 0

    def take(self, n):
        b = self.raw[self.pos:self.pos+n]
        check(len(b) == n, 'field')
        self.pos += n
        return b

    def num(self, n):
        return int.from_bytes(self.take(n), 'big')

    def block(self, n=4):
        return self.take(self.num(n))

    def end(self):
        check(len(self.raw) == self.pos, 'trailing data')

def closure(raw):
    c = Cursor(raw)
    check(c.take(4) == b'TCD1', 'closure')
    c.take(8+32)
    rel = Cursor(c.block())
    check(rel.take(4) == b'TCR1', 'release')
    ctx = rel.take(1 + rel.raw[4] + 160)
    ids = [rel.take(32) for _ in range(rel.num(4))]
    rel.end()
    c.take(2 * c.num(2))
    objects = []
    for _ in range(c.num(2)):
        name = c.block(2).decode('ascii')
        c.take(1)
        objects.append((name, c.take(32), c.take(32), c.num(8), ctx))
        c.take(2 * c.num(2))
    c.end()
    check(ids == sorted(i[1] for i in objects), 'release members')
    return objects

def parse(wire, pin):
    """Read only the pinned, no-route TCV1 shape used here."""
    check(hashlib.sha512(b'TRNM/Cell/CompleteVersion/v1\0' + wire).digest() == pin, 'version')
    c = Cursor(wire)
    check(c.take(4) == b'TCV1', 'envelope')
    model, env = c.block(), c.block()
    m = Cursor(model)
    check(m.take(4) == b'TMR1', 'model')
    graph = m.block()
    check(m.take(32) == tag(b'model-router-roster', b'\0\0') and m.num(1) == 0, 'empty routes')
    m.end()
    objects, models = closure(env), closure(graph)
    env_key = tag(b'dependency-closure', env)
    check(all(o[-1][-32:] == env_key for o in models), 'model environment')
    metadata = [c.block() for _ in range(c.num(2))]
    c.end()
    keys = [tag(b'manifest', b) for b in metadata]
    objects.extend(models)
    check(keys == sorted(o[1] for o in objects) and len(keys) == len(set(keys)) == 4, 'manifest order')
    files = {}
    for name, key, payload, size, context in objects:
        a = Cursor(metadata[keys.index(key)])
        check(a.take(4) == b'TCM1' and a.take(len(context)) == context, 'manifest scope')
        check(a.num(8) == size and a.take(32) == payload, 'file identity')
        width = a.num(4)
        pieces = [(a.num(4), a.take(32)) for _ in range(a.num(4))]
        a.end()
        check(width == 16384 and [k for k,_ in pieces] == [16384,16384,1] and size == 32769, 'shape')
        files[name] = (payload,pieces)
    check(len(files) == 4, 'names')
    return files, {'model':tag(b'model-release-root',model).hex(),'environment':env_key.hex(),'pin':pin.hex()}

def receive(fd,n):
    chunks = []
    while n:
        data = os.read(fd,n)
        check(data, 'closed pipe')
        chunks.append(data)
        n -= len(data)
    return b''.join(chunks)

def emit(obj):
    data = json.dumps(obj,sort_keys=True,separators=(',',':')).encode('ascii')
    sys.stdout.buffer.write(len(data).to_bytes(4,'big') + data)
    sys.stdout.buffer.flush()

class Peer:
    def __init__(self, who, links):
        self.who = who
        self.links = links
        self.streams = {}
        self.events = []
        self.pending = {}
        self.have = {}
        self.staged = {}
        self.repairs = []
        self.files = {}
        self.roots = {}

    def record(self,direction,other,raw):
        stream = direction + str(other)
        self.streams.setdefault(stream,hashlib.sha256()).update(raw)
        self.events.append([direction,other,chr(raw[2]),int.from_bytes(raw[3:5],'big'),len(raw)])

    def send(self,other,kind,qid,payload=b''):
        raw = (len(payload)+3).to_bytes(2,'big') + kind.encode('ascii') + qid.to_bytes(2,'big') + payload
        self.links[other].sendall(raw)
        self.record('>',other,raw)

    def recv(self,other):
        fd = self.links[other].fileno()
        head = receive(fd,2)
        rest = receive(fd,int.from_bytes(head,'big'))
        self.record('<',other,head+rest)
        return chr(rest[0]),int.from_bytes(rest[1:3],'big'),rest[3:]

    def exchange(self,other,kind,qid,payload=b''):
        self.send(other,kind,qid,payload)
        opcode,token,reply = self.recv(other)
        check(token == qid,'correlation')
        return opcode,reply

    def locate(self, key, qid, seen):
        # One outstanding search. An ancestry mask keeps this depth-first walk finite.
        seen |= 1 << self.who
        if key in self.have:
            return self.who,None
        for other in sorted(self.links):
            if seen & (1 << other):
                continue
            opcode,answer = self.exchange(other,'Q',qid,key+seen.to_bytes(2,'big'))
            if opcode == 'H':
                return answer[0],other
            check(opcode == 'M' and not answer,'ordinary miss')
        return None,None

    def load(self,key,qid,child):
        if child is None:
            data = self.have[key]
        else:
            op,data = self.exchange(child,'G',qid)
            check(op=='D','piece response')
        check(digest(data)==key,'content')
        return data

    def serve(self,parent):
        op,qid,payload = self.recv(parent)
        if op=='Q':
            check(len(payload)==34,'query')
            key = payload[:32]
            origin,child = self.locate(key,qid,int.from_bytes(payload[32:],'big'))
            if origin is None:
                self.send(parent,'M',qid)
            else:
                self.pending[qid] = parent,key,child
                self.send(parent,'H',qid,bytes([origin]))
        elif op=='G':
            source,key,child = self.pending.pop(qid)
            check(source == parent and not payload,'reserved route')
            data = self.load(key,qid,child)
            self.send(parent,'D',qid,data)
        elif op=='X':
            check(not self.pending,'retiring')
            self.send(parent,'K',qid)
            self.links.pop(parent).close()
        else:
            raise ValueError('frame')

    def collect(self,requests,qid):
        receipt=[]
        for size,key in requests:
            if key in self.staged:
                continue
            owner,hop = self.locate(key,qid,0)
            check(owner is not None and hop is not None,'need remote data')
            data = self.load(key,qid,hop)
            check(len(data)==size,'piece length')
            self.staged[key] = data
            receipt.append([qid,key.hex(),owner,size])
            qid += 1
        return receipt

    def command(self):
        c = Cursor(receive(0,int.from_bytes(receive(0,4),'big')))
        op=c.take(1)
        if op==b'I':
            for _ in range(c.num(1)):
                key,data = c.take(32),c.block(2)
                check(digest(data)==key,'local content')
                self.have[key]=data
            self.repairs = [(c.num(2),c.take(32)) for _ in range(c.num(1))]
            if c.num(1):
                pin = c.take(64)
                self.files,self.roots = parse(c.block(),pin)
            emit(dict(neighbors=sorted(self.links),holdings=len(self.have),map_entries=len(self.files),repair_count=len(self.repairs)))
        elif op==b'P':
            qid,name,start,length = c.num(2),c.block(1).decode('ascii'),c.num(4),c.num(4)
            _,frames = self.files[name]
            hits=[]; pos=0
            for size,key in frames:
                if start<pos+size and start+length>pos:
                    hits.append((size,key,pos))
                pos += size
            reads = self.collect([(s,k) for s,k,_ in hits],qid)
            data=b''.join(self.staged[k][max(0,start-p):min(s,start+length-p)] for s,k,p in hits)
            check(len(data)==length,'range')
            emit(dict(reads=reads,sha256=digest(data).hex(),size=len(data)))
        elif op==b'F':
            planned=[piece for _,pieces in self.files.values() for piece in pieces]
            reads=self.collect(planned,c.num(2))
            ordered=hashlib.sha256(); members={};count=0
            for name,(payload,pieces) in self.files.items():
                data=b''.join(self.staged[key] for _,key in pieces)
                for size,key in pieces:
                    check(len(self.staged[key])==size and digest(self.staged[key])==key,'recheck')
                    count += 1
                check(digest(data)==payload,'assembled member')
                members[name]=digest(data).hex()
                ordered.update(data)
            check(count==12,'assembly count')
            emit(dict(reads=reads,rechecked=count,roots=self.roots,members=members,ordered=ordered.hexdigest()))
        elif op==b'R':
            reads=self.collect(self.repairs,c.num(2))
            check(not self.have and len(reads)==len(self.repairs),'empty replacement')
            self.have=self.staged.copy()
            self.staged.clear()
            emit(dict(reads=reads,holdings=sorted(key.hex() for key in self.have)))
        elif op==b'X':
            qid=c.num(2)
            check(not self.pending,'quiet')
            for other in sorted(self.links):
                check(self.exchange(other,'X',qid)==('K',b''),'disconnect')
                self.links.pop(other).close()
            c.end()
            emit(dict(events=self.events,streams={k:v.hexdigest() for k,v in self.streams.items()}))
            return False
        else:
            raise ValueError('command')
        c.end()
        return True

    def run(self):
        while True:
            fds={link.fileno():n for n,link in self.links.items()}
            ready,_,_=select.select([0,*fds],[],[])
            if 0 in ready:
                if not self.command():
                    break
            else:
                self.serve(fds[ready[0]])

if __name__=='__main__':
    edges=[tuple(map(int,item.split(':'))) for item in sys.argv[2:]]
    Peer(int(sys.argv[1]),{n:socket.socket(fileno=fd) for n,fd in edges}).run()
