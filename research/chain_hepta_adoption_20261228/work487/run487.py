"""Fetch real fixture bytes from distinct processes and pass the received pieces to a new store."""
from pathlib import Path
from collections import Counter
import base64
import hashlib
import json
import runpy
import struct
import subprocess
import sys
import tempfile
import zlib

HERE=Path(__file__).resolve().parent
SW=HERE.parent/'work468/switch468.py'
SOLVER=HERE.parent/'work485/replica_deadline.py'
SUPPLY=HERE/'source487.py'
PY=[sys.executable,'-ISBO']
HEADER=struct.Struct('>cBHI')
SENDERS=[(1400000,10000)]*2+[(800000,10000)]*2
POOL=(1500000,5000)
SHARED=[0,0,1,1]
def check(ok,reason):
    if not ok:
        raise ValueError(reason)
def h(data): return hashlib.sha256(data).digest()
def program(script,cwd,args,data=b''):
    p=subprocess.run(PY+[str(script)]+args,input=data,cwd=cwd,check=True,
                     capture_output=True,timeout=20)
    return json.loads(p.stdout)

class Line:
    def __init__(self,folder):
        self.p=subprocess.Popen(PY+[str(SUPPLY),'serve'],cwd=folder,stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.tx=hashlib.sha256()
        self.rx=hashlib.sha256()
        self.events=[]
    def send(self,op,w,mask):
        self.key=op,w,mask
        req=HEADER.pack(op,w,mask,0)
        self.tx.update(req)
        self.p.stdin.write(req)
        self.p.stdin.flush()
    def read(self):
        op,w,mask=self.key
        head=self.p.stdout.read(HEADER.size)
        code,i,k,n=HEADER.unpack(head)
        check((code,i,k)==({b'I':b'L',b'G':b'D',b'X':b'K'}[op],w,mask),'reply header')
        body=self.p.stdout.read(n)
        check(len(body)==n,'body length')
        self.rx.update(head+body)
        self.events.append([op.decode(),w,mask,n])
        return body
    def close(self,w):
        self.send(b'X',w,0)
        check(self.read()==b'','departure')
        extra,out=self.p.communicate(timeout=10)
        check(not extra and self.p.returncode==0,'provider exit')
        end=json.loads(out)
        check(self.tx.hexdigest()==end['received'] and self.rx.hexdigest()==end['sent'],'duplex transcript')
        check(end['calls']==len(self.events) and end['request_B']==8*len(self.events) and
              end['response_B']==sum(8+e[3] for e in self.events),'duplex accounting')
        return dict(events=self.events,receipt=end)
    def cleanup(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        for stream in (self.p.stdin,self.p.stdout,self.p.stderr):
            stream.close()

def inventory(live,w):
    for j,link in live.items():
        link.send(b'I',w,0)
    rosters={}
    for j,link in live.items():
        listing=link.read()
        values=list(struct.iter_unpack('>32sH',listing))
        check(values==sorted(set(values)) and len(values)<=16,'inventory order')
        rosters[j]=values
    return rosters

def schedule(planner,v,missing,unit,rosters,pooled,w):
    ids=[i for i in missing if v['refs'][i][0]==unit]
    masks=[sum(1<<j for j,r in rosters.items() if (v['refs'][i][1],unit) in r) for i in ids]
    owners=SHARED if pooled else list(range(4))
    delay,assignment,cert=planner(unit,HEADER.size,SENDERS,[POOL]*(max(owners)+1),
                                  owners,[(masks,len(ids))])
    row,=assignment
    check(sorted(k for k,_ in row)==list(range(len(ids))),'one sender per identity')
    assign=dict(row)
    senders=[assign[k] for k in range(len(ids))]
    check(all(mask>>j & 1 for mask,j in zip(masks,senders)),'eligibility')
    return dict(round=w,version=v['name'],unit=unit,ids=ids,masks=masks,senders=senders,
                owners=owners,deadline_ns=delay,certificate=cert)

def fetch(live,rosters,plan,v,cache):
    # One fixed-size selector per active supplier. Issue all selectors before draining data.
    batches={}
    for i,j in zip(plan['ids'],plan['senders']):
        size,digest=v['refs'][i]
        position=rosters[j].index((digest,size))
        batches.setdefault(j,[]).append((position,i))
    for j,parts in batches.items():
        live[j].send(b'G',plan['round'],sum(1<<r for r,i in parts))
    for j,parts in batches.items():
        answer=live[j].read()
        at=0
        for _,i in sorted(parts):
            n,digest=v['refs'][i]
            b=answer[at:at+n]
            check(len(b)==n and h(b)==digest and i not in cache,'unique delivery')
            cache[i]=b
            at+=n
        check(at==len(answer),'response boundary')

def pack(wire,expected,cache):
    check(set(expected)==set(cache),'exact missing set')
    raw=(b'LAB1'+struct.pack('>I',len(wire))+wire+struct.pack('>H',sum(1<<i for i in expected))
         +b''.join(cache[i] for i in sorted(cache)))
    return base64.b64encode(zlib.compress(raw,9))+b'\n'

def scenario(case,planner,decode):
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        folder=Path(tmp)
        sink=folder/'sink'
        seed=program(SUPPLY,folder,['seed'])
        check(sorted(p.name for p in sink.iterdir())==['A.tcv','B.tcv'],'receiver starts with manifests only')
        manifests={k:decode((sink/(k+'.tcv')).read_bytes()) for k in 'AB'}
        lines={}
        traces={}
        records=[]
        plans=[]
        def call(cmd,*args,data=b''):
            item=program(SW,sink,[cmd,'db',*args],data)
            records.append([cmd,list(args),item])
            return item
        def dispatch(version,refs,unit,rosters,w,issued=True):
            decision=schedule(planner,version,refs,unit,rosters,case!='independent',w)
            plans.append(dict(decision,issued=issued))
            if issued:
                fetch(live,rosters,decision,version,cache)
            return decision
        def leave(j,w):
            traces[j]=live.pop(j).close(w)
        try:
            for j in range(4):
                lines[j]=Line(folder/str(j))
            live=dict(lines)
            check(len({link.p.pid for link in live.values()})==4,'separate provider processes')
            call('init')
            a=manifests['A']
            cache={}
            rosters=inventory(live,1)
            for unit,w in [(16384,2),(1,3)]:
                dispatch(a,range(12),unit,rosters,w)
            call('publish','0','first',data=pack(a['wire'],range(12),cache))
            cache.clear()
            old=call('read')
            check(old['proof']['outer']==a['id'].hex(),'resident A')
            call('hold','old')
            b=manifests['B']
            missing=[i for i,ref in enumerate(b['refs']) if ref not in a['refs']]
            check(missing==[3,7] and all(b['refs'][i][0]==16384 for i in missing),'delta derived from resident A')
            rosters=inventory(live,4)
            if case=='departure':
                preview=dispatch(b,missing,16384,rosters,5,False)
                check(2 in preview['senders'],'departing supplier selected')
                leave(2,6)
                rosters=inventory(live,7)
            dispatch(b,missing,16384,rosters,8)
            call('publish','1','next',data=pack(b['wire'],missing,cache))
            cache.clear()
            call('hold','new')
            call('read')
            for j in sorted(live):
                leave(j,9)
            call('rollback','2','back')
            call('gc')
            call('finish','new')
            call('gc')
            call('finish','old')
            call('read')
        finally:
            for proc in lines.values():
                proc.cleanup()
        totals=Counter()
        for r in traces.values():
            for op,w,mask,n in r['events']:
                totals['request_B']+=8
                totals['response_B']+=8+n
                totals['requests']+=1
                if op=='G':
                    totals['payload_B']+=n
                    totals['data_batches']+=1
                    totals['pieces']+=bin(mask).count('1')
                if op=='I':
                    totals['inventory_B']+=n
        totals['total_B']=totals['request_B']+totals['response_B']
        return dict(seed=seed,traces=traces,plans=plans,operations=records,totals=totals)

def main():
    pins={}
    for path,expected in [(SW,'d0a5f7f47295a292d6b4f3e13f29c535df5a89e6ac51ce53de509d42c27fe9f8'),
            (SOLVER,'3f16846c8a5d58bd8c894cae8944575a4fb923fa3f6b2684bd4c6048284156c2'),
            (SOLVER.with_name('grouped_delivery.py'),'26b62b766c015b731561c73498a488053d469307a7eac0caab9fe69f09618d43')]:
        check(h(path.read_bytes()).hex()==expected,'fixed dependency')
        pins[path.name]=expected
    for path in (Path(__file__),SUPPLY):
        pins[path.name]=h(path.read_bytes()).hex()
    solver=runpy.run_path(str(SOLVER))['plan']
    decode=runpy.run_path(str(SW))['decode']
    cases={k:scenario(k,solver,decode) for k in ('independent','shared','departure')}
    print(json.dumps(dict(schema='replica-delivery-1',pins=pins,senders=SENDERS,pool=POOL,
                          owners=SHARED,reply_header_B=HEADER.size,cases=cases),
                     sort_keys=True,separators=(',',':')))

if __name__=='__main__':
    main()
