"""Separate two-directory replay. No imports from the worker, no network calls."""
from pathlib import Path
import base64
import hashlib
import json
import sqlite3
import struct
import subprocess
import sys
import tempfile
import zlib

HERE=Path(__file__).resolve().parent
TOOL=HERE/'switch468.py'
PINS=('d0a5f7f47295a292d6b4f3e13f29c535df5a89e6ac51ce53de509d42c27fe9f8',
      'f3ef7d7e96d151e68d22f9e8e8172067c4e4f8472e478e87802013cb7aead909')
SIZE=[16384,16384,1]*4
NAMES=['libraries.bin','runtime.bin','base.bin','tokenizer.bin']


def h(b):
    return hashlib.sha256(b).hexdigest()


def check(ok,step):
    if not ok:
        raise ValueError(step)


def read_packet(line,proof,ix):
    compressed=base64.b64decode(line,validate=True)
    raw=zlib.decompress(compressed)
    check(raw[:8]==struct.pack('>4sI',b'LAB1',2413),'transport')
    w=raw[8:2421]
    check(w[:8]==struct.pack('>4sI',b'TCV1',527) and w[535:539]==struct.pack('>I',488),'TCV1')
    check(h(w)==proof['wire'] and hashlib.sha512(b'TRNM/Cell/CompleteVersion/v1\0'+w).hexdigest()==proof['outer'],'version')
    check(h(b'trnm.cell-model-release-root.v1\0'+w[8:535])==proof['model'],'model')
    check(h(b'trnm.cell-dependency-closure.v1\0'+w[539:1027])==proof['env'],'environment')
    check(w[1027:1029]==b'\0\4','members')
    table={}
    for k in range(4):
        start=1033+346*k
        row=w[start:start+342]
        check(w[start-4:start]==struct.pack('>I',342) and row[:4]==b'TCM1','TCM1')
        tree_id=h(b'trnm.cell-manifest.v1\0'+row)
        index=proof['members'].index(row[194:226].hex())
        check(struct.unpack('>Q',row[186:194])==(32769,) and row[226:234]==struct.pack('>II',16384,3),'file length')
        parts=[struct.unpack_from('>I32s',row,234+36*t) for t in range(3)]
        check([n for n,_ in parts]==SIZE[:3],'piece lengths')
        table[tree_id]=(index,[d.hex() for _,d in parts])
    check(list(table)==sorted(table) and {i for i,_ in table.values()}==set(range(4)),'manifest mapping')
    ids=[d for i,parts in sorted(table.values()) for d in parts]
    check(int.from_bytes(raw[2421:2423],'big')==sum(2**i for i in ix),'bit mask')
    payload=raw[2423:]
    data={}
    pos=0
    for i in ix:
        part=payload[pos:pos+SIZE[i]]
        check(h(part)==ids[i],'piece')
        data[ids[i]]=part
        pos+=SIZE[i]
    check(len(payload)==pos and len(data)==len(ix),'extent')
    return w,table,ids,data,dict(raw_B=len(raw),raw_sha256=h(raw),payload_B=pos,
                                zlib_B=len(compressed),base64_chars=len(line))


def stock(root):
    db=sqlite3.connect((root.resolve()/'store.db').as_uri()+'?mode=ro',uri=True)
    try:
        rows=dict(db.execute('SELECT hex(digest),body FROM chunk'))
        linked={d.lower():n for d,n in db.execute('SELECT hex(digest),count(*) FROM part GROUP BY digest')}
        check(set(linked)=={h(b) for b in rows.values()}=={k.lower() for k in rows},'reachable chunks')
        check(not db.execute('PRAGMA foreign_key_check').fetchall(),'foreign key state')
        history=[(s,v.lower()) for s,v in db.execute('SELECT seq,hex(version) FROM log ORDER BY seq')]
        return {k.lower():v for k,v in rows.items()},linked,history
    finally:
        db.close()


def compare_public(wire,table,data):
    root=HERE.parent
    ref=json.loads((root/'work449/vector449.json').read_bytes())
    check(wire==zlib.decompress(base64.b64decode(ref['wire_zlib_b64'])),'reference wire')
    files=[]
    for i,name in enumerate(NAMES):
        body=(root/'work449'/name).read_bytes()
        manifest,=[k for k,(j,_) in table.items() if i==j]
        hashes=table[manifest][1]
        check(body==b''.join(data[k] for k in hashes),'reference payload')
        files.append((manifest,h(body),hashes))
    a=json.loads((root/'work457/results457.json').read_bytes())['assembly']
    for slot in (1,2,3):
        for mode in ('install','read'):
            r=json.loads((root/'work450'/('%s-%d.json'%(mode,slot))).read_bytes())['replica']
            check(r['version']==a['version'] and r['ordered_payload_sha256']==a['ordered_payload_sha256'],'prior versions')
            check([(t['manifest'],t['payload'],t['chunks']) for t in r['files']]==files,'prior file pins')


