"""Quantize frozen teacher/federated.py Q30 heads, without fitting on archived test records."""
from pathlib import Path
from hashlib import sha256
import base64
import zlib
import sys
import json
import struct
import argparse

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/"adapter"))
from withdraw_q30 import EXTRA
from local_owner import canonical, digest, need, Q
from native_replay import module,read

SOURCE_PINS={
    'learner.py':'20a65ef9440d0efb6f2115bef2425eefe9378e8f50e5a7db05faef5e62632745',
    'traces.py':'4441c76f5933a01fc2139bfcc3c362ecee4747e6d52c107498a8adb7dbf5ab32',
    'dev.json':'700d148ad1b86fb623e23b69b049557042a9a575d6844e6cac91a51090c344cf',
    'manifest.json':'1630572806c6fb82a803bd24c4a7dad9f830e046aae11e196e8f843133ed7489'
}


def packed(root,teacher):
    need(__debug__,'archived input check')
    read(root,'action_edit/cell_head_identity.py')
    identity=module('identity',root/'action_edit/cell_head_identity.py')
    for k,v in {**SOURCE_PINS,**EXTRA}.items():need(sha256((teacher/k).read_bytes()).hexdigest()==v,'selection '+k)
    sys.path.insert(0,str(teacher.resolve()))
    import federated as le
    np=le.np
    summary={}
    ref=json.loads((teacher/'federated.json').read_text())
    shadow=json.loads((D.parent/'adapter'/'WITHDRAW_Q30.json').read_text())['domains']
    rc=json.loads((D.parent/'adapter'/'RUST.json').read_text())['domains']
    choices=json.loads((teacher/'dev.json').read_text())['selection']
    data,audit=le.dataset('test')
    payload={}
    for dm,d in data.items():
        train=d.train('gs')
        anchor=ref[dm]
        length=768*(768+1)//2+768*len(d.acts)
        need(length==anchor['vector_len'] and anchor['P']==30,'shape or epoch')
        z=np.zeros(length,dtype=np.int64)
        mag=0
        for owner in d.full:
            part=np.array([i for i in train if d.keys[i][0]==owner])
            packet=le.worker((*d.batch(part),30))
            add=le.decode(packet[0],length)
            mag+=int(abs(add).max())
            need(mag<2**53,'exact rescaling')
            z+=add
        anchor_sha=sha256(z.astype('<i8').tobytes()).hexdigest()
        need(anchor_sha==anchor['agg_sha']==shadow[dm]['base_aggregate'],'aggregate drift')
        G,H=le.unpack(z/2**30,768,len(d.acts))
        lam=choices[dm]['gs']
        W=le.direct(G,H,lam)
        ids,U,_=d.judge('test')
        need(U.shape[1]==768 and W.shape==(768,len(d.acts)),'shape')
        q=lambda a:np.rint(np.asarray(a)*Q).astype(np.int64)
        Wq=q(W)
        Xq=(U*Q).rint().astype(np.int64).tocsr()
        Xq.eliminate_zeros()
        Xq.sort_indices()
        pre=Xq@Wq
        xmax=int(abs(Xq.data).max())
        wmax=int(abs(Wq).max())
        need(xmax<=8*Q and wmax<=8*Q and 768*wmax*xmax<2**63,'integer domains')
        sha=lambda m:sha256(m.astype('<i8').tobytes()).hexdigest()
        integer=np.sign(pre)*(abs(pre)//Q)
        need(int(abs(integer).max())<=8*Q,'output range')
        scores=U@W
        predict=integer.argmax(axis=1)
        changes=int((scores.argmax(axis=1)!=predict).sum())
        truncation_changes=int((pre.argmax(axis=1)!=predict).sum())
        tied=int((np.sum(integer==integer.max(axis=1)[:,None],axis=1)>1).sum())
        n=len(d.acts)
        head=dict(cell_id='cell:tau-observed-'+dm,input_width=768,action_width=n,
                  weights_q24=Wq.T.reshape(-1).tolist()+[0]*(2*768),bias_q24=[0]*(n+2),
                  abstain_threshold_q24=0)
        profile=dict(contract='research-structural192-word576-v1',domain=dm,
                     source={k:v for k,v in SOURCE_PINS.items() if k.endswith('.py')},
                     labels=d.acts,rounding='nearest-even',width=768,scale=Q,
                     sklearn=__import__('sklearn').__version__)
        encoder=digest(profile)
        head['expected_head_digest']=identity.canonical_cell_head_digest_v1(head,encoder,1)
        need(head['expected_head_digest']==shadow[dm]['base_head'],'head drift')
        parent={**head,'weights_q24':[0]*len(head['weights_q24'])}
        parent_digest=identity.canonical_cell_head_digest_v1(parent,encoder,1)
        # Explicit transport from a computed fit; no masked edit, guards, or targets.
        meta=dict(role='per-owner Q30 aggregation, replay only',model='gs-q30',aggregate=anchor_sha,lambda_sum=lam,
                  source={**SOURCE_PINS,**EXTRA},profile=profile,train_rows=len(train),weight_commitment=sha(Wq))
        candidate=dict(schema='hepta.native.masked-cell-head-candidate.v1',
                       source_request_digest=digest(meta),parent_head_digest=parent_digest,
                       changed_parameters=int(np.count_nonzero(Wq)),encoder_digest=encoder,
                       generation=1,head=head,guard_outputs=[],target_outputs=[],
                       authority_claimed=False,fresh_encoder_forwards=0)
        sparse=[list(zip(Xq.indices[a:b].tolist(),Xq.data[a:b].tolist()))
                for a,b in zip(Xq.indptr[:-1],Xq.indptr[1:])]
        norm=float(abs(integer/Q-scores).max())
        margin=np.sort(integer,axis=1)[:,-1]-np.sort(integer,axis=1)[:,-2]
        # Uniform finite-panel perturbation bound for RNE x and W, followed by signed truncation.
        quant_bound=float((abs(U).sum(1).max()+abs(W).sum(0).max())/(2*Q)+768/(4*Q**2)+1/Q)
        need(norm<=quant_bound,'rounding bound')
        summary[dm]=dict(source=meta,head=head['expected_head_digest'],width=768,actions=n,
                         input_max_q24=xmax,weight_max_q24=wmax,output_max_q24=int(abs(integer).max()),
                         input_range=float(abs(U.data).max()),weight_range=float(abs(W).max()),
                         row_order='action-major, value, uncertainty',cold_inputs=len(ids),
                         max_error=norm,uniform_error_bound=quant_bound,minimum_margin_q24=int(margin.min()),
                         strictly_stable_by_bound=int((margin>2*Q*quant_bound).sum()),
                         behavior_changes_after_q24=changes,truncation_changes=truncation_changes,
                         ties=tied,expected_logits=sha(integer),expected_argmax=sha(predict),
                         same_actions_as_prior=sha(predict)==rc[dm]['argmax'],
                         same_logits_as_prior=sha(integer)==rc[dm]['logits'])
        payload[dm]=dict(candidate=candidate,sparse=sparse)
    raw=canonical(payload).encode()
    encoded=base64.b64encode(zlib.compress(raw,9))
    return encoded,dict(archive='pinned tau historical trajectories',candidate_origin='owner Q30 aggregate fit',
                        includes_masked_edits=False,payload_sha256=sha256(encoded).hexdigest(),
                        payload_uncompressed_sha256=sha256(raw).hexdigest(),encoded_size=len(encoded),
                        domains=summary)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('qualification',type=Path)
    p.add_argument('teacher',type=Path)
    p.add_argument('--payload',type=Path)
    args=p.parse_args()
    body,report=packed(args.qualification,args.teacher)
    if args.payload:args.payload.write_bytes(body)
    print(json.dumps(report,sort_keys=True,indent=2))
