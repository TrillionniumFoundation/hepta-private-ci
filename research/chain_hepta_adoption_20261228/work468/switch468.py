"""A fixed, synthetic two-version TCV1 exercise. Standard library, Python 3.9+."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import os
import sqlite3
import struct
import subprocess
import sys
import tempfile
import zlib

NAMES = (b'libraries.bin', b'runtime.bin', b'base.bin', b'tokenizer.json')
SIZES = (16384, 16384, 1)
WIRE = {'A':'cec5a9f5ec7e4120dd6d9e7c6426539848229b3e160b09d1593e27b2576d18bb',
        'B':'38334f5136b90226088c43fbb62a97fbe4eccd38ce5677a44e99639bfcfbf485'}
A_COMMIT = ('2f621eadf542b1f8d67945509ea24582b7ce43abcc1d6c79041f4b243b2fd696'
            '7ec3776ad389193194362b974e7ba10eee9a6eb11431f30263d0d022cfad5959')
MISSING = (3,7)  # Zero-based chunk numbers in logical file order, new in B.
SELF = Path(__file__).resolve()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).digest()


def label(domain, data):
    return sha(b'trnm.cell-'+domain+b'.v1\0'+data)


def commitment(wire):
    return hashlib.sha512(b'TRNM/Cell/CompleteVersion/v1\0'+wire).digest()


def frame(data):
    return struct.pack('>I',len(data))+data


def context(runtime):
    family = b'complete-version-test'
    return bytes([len(family)])+family+b''.join(bytes([j])*32 for j in range(1,5))+runtime


def example(name):
    """Only the demo/controller calls this. The receiver never generates payloads."""
    bodies=[]
    for j,seed in enumerate((11,12,21,22)):
        cycle=bytes((seed+k)%256 for k in range(251))
        body=(cycle*131)[:32769]
        if name=='B' and j in (1,2):
            i=(j-1)*16384
            body=body[:i]+bytes([60+j])*16384+body[i+16384:]
        bodies.append(body)
    return bodies


def encode(name,bodies):
    """Encode the fixed two graphs, no lineage or active router."""
    need(name in WIRE and len(bodies)==4,'fixture domain')
    manifests={}
    def component(first,rt):
        ctx=context(rt)
        nodes=[]
        ids=[]
        for i in (first,first+1):
            b=bodies[i]
            need(len(b)==32769,'whole length')
            chunks=[b[:16384],b[16384:32768],b[32768:]]
            raw=(b'TCM1'+ctx+struct.pack('>Q32sII',len(b),sha(b),16384,3)
                 +b''.join(struct.pack('>I32s',len(p),sha(p)) for p in chunks))
            key=label(b'manifest',raw)
            manifests[key]=raw
            ids.append(key)
            role=(6,6,1,2)[i]
            edges=((),(0,),(1,),())[i]
            nodes.append(struct.pack('>H',len(NAMES[i]))+NAMES[i]+
                         struct.pack('>B32s32sQH',role,key,sha(b),len(b),len(edges))+
                         b''.join(struct.pack('>H',n) for n in edges))
        environment=first==0
        generation=(1 if environment else 2)+int(name=='B')
        roster=b'TCR1'+ctx+struct.pack('>I',2)+b''.join(sorted(ids))
        return (b'TCD1'+struct.pack('>Q',generation)+bytes([6 if environment else 7])*32+
                frame(roster)+struct.pack('>HHH',1,int(environment),2)+b''.join(nodes))
    env=component(0,bytes([5])*32)
    graph=component(2,label(b'dependency-closure',env))
    model=b'TMR1'+frame(graph)+label(b'model-router-roster',bytes(2))+bytes(1)
    return b'TCV1'+frame(model)+frame(env)+struct.pack('>H',4)+b''.join(frame(manifests[k]) for k in sorted(manifests))


class Reader:
    def __init__(self,b,magic):
        self.b=b
        self.at=0
        need(self.take(len(magic))==magic,'header')

    def take(self,n):
        r=self.b[self.at:self.at+n]
        need(len(r)==n,'length')
        self.at+=n
        return r

    def num(self,n):
        return int.from_bytes(self.take(n),'big')

    def sub(self):
        return self.take(self.num(4))

    def done(self):
        need(self.at==len(self.b),'boundary')


def decode(wire):
    """Decode only the two fixed layouts. Recompute membership in logical order."""
    name,=[n for n,p in WIRE.items() if sha(wire).hex()==p]
    version=commitment(wire)
    if name=='A':
        need(version.hex()==A_COMMIT,'public version identity')
    stream=Reader(wire,b'TCV1')
    model,env=stream.sub(),stream.sub()
    env_id=label(b'dependency-closure',env)
    mr=Reader(model,b'TMR1')
    graph=mr.sub()
    need(mr.take(33)==label(b'model-router-roster',bytes(2))+bytes(1),'router')
    mr.done()
    files=[]
    for start,block,ctx in ((0,env,context(bytes([5])*32)),(2,graph,context(env_id))):
        r=Reader(block,b'TCD1')
        need(r.num(8)==1+start//2+int(name=='B') and r.take(32)==bytes([6+start//2])*32,'version')
        roster=Reader(r.sub(),b'TCR1'+ctx)
        members=[roster.take(32) for _ in range(roster.num(4))]
        roster.done()
        need((r.num(2),r.num(2),r.num(2))==(1,1-start//2,2),'root')
        for i in (start,start+1):
            need(r.take(r.num(2))==NAMES[i] and r.num(1)==(6,6,1,2)[i],'member')
            key,whole=r.take(32),r.take(32)
            need(r.num(8)==32769,'file bytes')
            need([r.num(2) for _ in range(r.num(2))]==[[],[0],[1],[]][i],'dependencies')
            files.append((key,whole,ctx))
        r.done()
        need(members==sorted(f[0] for f in files[-2:]),'membership')
    need(stream.num(2)==len(set(f[0] for f in files))==4,'manifest count')
    chunks={}
    for key,whole,ctx in sorted(files):
        spec=stream.sub()
        need(label(b'manifest',spec)==key,'manifest ID')
        r=Reader(spec,b'TCM1'+ctx)
        need(r.num(8)==32769 and r.take(32)==whole and r.num(4)==16384 and r.num(4)==3,'file spec')
        items=[(r.num(4),r.take(32)) for _ in range(3)]
        need(tuple(n for n,_ in items)==SIZES,'chunk layout')
        r.done()
        chunks[key]=items
    stream.done()
    return dict(name=name,id=version,wire=wire,env=env_id,model=label(b'model-release-root',model),
                files=[(key,whole,chunks[key]) for key,whole,_ in files],
                refs=[item for key,_,_ in files for item in chunks[key]])


def packet(wire,bodies,delta=False):
    v=decode(wire)
    need(len(bodies)==4 and encode(v['name'],bodies)==wire,'roundtrip')
    need(not delta or v['name']=='B','A always sent whole')
    indices=MISSING if delta else range(12)
    parts=[bodies[i//3][(i%3)*16384:(1+i%3)*16384] for i in indices]
    raw=b'LAB1'+frame(wire)+struct.pack('>H',sum(1<<i for i in indices))+b''.join(parts)
    return base64.b64encode(zlib.compress(raw,9)).decode('ascii')


def unpack(text):
    r=Reader(zlib.decompress(base64.b64decode(text.strip(),validate=True)),b'LAB1')
    v=decode(r.sub())
    mask=r.num(2)
    ids=[i for i in range(12) if mask&(1<<i)]
    need(mask<4096 and (len(ids)==12 or (v['name']=='B' and tuple(ids)==MISSING)),'envelope')
    given={}
    for i in ids:
        n,h=v['refs'][i]
        b=r.take(n)
        need(sha(b)==h,'delivered chunk')
        given[h]=b
    r.done()
    return v,given


SCHEMA="""
BEGIN IMMEDIATE;
CREATE TABLE catalog(id BLOB PRIMARY KEY, wire BLOB NOT NULL);
CREATE TABLE chunk(digest BLOB PRIMARY KEY, body BLOB NOT NULL);
CREATE TABLE part(version BLOB REFERENCES catalog(id) ON DELETE CASCADE,
    ordinal INTEGER, digest BLOB NOT NULL REFERENCES chunk(digest), PRIMARY KEY(version,ordinal));
