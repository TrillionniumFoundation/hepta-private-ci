"""Control fixture provisioning and job barriers. No lookup replies or peer data forwarding."""
from collections import Counter, defaultdict
from pathlib import Path
import base64
import hashlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
VECTOR_SHA = '211a0bf9c7904d84161c53b1a30e4d7b5e0cc76f7044aa4b0cb6b0a9322d3e33'
EXPECTED = 'f49bb009112249345641ff70b473b866b6a72044ff6ec8d54e635494b520b4bf'
EDGES = [(5,6),(6,7),(5,7),(1,5),(2,5),(3,6),(4,7),(8,5),(9,7),(10,5)]
PHASES = ('range','finish','after_exit','repair','after_repair')
NODES = range(1,11)
def check(ok,why):
    if not ok:
        raise RuntimeError(why)
def u16(n): return n.to_bytes(2,'big')
def u32(n): return n.to_bytes(4,'big')
def one(n): return bytes([n])
def sha(b): return hashlib.sha256(b).digest()

def fixture(path):
    raw=path.read_bytes()
    check(sha(raw).hex()==VECTOR_SHA,'public vector')
    spec=json.loads(raw)
    wire=zlib.decompress(base64.b64decode(spec['wire_zlib_b64'],validate=True))
    check(len(wire)==spec['wire_bytes']==2413 and sha(wire).hex()==spec['wire_sha256'],'wire')
    bodies={}
    for name,seed in [('libraries.bin',11),('runtime.bin',12),('base.bin',21),('tokenizer.json',22)]:
        bodies[name]=bytes((seed+i%251)%256 for i in range(32769))
    check(sha(b''.join(bodies.values())).hex()==EXPECTED,'reference body')
    parts=[file[i:i+16384] for file in bodies.values() for i in range(0,len(file),16384)]
    check(len(set(map(sha,parts)))==12,'distinct pieces')
    return spec,wire,bodies,parts

