"""Typed, version-bound HCI1 migrations. Only synthetic local block edits."""
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass,replace
from pathlib import Path
from struct import pack
import json
import os
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from closed_consumer.run import stage
from closed_consumer.verify import canonical, expected, digest, decode, packet, validate, Q

ZERO=bytes(32)
ANCESTOR=digest(b'hepta.synthetic.ancestor')
SUPPORT=(6,13)


@contextmanager
def build(root):
    with tempfile.TemporaryDirectory(prefix='.isolated-',dir=HERE) as tmp:
        work=Path(tmp)
        lut,meta=stage(work,root)
        (work/'src/bin').mkdir()
        src=(HERE/'seal.rs').read_bytes()
        (work/'src/bin/seal.rs').write_bytes(src)
        meta['pins']['seal.rs']=digest(src).hex()
        meta['pins']['replay.py']=digest(Path(__file__).read_bytes()).hex()
        env=dict(os.environ,TMPDIR=tmp,CARGO_TARGET_DIR=str(work/'target'),
                 CARGO_NET_OFFLINE='true',RUSTUP_NO_UPDATE_CHECK='1')
        def execute(*args,data=b''):
            return subprocess.run(args,cwd=work,env=env,check=True,input=data,
                                  stdout=subprocess.PIPE,timeout=120).stdout
        meta['rustc']=execute('rustc','--version').decode().strip()
        execute('cargo','build','--offline','--release','--quiet')
        meta['cargo_lock_sha256']=digest((work/'Cargo.lock').read_bytes()).hex()
        def call(data,*args):
            return execute(str(work/'target/release/closed-consumer'),*args,data=data)
        def seal(data):
            return execute(str(work/'target/release/seal'),data=data)
        yield call,seal,lut,meta


def model(edited):
    # An explicit 16 x 7 x 5 signed integer readout. Four signs plus a bias.
    blocks=[]
    for group in range(16):
        winner=(group+2)%7+1 if group%8 else 0
        if edited and group in SUPPORT:
            winner=winner%7+1
        blocks.append(tuple(((Q if j==winner else -Q),
                             *[(((group+2*j+3*v)%7)-3)*4096 for v in range(4)])
                            for j in range(1,8)))
    return tuple(blocks)


def bank(m):
    return b''.join(pack('>5i',*r) for block in m for r in block)


def key(m):
    return digest(b'HTW1',bank(m))


def infer(m,token):
    x=(1,*[1 if token & (1<<i) else -1 for i in range(4)])
    scores=tuple(sum(w*b for w,b in zip(r,x)) for r in m[token>>4])
    result=max(scores)
    return (scores.index(result)+1 if result>0 and scores.count(result)==1 else 0),scores


