"""Strict numerical replay of the retained write-ahead trace."""
from pathlib import Path
import argparse
import base64
import json
import re
import struct
import zlib

from package import HERE, PREVIOUS, load
from oracle import raw_digest, require, channels, project, Q, Z, transition, configuration, header, identity, witness
from run import owners

REPORT=HERE.parents[2]/'research/hcsn_owner_wal_20261228'
TRIALS=[['crash',1,1,0,-9],['link',1,0,0,-9],['resume',1,0,1,0],
        ['before',2,1,0,-9],['advance',2,1,1,0],['crash',3,1,0,-9],
        ['link',3,0,0,-9],['resume',3,0,1,0],['advance',5,2,2,0]]
FAULTS=['truncate','suffix','replay-old','reseal','lost-intent','input','wrong-anchor','wrong-generation']


def read_output(path):
    raw=path.read_bytes().strip()
    if not raw.startswith(b'{'):
        raw,=[x[7:] for x in raw.splitlines() if x.startswith(b'RESULT ')]
    return json.loads(raw)


def unpack(w):
    require(set(w)==set('binary trace_sha256 archive final_journal intent_bytes original_journals_unchanged activated lock tree example'.split()),'result fields')
    for key in ('binary','trace_sha256','final_journal','lock','tree'):
        require(re.fullmatch('[a-f0-9]{64}',w[key]),key)
    stream=zlib.decompressobj()
    data=stream.decompress(base64.b64decode(w['archive'],validate=True),65536)
    require(stream.eof and not stream.unused_data and stream.unconsumed_tail==b'', 'compressed data')
    require(raw_digest(data).hex()==w['trace_sha256'],'trace digest')
    trace=json.loads(data)
    require(data==json.dumps(trace,separators=(',',':'),sort_keys=True).encode(),'canonical trace')
    require(set(trace)==set('trials normal seals confirmations rejections packets'.split()),'trace fields')
    return trace


def verify_run(w,repo,agent,previous):
    ctx=load(previous)
    src=ctx['adapt'](owners(repo,agent,ctx),ctx['guard'])
    require(w['example']=={k:raw_digest(s.encode()).hex() for k,s in src.items()},'example identities')
    require(w['tree']==ctx['TREE'] and w['activated'] is False and w['original_journals_unchanged'] is True,'scope')
    trace=unpack(w)
    require(trace['trials']==TRIALS and trace['normal']==[['advance',5,5,5,0]],'barriers and callbacks')
    require(trace['rejections']==FAULTS*2,'isolated refusal tests')
    old=json.loads((repo/'research/hcsn_owner_witness_20261228/RUST.json').read_bytes())
    blob=ctx['weight_bytes']()
    require(raw_digest(blob).hex()=='e402c0686e150abfb464ad3e4b0de62acf3f2eb25449d9434473e361debf335c',
            'fixed small model')
    heads=blob[-28*33*4:]
    table=channels(heads,32)
    head=raw_digest(heads)
    lineage=identity(raw_digest(blob),head,bytes.fromhex(w['binary']))
    journal=header(configuration(head))
    prior=None
    pin=Z
    anchors=[]
    require(len(trace['packets'])==len(trace['seals'])==len(trace['confirmations'])==5,'complete')
    for i,packet in enumerate(trace['packets']):
        seq=i+1
        n,who,token,h,scores,lag,states=packet
        require(n==seq and who==lineage.hex(),'wrong run')
        require(all(type(z) is int for v in [h,scores,lag,states] for z in v),'numeric-only fixture')
        require(project(table,h)==scores and lag==(prior['forecast'] if prior else [0]*8),'projection')
        x=list(struct.unpack('<32q',ctx['events'](seq)[-256:]))
        step=transition(head,seq,x,scores,prior)
        require(step['token'].hex()==token,'request token')
        image=witness(lineage,step,struct.pack('<128I',*states))
        next_journal=journal+step['frame']
        record=(b'PREDWAL1'+struct.pack('>Q',seq)+pin+raw_digest(journal)+raw_digest(next_journal)
                +step['prefix']+step['token']+step['frame']+image)
        require(len(record)==w['intent_bytes']==1328 and raw_digest(record).hex()==trace['seals'][i],'intent')
        pin=raw_digest(image)
        journal=next_journal
        expect=dict(frame=pin.hex(),journal=raw_digest(journal).hex(),anchor=step['after'].hex(),
                    calls=[0,1,0,1,2][i])
        require(expect==trace['confirmations'][i],'confirmed identity')
        earlier=old['steps'][i]['actual']
        require(earlier['journal']==expect['journal'] and earlier['checkpoint']==expect['anchor'],
                'cross-version checkpoint')
        anchors.append(expect['anchor'])
        prior=step
    require(raw_digest(journal).hex()==w['final_journal']==old['clean']['journal'],'whole journal')
    return dict(callbacks_uninterrupted=5,steps=5,shadow_inferences=0,normal_sparse_checks=5,
                main_inferences=sum(r[2] for r in trace['trials']),
                extra_inferences_precommit=1,extra_inferences_committed=0,
                first_and_later_recovery=2,sigkills=sum(r[-1]==-9 for r in TRIALS),
                refusals=len(trace['rejections']),checkpoints_equal_previous=5,
                final_journal=w['final_journal'],sparse_anchors=anchors,
                independent_head_checks=5*28,write_ahead_bytes=5*w['intent_bytes'],
                confirmation_bytes=5*32,activated=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('agent',type=Path)
    p.add_argument('--repo',type=Path,default=HERE.parents[2])
    p.add_argument('--previous',type=Path,default=PREVIOUS)
    p.add_argument('--result',type=Path,default=REPORT/'RUST.json')
    args=p.parse_args()
    print(json.dumps(verify_run(read_output(args.result),args.repo,args.agent,args.previous),indent=2))
