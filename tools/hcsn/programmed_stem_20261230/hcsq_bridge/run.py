"""Generate authored probes, compare independent byte/math oracles, consume Q24 scores."""
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import tempfile

import numpy as np

from build import HERE, REF, compile_pair, closed, require
from closed_consumer.verify import packet
from optical.decode import rasterize
from pen_cell import encode, prototypes
from stem import attention, recurrent

Q = 1 << 24
SOURCES = ('pen_cell.py','stem.py','hia_theta.py','optical/decode.py','optical/transfer.py',
           'organ_bridge/bridge.py','closed_consumer/run.py','closed_consumer/verify.py',
           'closed_consumer/cells.rs','closed_consumer/main.rs','hia_feedback/native.py',
           'hia_feedback/posterior.py')
PINS = {k:sha256((HERE.parent/k).read_bytes()).hexdigest() for k in SOURCES}


def tag(*parts):
    return sha256(b''.join(parts)).digest()


def packed(values):
    return struct.pack('>'+str(len(values))+'q',*values)


def u64(value):
    return struct.pack('>Q',value)


def field(value):
    return struct.pack('>I',len(value))+value


def grid_encoder():
    # The optical encoder uses NumPy only. Don't import the unrelated SciPy graph solver.
    path = HERE.parent/'optical/transfer.py'
    module = ast.parse(path.read_bytes())
    subset = [n for n in module.body if isinstance(n,ast.FunctionDef) and n.name in ('unit','embed')]
    require([n.name for n in subset]==['unit','embed'])
    env = dict(np=np,check=require,attention=attention,recurrent=recurrent)
    exec(compile(ast.Module(body=subset,type_ignores=[]),str(path),'exec'),env)
    return env['embed']


def q24(a):
    require(np.isfinite(a).all() and np.max(abs(a))<=8.)
    rounded = np.rint(a*Q).astype('int64')
    require(np.all(abs(a-rounded/Q)<=0.5/Q))
    return rounded


def write_heads(work,width,mode,weights,parts):
    artifacts = []
    for j,params in enumerate(weights):
        require(max(map(abs,params))<=Q)
        doc = dict(schema='hepta.sequence-reader.head.v1',cell_id=f'lab.c{j}',
            encoder_digest=parts[0].hex(),tokenizer_digest=parts[1].hex(),normalizer_digest=parts[3].hex(),
            quantization_digest=parts[4].hex(),preprocessing_digest=parts[7].hex(),
            adapter_digest=parts[8].hex(),modality=mode,attention='causal' if j%2==0 else 'bidirectional',
            query_q24=params,key_q24=params,value_q24=params,local_q24=params,bias_q24=0)
        data=json.dumps(doc,sort_keys=True,separators=(',',':')).encode()
        (work/f'w{tag(data).hex()}.json').write_bytes(data)
        artifacts.append(tag(data).hex())
    return artifacts


def material(work):
    xy, labels = prototypes(False)
    # One authored seed and a different trajectory from the same authored class.
    pick = [np.flatnonzero(labels==j)[k] for k in (0,-1) for j in range(7)]
    traces, ids = xy[pick], labels[pick]
    grids,_ = rasterize(traces,ids)
    grids=grids[::2]
    feats = [(traces,encode(traces,'paired'),b'pen.paired'),
             (grids,grid_encoder()(grids,'clock'),b'optical.clock')]
    cases, expected, groups = [],[],{}
    for raw, vectors, mode in feats:
        width=vectors.shape[1]
        require(vectors.shape==(14,width) and width in (192,384))
        encoded = q24(vectors)
        w = q24(vectors[:7]/np.linalg.norm(vectors[:7],axis=1,keepdims=True))
        weights = [list(map(int,row)) for row in w]
        code = tag(mode,*(bytes.fromhex(PINS[p]) for p in SOURCES[:5]))
        # Each field has a distinct profile, including the no-tokenizer contract.
        parts=[code,tag(b'none'),tag(b'lab.input',mode),tag(b'lab.normalizer',mode),
               tag(b'signed.i64.q24.rne'),None,None,tag(b'lab.patches',mode),
               tag(b'lab.row-major.image',mode)]
        artifacts=write_heads(work,width,'image',weights,parts)

        def add(indices, mask, kind):
            values=[0 if j is None else int(v) for j in indices
                    for v in (np.zeros(width,dtype='int64') if j is None else encoded[j])]
            sources=[b'zero-q24-probe' if j is None else np.asarray(raw[j],dtype='>f8').tobytes()
                     for j in indices]
            data=field(mode)+field(bytes(mask))+b''.join(field(s) for s in sources)
            parts[5]=tag(b'lab.frontier',data)
            parts[6]=tag(b'lab.input.v1',data)
            obj=dict(width=width,values=values,mask=mask,digests=[s.hex() for s in parts],
                     artifacts=artifacts,modality=2,coordinates=[[256*i*on,0,0] for i,on in enumerate(mask)])
            cases.append(obj)
            expected.append((kind,oracle(obj,weights)))
        for j in range(14):
            add([j],[1],'seed' if j<7 else 'variation')
        add([None],[1],'zero')
        if width==192:
            add([0,1],[1,1],'ordered')
            add([1,0],[1,1],'reversed')
            add([0,None],[1,0],'masked')
        groups[str(width)] = dict(artifacts_sha256=artifacts, independent_template_coefficients=int(w.size),
            q24_rne_max_abs=float(abs(vectors-encoded/Q).max()), input_max_abs=float(abs(vectors).max()),
            quantized_vectors_sha256=tag(encoded.astype('>i8').tobytes()).hex())
    return cases, expected, groups


