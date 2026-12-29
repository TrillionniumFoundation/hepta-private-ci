"""Read the nine captured records. No database writes, machine access or substitute receipts."""
import base64
from collections import Counter
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import runpy
import struct
import zlib

ROOT = Path(__file__).resolve().parent
DRIVER = ROOT.parent / 'work468' / 'switch468.py'
PROGRAM = 'ffc7dbb7a7199803a5a78b7e977106682b49723acd3c69441233c0a2f4952f4a'
ENGINE = 'd0a5f7f47295a292d6b4f3e13f29c535df5a89e6ac51ce53de509d42c27fe9f8'
PLAN = 'e306e61bba28c7b4049c189c4a629d098ae9a50f3f927ebf120189d245e60bdd'
RECORDS = '1c4e2c8916b8f1b620e2e3136dc7b5bc159bb24349fac7612a577ec6aa1c8e10'
WIRE = {'A':'cec5a9f5ec7e4120dd6d9e7c6426539848229b3e160b09d1593e27b2576d18bb',
        'B':'38334f5136b90226088c43fbb62a97fbe4eccd38ce5677a44e99639bfcfbf485'}
NODES = (1,2,3)
ORDER = {1:(1,2,3),2:(3,2,1)}
def sha(b):
    return hashlib.sha256(b).hexdigest()

def check(value,label):
    if not value:
        raise ValueError(label)

