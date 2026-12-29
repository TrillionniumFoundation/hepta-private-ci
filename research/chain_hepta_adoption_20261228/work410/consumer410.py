"""One receiver. Only directory, descriptor, trusted identities and incremental replies."""
from pathlib import Path
import base64,json,runpy,hashlib,sys,struct,datetime,time
P=Path(__file__).resolve().parent
path=P/'responses'
plan=runpy.run_path(str(P/'requests410.py'))
view=runpy.run_path(str(P/'reader408.py'))
check,sha=plan["ck"],plan["sha"]
def stat(b):return dict(bytes=len(b),sha256=sha(b))
def persist(file,data):
    f=path/file
    if not f.exists():
        with f.open("xb")as h:h.write(data)
    check(f.read_bytes()==data,'immutable response')
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def same(s,expected):
    check(sha(s.frame)==expected['checkpoint'] and sha(s.hidden)==expected['hidden'] and sha(s.visible)==expected['visible'],'complete state')
    check((s.micros,s.sequence)==(expected['micros'],expected['sequence']),'event identity')
def main(active):
    pins=json.loads((P/'pins408.json').read_bytes())
    r=plan['receiver']((path/'index.bin').read_bytes(),plan['KEY'])
    reader=view['Reader'].from_receiver(r,pins['size'],pins['expected_sha256'],pins['pin'],pins['frame_sha256'])
    events=[]
    held=[]
    intervals=[]
    rlog=[]
    for i in range(4):
        start=now()
        queries=plan['ask'](r,i)
        for role,q in queries.items():
            name=str(i+1)+role+'.req'
            if active:persist(name,q)
            check((path/name).read_bytes()==q,'planned request')
        if active:
            print('REQUEST',i+1,''.join(sorted(queries)),flush=True)
            check(input().strip()=='ready','signal')
        before=r.ledger.copy()
        prev=reader.current()
        for role,q in queries.items():
            name=str(i+1)+role
            data=json.loads((path/(name+'.json')).read_bytes())
            host,record=data['provider'],data['reply']
            frame=base64.b64decode(data['encoded'],validate=True)
            check(host['query']==sha(q) and host['role']==role and host['sequence']==i+1,'sender')
            check(host['module']==sha((P/'stripe409.py').read_bytes()),'module')
            check(host['package']==record['package']['sha256'] and record['request']==stat(q) and
                  record['response']==stat(frame) and record['mask']==int.from_bytes(q[-4:],'big'),'reply source')
            check(reader.current() is prev,'old snapshot readable')
            if active:persist(name+'.reply',frame)
            check(frame==(path/(name+'.reply')).read_bytes(),'reply')
            r.accept(frame,q)
        check(reader.current() is prev and not reader.complete,'stage before switching')
        t=time.monotonic_ns()
        s=reader.switch(i+1)
        dt=time.monotonic_ns()-t
        same(s,pins['frames'][i])
        check(reader.current() is s,'published state')
        held.append(s)
        for old,a in zip(held,pins['frames']):same(old,a)
        check(bool(r.missing(0,r.size))==(i<3),'partial progress')
        if not i:
            head=r.read(0,922)
            fmt,n,b=struct.unpack_from('>4sIH',head)
            offsets=struct.unpack_from('>4I',head,10+b)
            check((fmt,n,b)==(b'HRS1',4,896) and offsets[0]==0 and [922+v for v in offsets[1:]]+[r.size]==plan['ENDS'],'index offsets')
        diff={k:v-before[k]for k,v in r.ledger.items()}
        check(diff['new_share_B']==diff['payload_B'],'no duplicate shares')
        events.append(dict(sequence=i+1,roles=sorted(queries),bytes=diff,cumulative=r.ledger.copy(),
                           retained=len(held),time=s.micros,read=s.read_bytes,reused=s.reused_sequence,
                           frame=sha(s.frame),hidden=sha(s.hidden),visible=sha(s.visible)))
        intervals.append(dict(sent_after=start,loaded=now(),switch_ns=dt))
        if active:print("ACCEPTED",i+1,diff['payload_B'],s.read_bytes,flush=True)
    check(reader.verify_all()==pins["expected_sha256"] and reader.complete,'whole archive')
    for seq in (1,3,2,4):
        same(reader.load(seq),pins['frames'][seq-1])
        check(reader.current() is held[-1],'read-only')
    check(reader.switch(2).frame==held[1].frame and reader.switch(4).frame==held[3].frame,'retained versions')
    check(sum(q['bytes']['wire_B'] for q in events)==r.ledger['wire_B'],'wire')
    result=dict(steps=events,ledger=r.ledger,archive=r.total_sha256,
          directory_bytes=(path/'index.bin').stat().st_size,fixture_descriptor_bytes=(P/'pins408.json').stat().st_size,
          final_sequence=reader.current().sequence)
    out=json.dumps(result,indent=2,sort_keys=True)+'\n'
    if active:
        persist("run410.json",out.encode())
        persist("observed410.json",(json.dumps(intervals,indent=2)+'\n').encode())
        print("DONE",r.ledger,flush=True)
    else:print(out,end='')
if __name__=='__main__':main(sys.argv[1:]==['--live'])