def tokens(n,k):
    clean=[g for g in range(16) if g not in SUPPORT]
    return bytes(((SUPPORT[((j-k)//17)%2] if j>=k and (j-k)%17==0 else clean[j%len(clean)])<<4)
                 | ((j*5+3)%16) for j in range(n))


def plan(source,target,inputs):
    changed={i for i in range(16) if source[i]!=target[i]}
    positions=[j for j,t in enumerate(inputs) if t>>4 in changed]
    cut=positions[0] if positions else len(inputs)
    return changed,positions,cut


@dataclass(frozen=True)
class Version:
    generation:int
    weights:tuple
    rows:tuple
    frame:bytes
    index:bytes
    checkpoint:bytes
    retained:bytes
    target:bytes


def engine(context,inputs,source,m,parent,generation,k):
    call,_,lut,_=context
    if source is None:
        rows=tuple(infer(m,t) for t in inputs)
        recomputed=len(inputs)
    else:
        changed,positions,cut=plan(source.weights,m,inputs)
        validate(cut==k and source.generation+1==generation and parent==key(source.weights))
        # Only evaluate points in changed blocks. Unaffected rows are immutable.
        rows=tuple(infer(m,t) if t>>4 in changed else source.rows[i] for i,t in enumerate(inputs))
        recomputed=len(positions)
        validate(all(source.rows[i]!=rows[i] for i in positions))
        # Separate baseline, re-evaluating the entire suffix.
        suffix=source.rows[:k]+tuple(infer(m,t) for t in inputs[k:])
        validate(suffix==rows)
    migrated=packet(generation,parent,key(m),rows)
    fork=call(migrated[:80+40*k],'pause',str(k))
    validate(len(fork)==492)
    # The caller keeps the anchor outside the checkpoint.
    anchor=digest(fork)
    resumed=call(anchor+fork+migrated,'resume')
    # Separate complete model and HCI1 recomputation. No cached rows.
    full=packet(generation,parent,key(m),tuple(infer(m,t) for t in inputs))
    validate(full==migrated)
    final,provisional=expected(full,k,lut)
    validate(call(full)==final+pack('>I',len(inputs)))
    validate(fork==provisional and resumed==final+pack('>I',len(inputs)-k))
    # The independent reference and the actual process must agree before handoff.
    retained=digest(b'HCM1:retained',digest(full),digest(final),digest(provisional),digest(inputs))
    target=digest(b'HCM1:expected',digest(full),digest(final),digest(provisional))
    return Version(generation,m,rows,migrated,resumed[:456],fork,retained,target),recomputed


def retain(old,t):
    validate(old.retained==digest(b'HCM1:retained',digest(old.frame),digest(old.index),
                                  digest(old.checkpoint),digest(t)))
    return old.retained


def record(old,new,t,k,rollback,link):
    # Parent anchor and earlier migration link are retained by the lab caller.
    head=pack('>4sBBII',b'HCM1',2 if rollback else 1,0,len(t),k)
    return (retain(old,t)+head+link+bank(old.weights)+bank(new.weights)+t+
            old.frame+new.frame+old.index+new.index+old.checkpoint+new.checkpoint+new.target)


def receipt(old,new,t,k,rollback,link,changes):
    scope=new.index[4:36]
    profile=canonical('cell-capability-profile-v1',1,{
        'role':5,'observation-schema':digest(b'HCM1'),'output-schema':digest(b'HMR1'),
        'state-schema':digest(b'HCI1'),'input-port':digest(b'HTW1'),
        'output-port':digest(b'HCF1'),'termination-port':digest(b'HCP1'),
        'owner-module':'hepta.resume','persistence':1,'update-mode':0,'fallback-role':2**64-1,
        'objective':digest(b'rebind'),'resource-budget':digest(b'100000'),'evaluation-profile':scope})
    data=record(old,new,t,k,rollback,link)
    frontier=digest(data[32:])
    attested=canonical('cell-step-receipt-v1',1,{
        'cell':'hepta.resume:evaluator','generation':new.generation,'scope':scope,'role':5,
        'capability':profile,'input-frontier':frontier,'state-predecessor':digest(old.index),
        'state-successor':digest(new.index),'output':digest(new.checkpoint),
        'uncertainty-ppm':1_000_000,'ood-ppm':1_000_000,
        'resource-receipt':digest(pack('>III',len(t),k,changes)),
        'evidence':digest(b'HCM1:evidence',retain(old,t),link,digest(t)),'status':0})
    return b'HMR1'+frontier+attested+pack('>I',changes)


def verdict(ctx,old,new,t,k,rollback,link,changes):
    _,seal,_,_=ctx
    result=seal(record(old,new,t,k,rollback,link))
    validate(result==receipt(old,new,t,k,rollback,link,changes))
    return result


def controls(context,t,k,old,new,back,forward):
    call,seal,lut,_=context
    cases=Counter()
    def denied(blob,reason):
        validate(seal(blob)==('REJECT '+reason+' DENY_ALL\n').encode())
        cases[reason]+=1
    good=record(old,new,t,k,False,ZERO)
    def alter(offset,payload):
        return good[:offset]+payload+good[offset+len(payload):]
    denied(alter(0,ZERO),'retained')
    denied(alter(36,b'\x03'),'mode')
    for flag in (1,2,4,8,16,32,64,128,255):
        denied(alter(37,bytes([flag])),'authority')
    denied(alter(42,pack('>I',len(t)+1)),'split')
    denied(alter(42,pack('>I',k-1)),'first')
    denied(alter(42,pack('>I',k+1)),'support')
    denied(alter(46,digest(forward)),'link')
    denied(record(new,back,t,k,True,ZERO),'link')
    denied(record(old,new,t,k,True,digest(forward)),'direction')
    denied(good[:-1],'shape')
    denied(good+b'\0','shape')
    denied(record(old,replace(new,index=old.index),t,k,False,ZERO),'index')
    denied(record(old,replace(new,checkpoint=old.checkpoint),t,k,False,ZERO),'checkpoint')
    denied(record(old,replace(new,weights=old.weights),t,k,False,ZERO),'identity')
    for offset,raw,reason in [(8,pack('>Q',old.generation),'generation'),
                              (16,ANCESTOR,'generation'),(88,b'\x01','unaffected'),
                              (80+k*40+8,b'\0','changed'),(80+k*40+9,b'\x01','authority')]:
        body=new.frame[:offset]+raw+new.frame[offset+len(raw):-32]
        denied(record(old,replace(new,frame=body+digest(body)),t,k,False,ZERO),reason)
    for stale,fresh in ((old,new),(new,back),(old,back),(back,old)):
        validate(call(digest(stale.checkpoint)+stale.checkpoint+fresh.frame,'resume')
                 ==b'REJECT Recovery DENY_ALL\n')
        cases['native_wrong_scope']+=1
    # An isolated structural check cannot attest a state whose inner chain is fabricated.
    # Full re-encoding is part of the acceptance criterion.
    changed=replace(new,index=new.index[:-1]+bytes([new.index[-1]^1]))
    validate(expected(new.frame,k,lut)[0]!=changed.index)
    denied(record(old,changed,t,k,False,ZERO),'target')
    altered_checkpoint=new.checkpoint[:-1]+bytes([new.checkpoint[-1]^1])
    denied(record(old,replace(new,checkpoint=altered_checkpoint),t,k,False,ZERO),'target')
    denied(record(old,replace(new,target=ZERO),t,k,False,ZERO),'target')
    # An arbitrary nonzero history link is insufficient at the verifier boundary.
    wrong=seal(record(new,back,t,k,True,digest(b'other migration')))
    canonical_link=receipt(new,back,t,k,True,digest(forward),
                           len(plan(new.weights,back.weights,t)[1]))
    validate(wrong.startswith(b'HMR1') and wrong!=canonical_link)
    cases['host_link']+=1
    return dict(cases)


def summarize(version):
    x=decode(version.index)
    return dict(generation=version.generation, parent=version.frame[16:48].hex(),
                child=version.frame[48:80].hex(), index_sha256=digest(version.index).hex(),
                checkpoint_sha256=digest(version.checkpoint).hex(), scope=x['scope_sha256'],
                independent_target=version.target.hex(),
                observed=x['observed'],last=x['last'],head=x['final_chain'])


def example(ctx,n,k,negative=False):
    a,b=model(False),model(True)
    t=tokens(n,k)
    changed,positions,cut=plan(a,b,t)
    validate(changed==set(SUPPORT) and k==cut)
    old,_=engine(ctx,t,None,a,ANCESTOR,17,k)
    new,edits=engine(ctx,t,old,b,key(a),18,k)
    back,undos=engine(ctx,t,new,a,key(b),19,k)
    validate(edits==undos==len(positions))
    first=verdict(ctx,old,new,t,k,False,ZERO,edits)
    second=verdict(ctx,new,back,t,k,True,digest(first),undos)
    # Historical read under the *original* generation, never an adoption of a stale scope.
    archive=ctx[0](digest(old.checkpoint)+old.checkpoint+old.frame,'resume')
    validate(archive==old.index+pack('>I',n-k))
    validate(old.rows==back.rows and old.index!=back.index and old.checkpoint!=back.checkpoint)
    summaries=list(map(summarize,(old,new,back)))
    for field in ('observed','last'):
        validate(summaries[0][field]==summaries[2][field])
    for field in ('head','index_sha256','checkpoint_sha256','scope'):
        validate(len({s[field] for s in summaries})==3)
    validate(old.frame[80:80+40*k]==new.frame[80:80+40*k]==back.frame[80:80+40*k])
    return dict(n=n,prefix=k,changed_positions=edits,
                token_sha256=digest(t).hex(),common_rows_sha256=digest(old.frame[80:80+40*k]).hex(),
                identities=summaries, archived_exact_parent=True,forward_rollback_semantic_parent=True,
                physical_replay_per_new_identity=dict(prefix_forwards=k,suffix_forwards=n-k,
                    total_forwards=n,typed_step_receipts=5*n,typed_migration_receipts=1),
                upstream_evaluations_per_strategy=dict(full=n,prefix_reuse=n-k,
                    edited_groups_only=edits,seal_verifier_additional=edits),
                forward_receipt=first.hex(),reverse_receipt=second.hex(),
                forward_anchor=retain(old,t).hex(),reverse_anchor=retain(new,t).hex(),
                negative=controls(ctx,t,k,old,new,back,first) if negative else {})


def check(root):
    with build(root) as ctx:
        samples=[example(ctx,n,k,neg) for n,k,neg in
                 [(4096,2729,True),(129,0,False),(129,128,False),(129,129,False)]]
        return dict(schema='hepta.resume-edit.synthetic.v1',synthetic_only=True,
                    authority='DENY_ALL',executed=False,external_actions=0,**ctx[-1],
                    cases=samples,negative_checks=sum(samples[0]['negative'].values()))


if __name__=='__main__':
    print(json.dumps(check(sys.argv[1]),sort_keys=True,indent=2))