def canonical(item):
    return json.dumps(item,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def records():
    raw={(w,n):(ROOT/('cell474w%dn%d.b64'%(w,n))).read_bytes() for w in (1,2,3) for n in NODES}
    check(sha(b''.join(raw.values()))==RECORDS,'receipt set')
    rows={}
    for (w,n),b in raw.items():
        text=zlib.decompress(base64.b64decode(b,validate=True))
        r=json.loads(text)
        check(canonical(r)==text and b==b.strip(),'exact receipt bytes')
        check(set(r)=={'phase','node','program','driver','python','time','previous','events','received'},'schema')
        check([r['phase'],r['node'],r['program'],r['driver']]==[w,n,PROGRAM,ENGINE],'deployment')
        check(r['previous']==(sha(raw[w-1,n]) if w>1 else None),'prior receipt bytes')
        stamp=datetime.fromisoformat(r['time'])
        check(stamp.utcoffset()==timedelta(0),'UTC timestamp')
        if w>1:
            prev=rows[w-1,n]
            check(prev['python']==r['python'] and stamp>datetime.fromisoformat(prev['time']),'within-device order')
        rows[w,n]=r
    return raw,rows

def references():
    # Reconstruct the fixture, using only the pinned TCV1 encoder from the research driver.
    encode=runpy.run_path(str(DRIVER))['encode']
    v={}
    for name in 'AB':
        members=[bytes((seed+(i%251))%256 for i in range(32769)) for seed in (11,12,21,22)]
        if name=='B':
            members[1]=bytes([61])*16384+members[1][16384:]
            members[2]=members[2][:16384]+bytes([62])*16384+members[2][-1:]
        chunks=[file[i:i+16384] for file in members for i in (0,16384,32768)]
        check(len(set(chunks))==12,'twelve pieces')
        wire=encode(name,members)
        check(len(wire)==2413 and sha(wire)==WIRE[name] and wire[:4]==b'TCV1','pinned TCV1')
        model_len=int.from_bytes(wire[4:8],'big')
        model=wire[8:8+model_len]
        pos=8+model_len
        env_len=int.from_bytes(wire[pos:pos+4],'big')
        env=wire[pos+4:pos+4+env_len]
        check(model[:4]==b'TMR1' and env[:4]==b'TCD1','version components')
        identity=dict(name=name,wire=sha(wire),members=list(map(sha,members)),
            env=sha(b'trnm.cell-dependency-closure.v1\0'+env),
            model=sha(b'trnm.cell-model-release-root.v1\0'+model),
            outer=hashlib.sha512(b'TRNM/Cell/CompleteVersion/v1\0'+wire).hexdigest(),
            pieces=len(chunks),payload_B=sum(map(len,members)),ordered_sha256=sha(b''.join(members)))
        keep=[i for i,piece in enumerate(chunks) if name=='A' or piece not in v['A']['chunks']]
        check(keep==(list(range(12)) if name=='A' else [3,7]),'delivery selection')
        supplied=b''.join(chunks[i] for i in keep)
        body=b'LAB1'+struct.pack('>I',len(wire))+wire+struct.pack('>H',sum(1<<i for i in keep))+supplied
        zipped=zlib.compress(body,9)
        text=base64.b64encode(zipped)
        frame=dict(content=sha(text),length=len(text),encoded_B=len(zipped),decoded_B=len(body))
        v[name]=dict(proof=identity,first_half=sha(b''.join(members[:2])),chunks=chunks,
            supplied=len(supplied),count=len(keep),frame=frame)
    common=set(v['A']['chunks'])&set(v['B']['chunks'])
    check((len(common),sum(map(len,common)))==(10,98308),'shared payload')
    return v

def expected(v):
    # Independent reference counts from sets of bytes; no database or switch operations invoked.
    def state(seq,resident='',held='',previous=None):
        pieces=[b for key in resident for b in v[key]['chunks']]
        return dict(seq=seq,receipts=seq,head=[None,'A','B','A'][seq],rollback=previous,
                    resident=list(resident),held=list(held),references=len(pieces),
                    chunks=len(set(pieces)),payload_B=sum(map(len,set(pieces))))
    def read(s):
        return ['read',[],dict(state=s,proof=v[s['head']]['proof'])]
    def initial(s,label):
        name=s['head']
        active=v[name]
        return ['publish',[str(s['seq']-1),label],dict(state=s,proof=active['proof'],applied=True,
                                        provided_B=active['supplied'],provided_chunks=active['count'])]
    def lease(name,label,num):
        a=v[name]
        return ['hold',[label],dict(epoch=num,version=name,outer=a['proof']['outer'],first_half=a['first_half'])]
    def release(name,label,num):
        return ['finish',[label],dict(epoch=num,proof=v[name]['proof'],seen_head=3)]
    def repeat(s,kind,label):
        return [kind,[str(s['seq']-1),label],dict(applied=False,original_seq=s['seq'],
                        original_outer=v[s['head']]['proof']['outer'],state=s)]
    def collect(before,after):
        return ['gc',[],dict(state=after,dropped_chunks=before['chunks']-after['chunks'],
                            dropped_B=before['payload_B']-after['payload_B'])]
    a=state(1,'A')
    pinned_a=state(1,'A','A')
    b=state(2,'AB','A','A')
    both=state(2,'AB','AB','A')
    back=state(3,'AB','AB')
    only_a=state(3,'A','A')
    final=state(3,'A')
    rollback=['rollback',['2','back'],dict(applied=True,provided_B=0,provided_chunks=0,
                                          proof=v['A']['proof'],state=back)]
    return {1:[['init',[],state(0)],initial(a,'first'),read(a),lease('A','old',1),
               ['export',[],v['A']['frame']]],
            2:[read(pinned_a),initial(b,'upgrade'),lease('B','new',2),repeat(both,'publish','upgrade'),
               read(both),['export',['--delta'],v['B']['frame']]],
            3:[read(both),rollback,collect(back,back),release('B','new',2),collect(back,only_a),
               release('A','old',1),repeat(final,'rollback','back'),read(final)]}

def main():
    check(sha((ROOT/'PLAN474.md').read_bytes())==PLAN,'plan')
    check(sha((ROOT/'field474.py').read_bytes())==PROGRAM and sha(DRIVER.read_bytes())==ENGINE,'programs')
    raw,rows=records()
    reference=references()
    target=expected(reference)
    commands=Counter()
    proof_counts=Counter()
    machines={}
    for n in NODES:
        tally=Counter()
        for w in (1,2,3):
            events=rows[w,n]['events']
            check(len(events)==len(target[w]),'wave length')
            for i,entry in enumerate(events):
                check(canonical(entry)==canonical(target[w][i]),'wave %d node %d event %d'%(w,n,i+1))
                cmd,args,out=entry
                commands[cmd]+=1
                if 'proof' in out:
                    proof_counts[out['proof']['name']]+=1
                if 'applied' in out:
                    tally['committed' if out['applied'] else 'repeated']+=1
                if cmd=='gc':
                    tally['reclaimed_payload_B']+=out['dropped_B']
                    tally['reclaimed_pieces']+=out['dropped_chunks']
        check(rows[3,n]['received'] is None,'rollback is local')
        machines[n]=dict(python=rows[3,n]['python'],actions=dict(tally),
            receipt_sha256=[sha(raw[w,n]) for w in (1,2,3)],final=rows[3,n]['events'][-1][2]['state'])
    transfers=[]
    counts=Counter()
    routing={}
    for w,route in ORDER.items():
        name='AB'[w-1]
        prev=reference[name]['frame']
        publish_total=0
        for pos,n in enumerate(route):
            r=rows[w,n]
            check(r['received']==prev,'predecessor export')
            prev=r['events'][-1][2]
            check(prev==r['received'],'same local export')
            publish=r['events'][1][2]
            check(publish['applied'] and publish['provided_B']+2413+10==prev['decoded_B'],'payload accounting')
            check(prev['length']==4*((prev['encoded_B']+2)//3),'base64')
            cost=dict(payload_B=publish['provided_B'],provided_pieces=publish['provided_chunks'],
                      lab1_B=prev['decoded_B'],zlib_B=prev['encoded_B'],base64_B=prev['length'])
            transfers.append(cost)
            counts.update(cost)
            publish_total+=publish['provided_B']
        routing[name]=dict(receivers=route,each=transfers[-1],content_sha256=prev['content'],payload_B=publish_total)
    e=rows[3,1]['events']
    result=dict(schema='tcv1-handoff-v1',record_files=len(raw),record_bytes=sum(map(len,raw.values())),
      predecessor_links=len(raw)-len(NODES),commands=dict(commands),command_count=sum(commands.values()),
      whole_proof_fields=dict(proof_counts),machines=machines,routes=routing,
      receiver_ingress=dict(counts),logical_inputs=len(transfers),forwarded_edges=len(transfers)-len(ORDER),
      snapshots=dict(before_rollback=e[0][2]['state'],first_gc=e[2][2],second_gc=e[4][2]),
      aggregate=dict(sum_of_node_peaks_payload_B=sum(rows[3,n]['events'][0][2]['state']['payload_B'] for n in NODES),
           final_payload_B=sum(m['final']['payload_B'] for m in machines.values()),
           recovered_payload_B=sum(m['actions']['reclaimed_payload_B'] for m in machines.values())),
      rerouted_export_after_timeout_in_receipt_count=False,
      transport_overhead_measured=False,independent_operators_proven=False,global_atomic_cutover=False)
    print(json.dumps(result,indent=2,sort_keys=True))
if __name__=='__main__':
    main()
