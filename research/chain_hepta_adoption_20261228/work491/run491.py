"""One actual variable-size request round per version, with all payloads staged before release."""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from pathlib import Path
from threading import Barrier
import hashlib
import json
import runpy
import struct
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'work487'
SW=HERE.parent/'work468/switch468.py'
SUPPLY=HERE/'supply491.py'
PY=[sys.executable,'-ISBO']
HEADER=struct.Struct('>cBHI')
def require(v,why):
    if not v: raise ValueError(why)
def sha(b): return hashlib.sha256(b).hexdigest()
def wire(x): return json.dumps(x,sort_keys=True,separators=(',',':')).encode()

class Peer:
    def __init__(self,folder):
        self.p=subprocess.Popen(PY+[str(SUPPLY)],cwd=folder,stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.sent=hashlib.sha256()
        self.received=hashlib.sha256()
        self.events=[]
    def put(self,b):
        self.p.stdin.write(b)
        self.p.stdin.flush()
        self.sent.update(b)
    def get(self,n):
        b=self.p.stdout.read(n)
        require(len(b)==n,'short read')
        self.received.update(b)
        return b
    def send(self,cmd,round_id,bits):
        self.req=cmd,round_id,bits
        self.put(HEADER.pack(cmd,round_id,bits,0))
    def read(self):
        cmd,stage,bits=self.req
        typ,i,j,size=HEADER.unpack(self.get(8))
        require((typ,i,j)==({b'I':b'L',b'G':b'D',b'X':b'K'}[cmd],stage,bits),'request identity')
        answer=self.get(size)
        self.events.append([cmd.decode(),stage,bits,size])
        return answer
    def done(self,stage):
        self.send(b'X',stage,0)
        require(self.read()==b'','exit')
        extra,receipt=self.p.communicate(timeout=10)
        require(not extra and self.p.returncode==0,'normal exit')
        r=json.loads(receipt)
        require(r['received']==self.sent.hexdigest() and r['sent']==self.received.hexdigest(),'stream bytes')
        return dict(receipt=r,events=self.events)
    def close(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            self.p.wait(timeout=10)
        for s in (self.p.stdin,self.p.stdout,self.p.stderr): s.close()

def collect(live,rosters,plan,version):
    ids=plan['ids']
    w=plan['round']
    batches={}
    for i,j in zip(ids,plan['assignment']):
        n,h=version['refs'][i]
        position=rosters[j].index((h,n))
        batches.setdefault(j,[]).append((position,i))
    jobs=sorted(batches)
    phases=[]
    for j in jobs:
        live[j].send(b'G',w,sum(1<<index for index,i in batches[j]))
        phases.append('G')
    for j in jobs:
        require(live[j].get(1)==b'Y','prepared')
        phases.append('Y')
    # Each supplier has its selected bytes in memory and waits for a release.
    start=Barrier(len(jobs)+1,timeout=10)
    def drain(j):
        start.wait()
        return live[j].read()
    with ThreadPoolExecutor(max_workers=len(jobs)) as workers:
        futures={j:workers.submit(drain,j) for j in jobs}
        for j in jobs:
            live[j].put(b'T')
            phases.append('T')
        start.wait()
        answers={j:futures[j].result(timeout=10) for j in jobs}
    material={}
    for j in jobs:
        phases.append('D')
        offset=0
        for slot,i in sorted(batches[j]):
            n,key=version['refs'][i]
            part=answers[j][offset:offset+n]
            require(i not in material and len(part)==n and hashlib.sha256(part).digest()==key,'delivered piece')
            offset+=n
            material[i]=part
        require(offset==len(answers[j]),'reply boundary')
    require(set(ids)==set(material),'exact missing set')
    plan['barrier']={'peers':jobs,'stages':''.join(phases)}
    return material

def execute(label,env,previous,solve,decode):
    program=env['program']
    with tempfile.TemporaryDirectory(dir=HERE) as d:
        path=Path(d)
        sink=path/'sink'
        seed=program(PREV/'source487.py',path,['seed'])
        require(seed==previous['seed'] and sorted(p.name for p in sink.iterdir())==['A.tcv','B.tcv'],'same seed')
        a,b=[decode((sink/(k+'.tcv')).read_bytes()) for k in 'AB']
        owners=env['SHARED'] if label!='independent' else list(range(4))
        stores={}
        traces={}
        decisions=[]
        operations=[]
        def call(cmd,*args,data=b''):
            r=program(SW,sink,[cmd,'db',*args],data)
            operations.append([cmd,list(args),r])
            return r
        def decide(v,missing,rosters,w,issue):
            sizes=[v['refs'][i][0] for i in missing]
            masks=[sum(1<<j for j,r in rosters.items() if (v['refs'][i][1],v['refs'][i][0]) in r) for i in missing]
            plan=solve(sizes,masks,env['SENDERS'],[env['POOL']]*(max(owners)+1),owners,8)
            plan.update(ids=missing,round=w,version=v['name'],issued=issue)
            decisions.append(plan)
            if not issue:
                require(2 in plan['assignment'],'withdrawal was relevant')
                return
            parts=collect(live,rosters,plan,v)
            return env['pack'](v['wire'],missing,parts)
        try:
            for j in range(4): stores[j]=Peer(path/str(j))
            require(len({s.p.pid for s in stores.values()})==4,'process count')
            live=dict(stores)
            call('init')
            catalog=env['inventory'](live,1)
            call('publish','0','first',data=decide(a,list(range(12)),catalog,2,True))
            require(call('read')['proof']['outer']==a['id'].hex(),'head')
            call('hold','old')
            missing=[i for i,p in enumerate(b['refs']) if p not in a['refs']]
            catalog=env['inventory'](live,4)
            if label=='departure':
                decide(b,missing,catalog,5,False)
                traces[2]=live.pop(2).done(6)
                catalog=env['inventory'](live,7)
            call('publish','1','next',data=decide(b,missing,catalog,8,True))
            call('hold','new')
            call('read')
            for j in sorted(live): traces[j]=live[j].done(9)
            call('rollback','2','back')
            call('gc')
            call('finish','new')
            call('gc')
            call('finish','old')
            call('read')
        finally:
            for p in stores.values(): p.close()
        require(wire(operations)==wire(previous['operations']),'unchanged publication, references, and recovery')
        keys=('request_B','response_B')
        counters={k:sum(traces[j]['receipt'][k] for j in traces) for k in keys}
        return dict(seed=seed,owners=owners,plans=decisions,operations_sha256=sha(wire(operations)),
                    streams=traces,operations=len(operations),byte_counts=counters)

def main():
    pins={}
    for path,pin in [(PREV/'source487.py','653c6748c1541a3c44087e750d882d92df42a0dd17cf1b6dff0c70281412a7fa'),
        (PREV/'run487.py','3a8636140c963cdc47cf366df6796b3bd3bd3f5467b425cd77c2c770b0dc2760'),
        (PREV/'receipt487.json','9d56eec5dd3d35f6125db0b7784c81d3f404688c3c7a8424dadffa1302af911d'),
        (SW,'d0a5f7f47295a292d6b4f3e13f29c535df5a89e6ac51ce53de509d42c27fe9f8')]:
        require(sha(path.read_bytes())==pin,path.name)
        pins[path.name]=pin
    for name in ('run491.py','supply491.py','mixed491.py'):
        pins[name]=sha((HERE/name).read_bytes())
    env=runpy.run_path(str(PREV/'run487.py'))
    prev=json.loads((PREV/'receipt487.json').read_bytes())
    solve=runpy.run_path(str(HERE/'mixed491.py'))['solve']
    decode=runpy.run_path(str(SW))['decode']
    cases={k:execute(k,env,prev['cases'][k],solve,decode) for k in ('independent','shared','departure')}
    print(wire(dict(schema='one-mixed-batch-1',cases=cases,pins=pins)).decode())

if __name__=='__main__':
    main()