def verify(cross):
    demo=(HERE/'results468.json').read_bytes()
    check((h(TOOL.read_bytes()),h(demo))==PINS,'worker and demo')
    results=json.loads(demo)
    a,b=results['versions']['A'],results['versions']['B']
    check(results['children']==sum(results['child_calls'].values())==21,'demo children')
    check(results['while_uncommitted']==results['after_precommit_exit']==dict(results['installed'],held=['A']),'not yet committed')
    check(results['after_postcommit_exit']['seq']==2 and results['after_rollback']['seq']==3,'boundaries')
    check(a['env']!=b['env'] and a['model']!=b['model'],'both closures changed')
    calls=[]
    with tempfile.TemporaryDirectory(prefix='staged-',dir='.') as tmp:
        source,dest=Path(tmp)/'s',Path(tmp)/'d'
        def call(action,*args,send=b''):
            p=subprocess.run([sys.executable,'-ISBO',str(TOOL),action,*map(str,args)],
                             input=send,stdout=subprocess.PIPE,check=True,timeout=30)
            check(p.stdout.count(b'\n')==1 and len(p.stdout)<9000,'bounded reply')
            calls.append(action)
            if action in ('bundle','export'):
                return p.stdout.strip()
            return json.loads(p.stdout)
        for site in (source,dest):
            check(call('init',site)['seq']==0,'initial epoch')
        fa,fb=call('bundle','A'),call('bundle','B')
        check(call('publish',source,0,'sa',send=fa)['proof']==a,'source A')
        first=call('export',source)
        aw,at,ak,ad,a_size=read_packet(first,a,list(range(12)))
        check(first==fa and len(ad)==12,'source A bytes')
        if cross:
            compare_public(aw,at,ad)
        check(call('publish',dest,0,'da',send=first)['proof']==a,'receive A')
        ar=call('hold',dest,'observer-a')
        check(call('publish',source,1,'sb',send=fb)['proof']==b,'source B')
        bw,bt,bk,bd,b_size=read_packet(fb,b,list(range(12)))
        partial=call('export',source,'--delta')
        dw,dt,dk,dd,d_size=read_packet(partial,b,[3,7])
        check((bw,bt,bk)==(dw,dt,dk) and {i for i,(x,y) in enumerate(zip(ak,bk)) if x!=y}=={3,7},'B parts')
        check({k for k in bd if k not in ad}==set(dd),'new keys')
        received=call('publish',dest,1,'db',send=partial)
        check(received['proof']==b and received['provided_B']==32768 and received['provided_chunks']==2,'received delta')
        after=call('finish',dest,'observer-a')
        check(ar['outer']==a['outer'] and after==dict(epoch=1,seen_head=2,proof=a),'A survives B')
        active=call('gc',dest)
        check(active['dropped_B']==0 and active['state']['held']==[] and active['state']['rollback']=='A','rollback alone protects A')
        combined,counts,history=stock(dest)
        check(combined=={**ad,**dd} and set(combined)==set(ak+bk),'CAS after switch')
        check(all(counts[k]==(ak+bk).count(k) for k in counts),'exact incoming references')
        check(call('export',dest)==fb,'regenerated full B at receiver')
        br=call('hold',dest,'observer-b')
        rolled=call('rollback',dest,2,'dc')
        check(rolled['proof']==a and rolled['provided_B']==0,'no redownload')
        limited=call('gc',dest)
        check(limited['dropped_B']==0 and limited['state']['held']==['B'] and limited['state']['rollback'] is None,'B lease alone')
        old=call('finish',dest,'observer-b')
        check(br['outer']==b['outer'] and old==dict(epoch=2,seen_head=3,proof=b),'B survives A')
        reclaimed=call('gc',dest)
        check(reclaimed['dropped_B']==32768 and reclaimed['dropped_chunks']==2,'eligible release')
        final=call('read',dest)
        check(final['proof']==a and final['state']==results['final'],'same head as demo')
        check(not call('publish',dest,1,'db',send=partial)['applied'],'replay')
        check(call('export',dest)==fa and call('read',source)['proof']==b,'separate stores')
        live,remaining,log=stock(dest)
        check(live==ad and all(n==1 for n in remaining.values()),'only A remains')
        check(log==[(1,a['outer']),(2,b['outer']),(3,a['outer'])] and log[:2]==history,'history preserved')
        return dict(schema='two-directory-tcv1-lab',commands=len(calls),steps=calls,source_head='B',
                    receiver_head='A',shared_members=len(at.keys()&bt.keys()),
                    shared_raw_files=len(set(a['members'])&set(b['members'])),
                    shared_chunks=len(set(ak)&set(bk)),shared_B=sum(len(ad[k]) for k in ad.keys()&bd.keys()),
                    new_chunk_indices=[3,7],retention_tests=['rollback-only','reader-only'],
                    distinct_chunks_before_after=[len(combined),len(live)],historical_selections=len(log),
                    envelopes={'first':a_size,'second_full':b_size,'second_delta':d_size},
                    forward_payload_B=a_size['payload_B']+d_size['payload_B'],
                    forward_raw_B=a_size['raw_B']+d_size['raw_B'],
                    forward_ascii_before_newlines=a_size['base64_chars']+d_size['base64_chars'])

if __name__=='__main__':
    check(sys.argv[1:] in ([],['--cross']),'optional --cross')
    print(json.dumps(verify(bool(sys.argv[1:])),sort_keys=True,indent=2))
