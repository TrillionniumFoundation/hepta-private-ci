"""A local peer. Only the pinned TCV1 parser and local I/O helpers are shared with the baseline."""
from pathlib import Path
import hashlib
import runpy
import select
import socket
import sys

support=runpy.run_path(str(Path(__file__).resolve().parents[1]/'work469/peer469.py'))
Cursor,check,digest,emit,receive,parse=(support[k] for k in ('Cursor','check','digest','emit','receive','parse'))

def u16(n): return n.to_bytes(2,'big')

def split_keys(buf):
    check(len(buf)%32==0 and buf,'digest array')
    keys=[buf[i:i+32] for i in range(0,len(buf),32)]
    check(len(set(keys))==len(keys),'distinct digests')
    return keys

def pack(data):
    return b''.join(u16(len(part))+part for part in data)

def unpack(keys,body):
    c=Cursor(body)
    found={}
    for key in keys:
        part=c.block(2)
        check(digest(part)==key,'piece digest')
        found[key]=part
    c.end()
    return found

class Peer:
    def __init__(self,who,links,mesh,parallel):
        self.who,self.links,self.mesh,self.parallel=who,links,mesh,parallel
        self.events=[]
        self.streams={}
        self.have={}
        self.staged={}
        self.routes={}
        self.files={}
        self.roots={}
        self.repairs=[]
        self.batches=[]
        self.generation=1  # one installation per distinct provider ID in this run

    def record(self,direction,other,raw):
        self.streams.setdefault(direction+str(other),hashlib.sha256()).update(raw)
        self.events.append([direction,other,chr(raw[4]),int.from_bytes(raw[5:7],'big'),len(raw)])

    def send(self,other,opcode,q,payload=b''):
        raw=(len(payload)+3).to_bytes(4,'big')+opcode.encode()+u16(q)+payload
        self.links[other].sendall(raw)
        self.record('>',other,raw)

    def read(self,other):
        fd=self.links[other].fileno()
        head=receive(fd,4)
        rest=receive(fd,int.from_bytes(head,'big'))
        self.record('<',other,head+rest)
        return chr(rest[0]),int.from_bytes(rest[1:3],'big'),rest[3:]

    def expect(self,other,opcode,q):
        op,token,data=self.read(other)
        check((op,token)==(opcode,q),'correlation')
        return data

    def ack(self,n,op,q,body):
        self.send(n,op,q,body)
        check(not self.expect(n,'K',q),'confirmation')

    def adjacent(self):
        check(len(self.links)==1,'leaf')
        return next(iter(self.links))

    def publish(self):
        check(0<len(self.have)<=8,'local slot capacity')
        body=bytes([self.who,self.generation])+b''.join(self.have)
        self.ack(self.adjacent(),'A',64000+self.who,body)

    def replicate(self,sender,op,q,data):
        # The backbone here is a clique. Only a direct attachment triggers forwarding.
        if sender not in self.mesh:
            for neighbor in sorted(self.mesh):
                self.ack(neighbor,op,q,data)

    def resolve(self,key):
        matches=[(1 if hop==owner else 2,owner,hop,epoch,keys.index(key))
                 for owner,(hop,epoch,keys) in self.routes.items() if key in keys]
        check(matches,'available content')
        return min(matches)

    def batch(self,parent,q,keys):
        masks={}
        for key in keys:
            _,owner,_,_,slot=self.resolve(key)
            masks[owner]=masks.get(owner,0)|(1<<slot)
        requests=[]
        for owner,mask in sorted(masks.items()):
            hop,epoch,available=self.routes[owner]
            want=[k for i,k in enumerate(available) if mask>>i&1]
            requests.append((hop,bytes([owner,epoch,mask]),want))
        # Each branch has a distinct outgoing edge. No interleaving on a single source.
        check(len({r[0] for r in requests})==len(requests)<=2,'bounded branches')
        found={}
        if self.parallel:
            for hop,msg,_ in requests:self.send(hop,'G',q,msg)
            for hop,_,_ in requests:check(not self.expect(hop,'Y',q),'ready')
            for hop,_,_ in requests:self.send(hop,'T',q)
            for hop,_,want in requests:found.update(unpack(want,self.expect(hop,'D',q)))
        else:
            for hop,msg,want in requests:
                self.send(hop,'G',q,msg)
                found.update(unpack(want,self.expect(hop,'D',q)))
        check(set(found)==set(keys),'complete batch')
        self.batches.append([q,sorted(self.routes),[list(r[1]) for r in requests]])
        self.send(parent,'D',q,pack(found[k] for k in keys))

    def pull(self,parent,q,request):
        owner,epoch,mask=request
        local=owner==self.who
        if local:
            check(epoch==self.generation,'live generation')
            available=list(self.have)
        else:
            hop,generation,available=self.routes[owner]
            check(parent in self.mesh and hop==owner and epoch==generation,'one backbone hop')
        check(0<mask<1<<len(available),'selected slots')
        keys=[key for i,key in enumerate(available) if mask>>i&1]
        if not local:
            self.send(owner,'G',q,request)
            if self.parallel:check(not self.expect(owner,'Y',q),'source ready')
        if self.parallel:
            self.send(parent,'Y',q)
            check(not self.expect(parent,'T',q),'release')
        if local:
            values=[self.have[k] for k in keys]
            check(all(digest(b)==k for k,b in zip(keys,values)),'local source')
            reply=pack(values)
        else:
            if self.parallel:self.send(owner,'T',q)
            reply=self.expect(owner,'D',q)
            unpack(keys,reply)
        self.send(parent,'D',q,reply)

    def serve(self,n):
        op,q,body=self.read(n)
        if op=='A':
            owner,epoch=body[:2]
            keys=split_keys(body[2:])
            check(len(keys)<=8 and (n==owner or n in self.mesh),'advertisement')
            self.routes[owner]=n,epoch,keys
            self.replicate(n,op,q,body)
            self.send(n,'K',q)
        elif op=='W':
            owner,epoch=body
            check(self.routes.pop(owner)[:2]==(n,epoch),'withdrawal')
            self.send(n,'K',q)
        elif op=='B':
            self.batch(n,q,split_keys(body))
        elif op=='G':
            self.pull(n,q,body)
        elif op=='X':
            if n in self.routes:
                hop,epoch,_=self.routes.pop(n)
                check(hop==n,'direct retirement')
                self.replicate(n,'W',q,bytes([n,epoch]))
            self.send(n,'K',q)
            self.links.pop(n).close()
        else:
            raise ValueError('operation')

    def collect(self,items,q):
        needed={key:size for size,key in items if key not in self.staged}
        check(len(needed)==sum(key not in self.staged for _,key in items),'distinct targets in this fixture')
        if needed:
            n=self.adjacent()
            self.send(n,'B',q,b''.join(needed))
            values=unpack(needed,self.expect(n,'D',q))
            check(all(len(values[k])==size for k,size in needed.items()),'lengths')
            self.staged.update(values)
        return [k.hex() for k in needed]

    def command(self):
        c=Cursor(receive(0,int.from_bytes(receive(0,4),'big')))
        op=c.take(1)
        if op==b'I':
            for _ in range(c.num(1)):
                key,data=c.take(32),c.block(2)
                check(digest(data)==key,'installed part')
                self.have[key]=data
            self.repairs=[(c.num(2),c.take(32)) for _ in range(c.num(1))]
            if c.num(1):
                pin=c.take(64)
                self.files,self.roots=parse(c.block(),pin)
            if self.have:self.publish()
            emit(dict(neighbors=sorted(self.links),holdings=len(self.have),map_entries=len(self.files),repair_count=len(self.repairs)))
        elif op==b'P':
            q,name,offset,length=c.num(2),c.block(1).decode('ascii'),c.num(4),c.num(4)
            _,pieces=self.files[name]
            positions=[];pos=0
            for size,k in pieces:
                if pos<offset+length and pos+size>offset:positions.append((size,k,pos))
                pos+=size
            fetched=self.collect([(s,k) for s,k,_ in positions],q)
            data=b''.join(self.staged[k][max(0,offset-p):min(size,offset+length-p)] for size,k,p in positions)
            check(len(data)==length,'range')
            emit(dict(fetched=fetched,sha256=digest(data).hex(),size=len(data)))
        elif op==b'F':
            fetched=self.collect([pair for _,pieces in self.files.values() for pair in pieces],c.num(2))
            members={};ordered=hashlib.sha256();count=0
            for name,(expected,pieces) in self.files.items():
                parts=[]
                for size,k in pieces:
                    part=self.staged[k]
                    check(len(part)==size and digest(part)==k,'recheck')
                    parts.append(part)
                    count+=1
                body=b''.join(parts)
                check(digest(body)==expected,'assembled file')
                members[name]=expected.hex()
                ordered.update(body)
            check(count==12,'scope')
            emit(dict(fetched=fetched,roots=self.roots,members=members,ordered=ordered.hexdigest(),rechecked=count))
        elif op==b'R':
            fetched=self.collect(self.repairs,c.num(2))
            check(len(fetched)==len(self.repairs) and not self.have,'blank replacement')
            self.have=self.staged.copy()
            self.staged.clear()
            self.publish()
            emit(dict(fetched=fetched,holdings=sorted(k.hex() for k in self.have)))
        elif op==b'X':
            q=c.num(2)
            for n in sorted(self.links):
                self.ack(n,'X',q,b'')
                self.links.pop(n).close()
            c.end()
            emit(dict(events=self.events,streams={k:h.hexdigest() for k,h in self.streams.items()},batches=self.batches))
            return False
        else:
            raise ValueError('job')
        c.end()
        return True

    def run(self):
        while True:
            fds={s.fileno():n for n,s in self.links.items()}
            ready=select.select([0,*fds],[],[])[0]
            if 0 in ready:
                if not self.command():break
            else:self.serve(fds[ready[0]])

if __name__=='__main__':
    pairs=[tuple(map(int,v.split(':'))) for v in sys.argv[3:]]
    Peer(int(sys.argv[1]),{n:socket.socket(fileno=fd) for n,fd,_ in pairs},
         {n for n,_,trunk in pairs if trunk},sys.argv[2]=='paired').run()