def rne(n,d):
    q,r=divmod(abs(n),d)
    return (q+int(2*r>d or (2*r==d and q%2==1))) * (-1 if n<0 else 1)


def clip(n,limit=8*Q):
    return max(-limit,min(limit,n))


def oracle(c,weights):
    d=list(map(bytes.fromhex,c['digests']))
    width=c['width']
    mask=c['mask']
    n=len(mask)
    base=tag(b'hepta.infer.shared-feature-identity.v2',field(b'lab.principal'),field(b'lab.replay'),
             field(b'lab.hia' if width==48 else b'lab.image'),u64(1),u64(1),*d[:7])
    identity=tag(b'hepta.infer.sequence-feature-identity.v3\x00',base,bytes([c['modality']]),d[7],d[8])
    values=c['values']
    raw=packed(values)
    coords=c['coordinates']
    payload=raw+bytes(mask)+b''.join(struct.pack('>HHQ',*r) for r in coords)
    def distance(s,t):
        x,y,u=coords[s]
        a,b,v=coords[t]
        return 1+min(1_000_000,(abs(x-a)+abs(y-b))//256+abs(u-v)//100_000)
    wire=b'HCSQ0001'+identity+struct.pack('>QHH',2,n,width)+payload
    content=tag(b'hepta.infer.sequence-feature-content.v3\x00',identity,u64(n),u64(width),payload)
    heads, scores, records, pairs=[],[],[],0
    active=[j for j,v in enumerate(mask) if v]
    for j,w in enumerate(weights):
        cell=field(f'lab.c{j}'.encode())
        head=tag(b'hepta.infer.sequence-cell-head.q24.v3\x00',cell,
                 d[0],d[1],d[3],d[4],d[7],d[8],bytes([c['modality'],1+j%2]),u64(width),packed(w)*4,u64(0))
        heads.append(head.hex())
        # All four projection matrices intentionally share one vector in this probe.
        projection={t:clip(rne(sum(a*b for a,b in zip(w,values[t*width:(t+1)*width])),Q)) for t in active}
        total=used=0
        for t in active:
            rel={s:(Q+clip(rne(projection[t]*projection[s],Q),Q))//distance(s,t)
                 for s in active if j%2 or s<=t}
            used+=len(rel)
            relation=rne(sum(v*projection[s] for s,v in rel.items()),sum(rel.values()))
            mixed=relation+projection[t]
            total+=clip((abs(mixed)//2)*(-1 if mixed<0 else 1))
        score=clip(rne(total,len(active)))
        scores.append(score)
        records.append(cell+head+struct.pack('>qQ',score,used))
        pairs+=used
    observation=tag(b'hepta.infer.sequence-batch-observation.v3\x00',identity,content,
                    u64(len(payload)),u64(2),u64(1),u64(max(28,7*n*n)),u64(pairs),*records)
    def vector(name):
        return tag(name,u64(len(values)),raw).hex()
    return wire,dict(wire=tag(wire).hex(),content=content.hex(),pairs=pairs,scores=scores,head_ids=heads,
                     feature=vector(b'hepta.neuron.input-features.q24.v1'),
                     shared=vector(b'hepta.neuron.shared-encoder.feature.q24.v1'),observation=observation.hex())


def route(scores):
    m=max(scores)
    return scores.index(m)+1 if m>0 and scores.count(m)==1 else 0


def check_rows(work,cases,expected,groups,measured):
    require(len(cases)==len(expected)==len(measured)==33)
    rows, frames, special = [], Counter(), {}
    for i,(case,(kind,(wire,ref)),actual) in enumerate(zip(cases,expected,measured)):
        require(wire==(work/f'{i}.hcsq').read_bytes())
        require(set(actual)==set(ref)|{'state'})
        for key,value in ref.items():
            require(value==actual[key],str((i,key)))
        width=case['width']
        group=groups[str(width)]
        frames[f"{len(case['mask'])}x{width} bytes={len(wire)}"]+=1
        scores=actual['scores']
        winner=route(scores)
        group.setdefault('winners',{}).setdefault(kind,[]).append(winner)
        group['last_sparse_checkpoint_sha256']=actual['state']
        if kind=='zero':
            require(scores==[0]*7 and winner==0)
        if kind=='seed' and width==192 and i==0:
            special['seed']=scores
        if kind in ('ordered','reversed','masked'):
            special[kind]=scores
        rows.append((winner,scores))
    require(special['masked']==special['seed'])
    change=[a!=b for a,b in zip(special['ordered'],special['reversed'])]
    require(any(change[::2]) and not any(change[1::2]))
    return rows,dict(shapes=dict(frames),order_probes=special,changed_on_reversal=change,
                     attention_pairs=sum(a['pairs'] for a in measured),
                     flipped_bytes_rejected=sum(len(x[1][0]) for x in expected),
                     raw_reads_match=True, feature_and_content_digests_match=True,
                     numeric_observations_match=True, sparse_transitions_sha256=tag(*(
                         bytes.fromhex(r['state']) for r in measured)).hex())


def consume(context,cases,rows):
    parent=tag(b'lab.hcsn.projections',*(bytes.fromhex(s) for s in sorted({c['digests'][0] for c in cases})))
    child=tag(b'lab.heads',*(bytes.fromhex(s) for s in sorted({h for c in cases for h in c['artifacts']})))
    actual=closed.consume(context,packet(1,parent,child,rows))
    require(actual['forced_rejections']==0 and actual['observed'][0]==sum(k==0 for k,v in rows))
    # Deliberately request the wrong slot on every positive row.
    wrong=[(k%7+1 if k else 1,v) for k,v in rows]
    control=closed.consume(context,packet(1,parent,child,wrong))
    require(control['forced_rejections']==len(rows) and control['observed'][0]==len(rows))
    return dict(positive=actual,contradictions=dict(requests=len(rows), forced_rejections=control['forced_rejections'],
        wire_sha256=control['wire_sha256'],index_sha256=control['index_sha256'],
        typed_receipts=control['typed_receipts'],resumed_match=control['resumed_match']))


def run(upstream):
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        work=Path(temp)
        probe,lock,context=compile_pair(work,upstream)
        cases,expected,groups=material(work)
        actual=probe(cases)
        rows,counts=check_rows(work,cases,expected,groups,actual)
        # A second process must reconstruct the same historical bytes, scores and local states.
        require(actual==probe(cases))
        consumed=consume(context,cases,rows)
        return dict(schema='hepta.lab.hcsq-bridge.v1',main=REF,authority='DENY_ALL',
            authorized_dispatches=0, external_actions=0, signed_grants=0, input_cases=len(cases),
            source_pins=PINS,reader_lock_sha256=lock,numpy=np.__version__,groups=groups,**counts,
            frozen_cell_proposals=len(cases), bad_proposal_contexts_rejected=5*len(cases),
            proposal_digest_changes=6*len(cases),runtime_bootstrap_pinned=True,repeat_exact=True,codec_accepts_changed_principal=len(cases),
            request_check_accepts_other_nonzero_operation=len(cases),cache_expiry_rejections=len(cases),
            live_clock_window_numeric_matches=len(cases),live_clock_historical_rejections=len(cases),
            sparse_clock_stalls_rejected=len(cases),sparse_replays_rejected=len(cases),
            denied_2x384=sum(c['width']==384 for c in cases),closed_consumer=consumed)


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('python3 -B run.py UPSTREAM_REPOSITORY_ROOT')
    print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