def placements():
    slots={n:[] for n in NODES}
    for i in range(12):
        for j,n in enumerate([1,3,4]):
            if (i+i//3)%3!=j:
                slots[n].append(i)
    return slots

def initialize(n,assigned,parts,pin,wire):
    # A replacement knows the expected content hashes and sizes only.
    data=b'I'+one(len(assigned[n]))
    for i in assigned[n]:
        data+=sha(parts[i])+u16(len(parts[i]))+parts[i]
    targets=assigned[1] if n==2 else []
    data+=one(len(targets))+b''.join(u16(len(parts[i]))+sha(parts[i]) for i in targets)
    if n in (8,9,10):
        return data+b'\x01'+pin+u32(len(wire))+wire
    return data+b'\x00'

class Harness:
    def __init__(self,workspace):
        self.peers={}
        self.receipts={}
        self.ctl=defaultdict(lambda: [0,0,0])
        self.workspace=workspace
        self.links={i:{} for i in NODES}
        for u,v in EDGES:
            a,b=socket.socketpair(socket.AF_UNIX,socket.SOCK_STREAM)
            self.links[u][v]=a
            self.links[v][u]=b

    def start(self):
        for n,edges in self.links.items():
            fds=[s.fileno() for s in edges.values()]
            args=[str(n),*(f'{other}:{s.fileno()}' for other,s in edges.items())]
            directory=Path(self.workspace)/str(n)
            directory.mkdir()
            self.peers[n]=subprocess.Popen([sys.executable,'-ISBO',str(HERE/'peer469.py'),*args],
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                    pass_fds=fds,cwd=directory,env={})
            for s in edges.values():
                s.close()
        check(len({p.pid for p in self.peers.values()})==10,'independent peers')

    def command(self,n,body):
        p=self.peers[n]
        raw=u32(len(body))+body
        p.stdin.write(raw)
        p.stdin.flush()
        head=p.stdout.read(4)
        if len(head)!=4:
            raise RuntimeError(p.stderr.read().decode(errors='replace'))
        reply=p.stdout.read(int.from_bytes(head,'big'))
        check(len(reply)==int.from_bytes(head,'big'),'private control framing')
        row=self.ctl[chr(body[0])]
        row[0]+=1
        row[1]+=len(raw)
        row[2]+=4+len(reply)
        return json.loads(reply)

    def leave(self,n,token):
        p=self.peers[n]
        self.receipts[n]=self.command(n,b'X'+u16(token))
        p.stdin.close()
        check(p.wait(timeout=10)==0 and not p.stderr.read(),'clean exit')
        p.stdout.close()
        p.stderr.close()

    def close(self):
        for edges in self.links.values():
            for s in edges.values():s.close()
        for p in self.peers.values():
            if p.poll() is None:
                p.kill()
                p.wait()
            for stream in (p.stdin,p.stdout,p.stderr):stream.close()

def audit(receipts,actions,assigned,parts):
    # Independent reconstruction from placement, not the peer implementation.
    topo={n:sorted(v for e in EDGES if n in e for v in e if v!=n) for n in NODES}
    actual={}; all_streams={}; shutdown=Counter()
    for n,obj in receipts.items():
        for direction,other,op,q,b in obj['events']:
            actual.setdefault((direction,n,other),[]).append([op,q,b])
            if op in ('X','K') and direction=='>':
                shutdown[q]+=b
        for key,d in obj['streams'].items():
            all_streams[key[0],n,int(key[1:])]=d
    check(len(all_streams)==4*len(EDGES),'both sides of every edge')
    sent=defaultdict(list)
    streams=defaultdict(hashlib.sha256)
    types=defaultdict(lambda:[0,0,0])
    by_edge=defaultdict(lambda:[0,0,0])
    stages=defaultdict(lambda:[0,0,0])
    ledger=[]
    def add(a,b,op,q,data=b''):
        frame=u16(len(data)+3)+op.encode()+u16(q)+data
        sent[a,b].append([op,q,len(frame)])
        streams[a,b].update(frame)
        for table,k in ((by_edge,f'{a}>{b}'),(types,op),(stages,phase)):
            table[k][0]+=1
            table[k][1]+=len(frame)
            if op=='D':table[k][2]+=len(data)

    def search(n,stack):
        stack=stack+[n]
        if idx in active.get(n,[]):
            return stack
        for v in topo[n]:
            if v in stack:continue
            add(n,v,'Q',q,sha(parts[idx])+u16(sum(1<<u for u in stack)))
            trail=search(v,stack)
            if trail:
                add(v,n,'H',q,one(trail[-1]))
                return trail
            add(v,n,'M',q)
        return None

    def retire(n,token):
        for v in topo.pop(n):
            add(n,v,'X',token)
            add(v,n,'K',token)
            topo[v].remove(n)
    active={n:list(slot) for n,slot in assigned.items()}
    for phase in PHASES:
        if phase=='after_exit':
            phase='retire'
            retire(1,65535)
            active.pop(1)
            phase='after_exit'
            check(sorted(set(i for indexes in active.values() for i in indexes))==list(range(12)),'recovery set')
        if phase=='after_repair':
            active[2]=list(assigned[1])
        start,reads=actions[phase]
        for q,key,actual_owner,size in reads:
            idx=[sha(b).hex() for b in parts].index(key)
            before=stages[phase].copy()
            trail=search(start,[])
            check(trail and len(trail)>=3 and trail[-1]==actual_owner and len(parts[idx])==size,'route')
            for a,b in zip(trail,trail[1:]):add(a,b,'G',q)
            for a,b in reversed(list(zip(trail,trail[1:]))):add(b,a,'D',q,parts[idx])
            m,total,body=[x-y for x,y in zip(stages[phase],before)]
            check(body==(len(trail)-1)*size,'payload conservation')
            ledger.append([q,phase,idx,trail,m,total,body])
    phase='shutdown'
    for n in list(topo):retire(n,0)
    check(shutdown=={65535:10,0:90},'closure frames')
    check(len(sent)==len(EDGES)*2,'all directions')
    for (a,b),trace in sent.items():
        check(trace==actual['>',a,b]==actual['<',b,a],'message records')
        check(streams[a,b].hexdigest()==all_streams['>',a,b]==all_streams['<',b,a],'paired wire streams')
    check(len(ledger)==44 and [r[0] for r in ledger]==list(range(1,45)),'exact piece requests')
    check({row[3][-1] for row in ledger if row[1]=='after_exit'}=={3,4},'two survivors')
    check(sum(row[3][-1]==2 for row in ledger if row[1]=='after_repair')==8,'replacement contributes')
    totals=[sum(r[i] for r in stages.values()) for i in range(3)]
    return dict(columns=['frames','wire_B','forwarded_content_B'],by_stage=stages,by_opcode=types,
        by_directed_edge=by_edge,total=totals,overhead_B=totals[1]-totals[2],
        ledger_columns=['query','stage','piece','successful_path','frames_including_probes','wire_B','forwarded_content_B'],
        queries=ledger,wire_sha256={f'{a}>{b}':h.hexdigest() for (a,b),h in streams.items()})

def run(path):
    spec,wire,bodies,parts=fixture(path)
    assigned=placements()
    pin=bytes.fromhex(spec['commitment_sha512'])
    actions={}
    full=[]
    with tempfile.TemporaryDirectory(prefix='.run-',dir=HERE) as wd:
        peers=Harness(wd)
        try:
            peers.start()
            for n in NODES:
                reply=peers.command(n,initialize(n,assigned,parts,pin,wire))
                check(reply==dict(neighbors=sorted(peers.links[n]),holdings=len(assigned[n]),map_entries=4 if n>=8 else 0,repair_count=8 if n==2 else 0),'bootstrap')
            qid=1
            def request(phase,n,op,requested,detail=b''):
                nonlocal qid
                obj=peers.command(n,op+u16(qid)+detail)
                reads=obj.pop('reads')
                check([r[1] for r in reads]==[sha(parts[i]).hex() for i in requested],'on-demand plan')
                actions[phase]=(n,reads)
                qid+=len(reads)
                if op==b'F':
                    check(obj['roots']==dict(model=spec['model_root'],environment=spec['environment_closure'],pin=pin.hex()),'roots')
                    check(obj['members']=={k:sha(b).hex() for k,b in bodies.items()},'all files')
                    check(obj['ordered']==EXPECTED and obj['rechecked']==12,'complete')
                    full.append(obj)
                return obj
            sample=request('range',8,b'P',[6,7],b'\x08base.bin'+u32(16378)+u32(13))
            check(sample==dict(size=13,sha256=sha(bodies['base.bin'][16378:16391]).hex()),'range slice')
            request('finish',8,b'F',[i for i in range(12) if i not in (6,7)])
            peers.leave(1,65535)
            request('after_exit',9,b'F',range(12))
            repaired=request('repair',2,b'R',assigned[1])
            check(repaired['holdings']==sorted(sha(parts[i]).hex() for i in assigned[1]),'replacement verified')
            request('after_repair',10,b'F',range(12))
            for n in NODES:
                if n!=1:peers.leave(n,0)
            check(len(full)==3 and full[0]==full[1]==full[2],'cross-process comparison')
            bill=audit(peers.receipts,actions,assigned,parts)
        finally:
            peers.close()
    return dict(scope='local AF_UNIX socketpairs; single in-flight lookup; public TCV1 fixture',
      vector_sha256=VECTOR_SHA,links=EDGES,clean_processes=len(peers.receipts),assigned_pieces=assigned,
      initial_replica_B=sum(len(parts[i]) for indexes in assigned.values() for i in indexes),
      per_piece_B=list(map(len,parts)),distinct_body_B=sum(map(len,parts)),piece_digest=[sha(b).hex() for b in parts],
      prepared_readers=3,manifest_B_each=len(wire),commitment_B_each=len(pin),repair_list_B=len(assigned[1])*34,
      checked_full_readers=[8,9,10],checked_full_result=full[0],base_range=sample,
      control_columns=['calls','to_workers_B','from_workers_B'],control_pipes=peers.ctl,
      delivery_B={k:sum(r[3] for r in a[1]) for k,a in actions.items()},peer_wire=bill)

if __name__=='__main__':
    args=sys.argv[1:]
    check(len(args)<=1,'optional argument is a local vector449.json')
    print(json.dumps(run(Path(args[0]) if args else HERE.parent/'work449/vector449.json'),sort_keys=True,indent=2))