CREATE TABLE active(slot INTEGER PRIMARY KEY CHECK(slot=1), seq INTEGER NOT NULL,
    head BLOB REFERENCES catalog(id), previous BLOB REFERENCES catalog(id));
INSERT INTO active VALUES(1,0,NULL,NULL);
CREATE TABLE lease(token TEXT PRIMARY KEY, seq INTEGER NOT NULL, version BLOB NOT NULL REFERENCES catalog(id));
CREATE TABLE log(request TEXT PRIMARY KEY, kind TEXT NOT NULL,
    seq INTEGER UNIQUE NOT NULL, version BLOB NOT NULL);
COMMIT;
"""


def connect(root,create=False):
    if create:
        root.mkdir(mode=0o700)
    uri=(root.resolve()/'store.db').as_uri()+('?mode=rwc' if create else '?mode=rw')
    db=sqlite3.connect(uri,uri=True,isolation_level=None,timeout=5)
    if create:
        db.execute('PRAGMA journal_mode=WAL')
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA synchronous=FULL')
    for k,val in [('journal_mode','wal'),('foreign_keys',1),('synchronous',2)]:
        need(db.execute('PRAGMA '+k).fetchone()[0]==val,k)
    if create:
        db.executescript(SCHEMA)
    return db


def get(db,sql,*args):
    row=db.execute(sql,args).fetchone()
    need(row is not None,'missing row')
    return row


def view(db):
    return get(db,'SELECT seq,head,previous FROM active WHERE slot=1')


def selected(db,key):
    wire,=get(db,'SELECT wire FROM catalog WHERE id=?',key)
    v=decode(wire)
    need(v['id']==key,'catalog identity')
    return v


def fetch(db,v,ids=range(4)):
    bodies=[]
    for i in ids:
        _,whole,chunks=v['files'][i]
        parts=[]
        for j,(n,digest) in enumerate(chunks):
            h,b=get(db,'SELECT p.digest,c.body FROM part p JOIN chunk c ON p.digest=c.digest '
                       'WHERE p.version=? AND p.ordinal=?',v['id'],i*3+j)
            need(h==digest==sha(b) and len(b)==n,'stored piece')
            parts.append(b)
        body=b''.join(parts)
        need(len(body)==32769 and sha(body)==whole,'stored member')
        bodies.append(body)
    if len(bodies)==4:
        need(encode(v['name'],bodies)==v['wire'],'stored closure')
    return bodies


def measure(db):
    seq,current,previous=view(db)
    names={key:decode(wire)['name'] for key,wire in db.execute('SELECT id,wire FROM catalog')}
    refs=get(db,'SELECT count(*) FROM part')[0]
    count,size=get(db,'SELECT count(*),coalesce(sum(length(body)),0) FROM chunk')
    held=[names[k] for k, in db.execute('SELECT version FROM lease')]
    receipts=get(db,'SELECT count(*) FROM log')[0]
    need(refs==12*len(names) and seq==receipts,'inventory')
    return dict(seq=seq,head=names.get(current),rollback=names.get(previous),
                held=sorted(held),resident=sorted(names.values()),references=refs,
                chunks=count,payload_B=size,receipts=receipts)


def details(v,bodies):
    need(encode(v['name'],bodies)==v['wire'],'both halves')
    return dict(name=v['name'],outer=v['id'].hex(),wire=sha(v['wire']).hex(),
                model=v['model'].hex(),env=v['env'].hex(),pieces=12,
                payload_B=sum(map(len,bodies)),members=[sha(b).hex() for b in bodies],
                ordered_sha256=sha(b''.join(bodies)).hex())


def store(db,v,given):
    for h,b in given.items():
        db.execute('INSERT OR IGNORE INTO chunk VALUES(?,?)',(h,b))
        need(get(db,'SELECT body FROM chunk WHERE digest=?',h)==(b,),'CAS')
    db.execute('INSERT OR IGNORE INTO catalog VALUES(?,?)',(v['id'],v['wire']))
    for i,(_,h) in enumerate(v['refs']):
        db.execute('INSERT OR IGNORE INTO part VALUES(?,?,?)',(v['id'],i,h))


def change(db,prior,request,delivery,cut=None):
    kind='rollback' if delivery is None else 'publish'
    v,given=unpack(delivery) if delivery is not None else (None,{})
    db.execute('BEGIN IMMEDIATE')
    row=db.execute('SELECT kind,seq,version FROM log WHERE request=?',(request,)).fetchone()
    if row:
        op,seq,key=row
        need((op,seq)==(kind,prior+1) and (v is None or v['id']==key),'same request')
        return dict(applied=False,original_seq=seq,original_outer=key.hex(),state=measure(db))
    seq,head,previous=view(db)
    need(prior==seq,'expected epoch')
    if v is None:
        need(previous is not None,'rollback pin')
        key,keep=previous,None
    else:
        store(db,v,given)
        key,keep=v['id'],head
    actual=selected(db,key)
    proof=details(actual,fetch(db,actual))
    db.execute('UPDATE active SET seq=?,head=?,previous=? WHERE slot=1',(seq+1,key,keep))
    db.execute('INSERT INTO log VALUES(?,?,?,?)',(request,kind,seq+1,key))
    answer=dict(applied=True,provided_B=sum(map(len,given.values())),provided_chunks=len(given),
                proof=proof,state=measure(db))
    if cut:
        cut('before')
    db.commit()
    if cut:
        cut('after')
    return answer


def collect(db):
    db.execute('BEGIN IMMEDIATE')
    before=measure(db)
    db.execute('DELETE FROM catalog WHERE id NOT IN (SELECT head FROM active WHERE head IS NOT NULL '
               'UNION SELECT previous FROM active WHERE previous IS NOT NULL UNION SELECT version FROM lease)')
    db.execute('DELETE FROM chunk WHERE digest NOT IN (SELECT digest FROM part)')
    after=measure(db)
    need(not db.execute('PRAGMA foreign_key_check').fetchall(),'references')
    for key, in db.execute('SELECT id FROM catalog'):
        fetch(db,selected(db,key))
    return dict(dropped_chunks=before['chunks']-after['chunks'],
                dropped_B=before['payload_B']-after['payload_B'],state=after)


def hold(db,token):
    db.execute('BEGIN IMMEDIATE')
    epoch,key,_=view(db)
    v=selected(db,key)
    db.execute('INSERT INTO lease VALUES(?,?,?)',(token,epoch,key))
    db.commit()
    db.execute('BEGIN')
    env=fetch(db,v,(0,1))
    answer=dict(epoch=epoch,version=v['name'],outer=key.hex(),first_half=sha(b''.join(env)).hex())
    db.commit()
    return answer,env


def finish(db,token,env=None):
    db.execute('BEGIN')
    epoch,key=get(db,'SELECT seq,version FROM lease WHERE token=?',token)
    v=selected(db,key)
    bodies=fetch(db,v)
    if env is not None:
        need(env==bodies[:2],'same environment at both reads')
        bodies=env+bodies[2:]
    receipt=dict(epoch=epoch,proof=details(v,bodies),seen_head=measure(db)['seq'])
    db.commit()
    db.execute('BEGIN IMMEDIATE')
    need(db.execute('DELETE FROM lease WHERE token=? AND seq=? AND version=?',(token,epoch,key)).rowcount==1,
         'single lease release')
    return receipt


def operation(action,root,args,delivery=None,delta=False,cut=None):
    db=connect(root,action=='init')
    try:
        if action in ('publish','rollback'):
            need(len(args)==2 and (action=='rollback')==(delivery is None),'arguments')
            out=change(db,int(args[0]),args[1],delivery,cut)
        elif action=='gc':
            out=collect(db)
        elif action=='hold':
            out=hold(db,args[0])[0]
        elif action=='finish':
            out=finish(db,args[0])
        elif action in ('init','read','export'):
            db.execute('BEGIN')
            out=measure(db)
            if action!='init':
                v=selected(db,view(db)[1])
                bodies=fetch(db,v)
                if action=='export':
                    out=packet(v['wire'],bodies,delta)
                else:
                    out=dict(state=out,proof=details(v,bodies))
        else:
            raise ValueError('command')
        db.commit()
        return out
    finally:
        db.close()


def emit(value):
    line=value if isinstance(value,str) else json.dumps(value,sort_keys=True,separators=(',',':'))
    need(len(line.encode('ascii'))<8999,'stdout bound')
    print(line,flush=True)


def _child(role,root):
    """Private demo child. No service, signal or external process control."""
    root=Path(root)
    if role in ('A','B'):
        db=connect(root)
        try:
            pin,env=hold(db,role)
        finally:
            db.close()
        emit(pin)
        need(input()=='finish','reader rendezvous')
        db=connect(root)
        try:
            result=finish(db,role,env)
            db.commit()
        finally:
            db.close()
        emit(result)
    else:
        need(role in ('before','after'),'planned exit')
        def boundary(where):
            if where==role:
                emit({'reached':where})
                need(input()=='exit','writer rendezvous')
                os._exit(0)
        operation('publish',root,['1','upgrade'],input(),cut=boundary)


def demo():
    """Deterministic event order with two concurrent pin holders, no sleeps."""
    cmd=[sys.executable,'-ISBO']
    children=[]
    tally={}
    originals={}
    for name in ('A','B'):
        bodies=example(name)
        wire=encode(name,bodies)
        originals[name]=details(decode(wire),bodies)
    def make(n):
        b=example(n)
        return packet(encode(n,b),b,n=='B')
    full,delta=make('A'),make('B')
    with tempfile.TemporaryDirectory(prefix='tcv1-',dir='.') as folder:
        root=str(Path(folder).resolve()/'private')
        def count(k):
            tally[k]=tally.get(k,0)+1
        def job(action,*args,delivery=''):
            count(action)
            r=subprocess.run(cmd+[str(SELF),action,root,*args],text=True,
                             input=delivery,capture_output=True,timeout=30)
            if r.returncode:
                raise RuntimeError(r.stderr)
            return json.loads(r.stdout)
        def child(role):
            count('reader' if role in ('A','B') else 'writer_boundary')
            code="import runpy,sys; runpy.run_path(sys.argv[1])['_child'](*sys.argv[2:])"
            p=subprocess.Popen(cmd+['-c',code,str(SELF),role,root],text=True,
                               stdin=subprocess.PIPE,stdout=subprocess.PIPE)
            children.append(p)
            return p
        def stop(p,message):
            out,_=p.communicate(message+'\n',timeout=30)
            need(p.returncode==0,'normal child status')
            return json.loads(out) if out else None
        def fresh(n,epoch):
            r=job('read')
            need(r['proof']==originals[n] and r['state']['seq']==epoch,'cold read')
            return r['state']
        try:
            empty=job('init')
            need(empty['seq']==0,'fresh store')
            published=job('publish','0','first',delivery=full)
            need(published['proof']==originals['A'],'A published')
            first=fresh('A',1)
            ra=child('A')
            pin_a=json.loads(ra.stdout.readline())
            need((pin_a['epoch'],pin_a['version'])==(1,'A'),'first lease')
            for boundary in ('before','after'):
                w=child(boundary)
                w.stdin.write(delta+'\n')
                w.stdin.flush()
                need(json.loads(w.stdout.readline())=={'reached':boundary},'known boundary')
                if boundary=='before':
                    during=fresh('A',1)
                    need(during==dict(first,held=['A']),'nothing partially visible')
                need(stop(w,'exit') is None,'no application acknowledgement')
                if boundary=='before':
                    aborted=fresh('A',1)
                    need(aborted==during,'precommit exit')
                else:
                    second=fresh('B',2)
                    need(second['rollback']=='A' and second['held']==['A'],'commit')
            again=job('publish','1','upgrade',delivery=delta)
            need(not again['applied'] and again['state']==second,'lost acknowledgement')
            rb=child('B')
            pin_b=json.loads(rb.stdout.readline())
            need((pin_b['epoch'],pin_b['version'])==(2,'B'),'second lease')
            need(ra.poll() is None and rb.poll() is None and ra.pid!=rb.pid,'two live readers')
            kept=job('gc')
            need(kept['state']['held']==['A','B'] and kept['dropped_chunks']==0,'pinned')
            back=job('rollback','2','return')
            need(back['proof']==originals['A'] and back['provided_B']==0,'rollback without data')
            third=fresh('A',3)
            protected=job('gc')
            need(protected['state']==third and third['rollback'] is None,'lease alone retains B')
            done_b=stop(rb,'finish')
            freed=job('gc')
            need((freed['dropped_chunks'],freed['dropped_B'])==(2,32768),'unique chunks reclaimed')
            need(freed['state']['held']==['A'],'A reader still active')
            done_a=stop(ra,'finish')
            records=[]
            for pin,finish_record in ((pin_a,done_a),(pin_b,done_b)):
                k=pin['version']
                need(pin['outer']==originals[k]['outer'] and finish_record['proof']==originals[k],'pinned whole')
                need(finish_record['epoch']==pin['epoch'] and finish_record['seen_head']==3,'generation pinned')
                records.append([k,pin['epoch'],finish_record['seen_head'],pin['first_half'],finish_record['proof']['ordered_sha256']])
            final=fresh('A',3)
            need(final==dict(first,seq=3,receipts=3),'reclaimed inventory')
            for action,prior,request,payload,name in [('publish',0,'first',full,'A'),
                    ('publish',1,'upgrade',delta,'B'),('rollback',2,'return','','A')]:
                replay=job(action,str(prior),request,delivery=payload)
                need(replay==dict(applied=False,original_seq=prior+1,
                    original_outer=originals[name]['outer'],state=final),'receipt replay')
            need(fresh('A',3)==final,'no resurrection')
        finally:
            for p in children:
                if p.poll() is None:
                    p.stdin.close()
                    p.wait(timeout=30)
                p.stdout.close()
    return dict(schema='local-tcv1-switch-1',agent_sha256=sha(SELF.read_bytes()).hex(),
        versions=originals,version_wire_B=2413,logical_delta=dict(provided_B=32768,shared_B=98308,
            new_indices=list(MISSING),shared_chunks=10,wrapper_extra_B=10),
        settings=['WAL','FULL','foreign_keys'],child_calls=tally,children=sum(tally.values()),
        installed=first,while_uncommitted=during,after_precommit_exit=aborted,after_postcommit_exit=second,
        after_rollback=third,gc_during_b_lease=protected,gc_after_b_release=freed,
        held_readers=records,final=final,receipt_replays=4,network=False,model_execution=False,
        authority=False,production_custody=False)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',nargs='?',default='demo',choices=('demo','bundle','init','read','export',
                                                                  'publish','rollback','gc','hold','finish'))
    parser.add_argument('args',nargs='*')
    parser.add_argument('--delta',action='store_true')
    ns=parser.parse_args()
    a=ns.action
    expected={'demo':0,'publish':3,'rollback':3,'hold':2,'finish':2}.get(a,1)
    need(len(ns.args)==expected and (not ns.delta or a in ('bundle','export')),'argument count')
    if a=='demo':
        emit(demo())
    elif a=='bundle':
        n=ns.args[0]
        bodies=example(n)
        emit(packet(encode(n,bodies),bodies,ns.delta))
    else:
        delivery=input() if a=='publish' else None
        emit(operation(a,Path(ns.args[0]),ns.args[1:],delivery,ns.delta))


if __name__=='__main__':
    main()
