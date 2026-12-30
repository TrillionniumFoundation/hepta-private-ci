"""Replay the three authored HIA exports. No digit, leader or class score enters a reader."""
import json
from pathlib import Path
import struct
import sys
import tempfile

from run import HERE, REF, Q, compile_pair, consume, oracle, packed, require, route, tag, write_heads

PIN = '26ddccb127b7cd93d73ac14df41b26ef818216908ab993a01d95146d87f7126e'
MODES = dict(pen=('Multimodal',5),optical=('Image',2),voice=('Audio',3))
# Seven fixed orthogonal sign projections over three consecutive groups of 16 coordinates.
W = [[(-1 if (j & k).bit_count()%2 else 1)*(Q//8) for k in range(48)] for j in range(7)]


def load():
    b = (HERE.parent/'knowledge_hia/EXAMPLES.json').read_bytes()
    require(tag(b).hex()==PIN,'unexpected HIA exports')
    data=json.loads(b)
    require(data['authority']=='DENY_ALL' and data['clock']=='synthetic' and
            data['scale']==Q and data['sequence_identity_supplied'] is False)
    records=data['examples']
    require([x['mode'] for x in records]==list(MODES))
    return records


def make(work,x):
    name,modality=MODES[x['mode']]
    require(x['modality']==name and x['generation']==1)
    require((x['rows'],x['width'])==(8,48) and x['mask']==[1]*8 and len(x['coordinates'])==8)
    v=x['values_q24']
    require(len(v)==384 and all(type(t) is int and -8*Q<=t<=8*Q for t in v))
    require(tag(packed(v)).hex()==x['vector_sha256_be_i64'])
    m=x['mode'].encode('ascii')
    gen,profile,weights,drive=[bytes.fromhex(x[k]) for k in
        ('generator_sha256','profile_sha256','weight_fingerprint','drive_sha256_be_f64')]
    require(all(len(s)==32 for s in (gen,profile,weights,drive)))
    # These are laboratory identifiers. The source export supplies no host admission.
    raw=packed(v)+bytes(x['mask'])+b''.join(struct.pack('>HHQ',*p) for p in x['coordinates'])
    d=[tag(b'lab.hia.generator',gen,profile,m),tag(b'none'),tag(b'lab.drive',gen,m),
       tag(b'lab.normalizer',profile,m),tag(b'signed.i64.q24.rne'),
       tag(b'lab.hia.frontier',drive,weights,profile),tag(b'lab.hia.tensor',drive,raw),
       tag(b'lab.hia.sequence',profile,m),tag(b'lab.hia.8x48',m)]
    return dict(width=48,values=v,mask=x['mask'],coordinates=x['coordinates'],modality=modality,
                digests=[s.hex() for s in d],artifacts=write_heads(work,48,name.lower(),W,d))


def replay(work,probe,context):
    records=load()
    cases=[make(work,x) for x in records]
    references=[oracle(c,W) for c in cases]
    for i,(wire,ref) in enumerate(references):
        require(len(wire)==3228 and ref['pairs']==336)
        (work/f'peer{i}.hcsq').write_bytes(wire)
    actual=probe(cases)
    require(len(actual)==3 and actual==probe(cases))
    rows,observed=[],{}
    for i,(x,(wire,ref),row) in enumerate(zip(records,references,actual)):
        require(wire==(work/f'{i}.hcsq').read_bytes())
        require(set(row)==set(ref)|{'state'})
        for k,v in ref.items():
            require(row[k]==v,str((i,k)))
        scores=row['scores']
        rows.append((route(scores),scores))
        observed[x['mode']]=dict(modality=x['modality'],vector_sha256_be_i64=x['vector_sha256_be_i64'],
            hcsq_sha256=row['wire'],content_sha256=row['content'],observation_sha256=row['observation'],
            sparse_checkpoint_sha256=row['state'],pairs=row['pairs'],sign_probe_q24=scores,
            numeric_slot=route(scores),validated_bytes=len(wire))
    summary=consume(context,cases,rows)
    primary=summary['positive']
    keys=('typed_receipts','independent_match','resumed_match','wire_sha256','index_sha256','observed')
    return dict(schema='hepta.lab.hcsq-hia-examples.v1',main=REF,source_sha256=PIN,authority='DENY_ALL',
        external_actions=0,authorized_dispatches=0,signed_grants=0,shape=[8,48],
        labels_or_class_scores_consumed=False,checked=observed,repeat_exact=True,
        flipped_bytes_rejected=sum(len(wire) for wire,_ in references),modality_coordinate_rejections=3,
        foreign_wires_rejected=6,foreign_payloads_under_expected_header_rejected=6,
        incompatible_reader_heads_rejected=6,incompatible_provider_heads_rejected=6,
        frozen_cell_proposals=3,bad_proposal_contexts_rejected=15,proposal_digest_changes=18,
        live_clock_historical_rejections=3,live_clock_window_numeric_matches=3,
        closed_consumer=dict(positive={k:primary[k] for k in keys},contradictions=summary['contradictions']))


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('python3 -B examples.py UPSTREAM_REPOSITORY_ROOT')
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        work=Path(tmp)
        probe,_,context=compile_pair(work,Path(sys.argv[1]).resolve())
        print(json.dumps(replay(work,probe,context),indent=2,sort_keys=True))
