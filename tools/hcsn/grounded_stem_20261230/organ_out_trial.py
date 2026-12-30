"""Finite, offline trilingual receipt trial. Only aggregates and digests on stdout."""
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import itertools
import json
import os
from pathlib import Path
import sys
import wave
from xml.etree.ElementTree import ParseError
import numpy as np
from PIL import Image

import organ_out_cell as cell
import organ_out_emit as tx
import organ_out_read as rx
from organ_out_cell import digest,canonical,need,HIAProgramTrap

HERE=Path(__file__).resolve().parent
ROUTES=('text','audio','image','video')
ALLOWANCE=1<<20
FONT_PINS={'NotoSansCJK-Regular.ttc':'b76b0433203017ca80401b2ee0dd69350349871c4b19d504c34dbdd80541690a',
           'NotoSansCJK-Bold.ttc':'faa5f3656a78b2e2d450d27fe8382c778bc2b6bb5ea29c986664a6a435056ceb'}
ENGINE='b15ce0803b26254e8a0d088c6b9281a2637b2b02613147cc320cfdefaf2c3ccf'
VOICE_DATA='6d77791b7d73e2a3e807bb5f59ff143e31cf2cecf158460abe90c64bfe07c150'


def dependencies(vm):
    cell.check_vm(vm)
    for name,pin in FONT_PINS.items():
        need(digest((tx.FONTS/name).read_bytes())==pin,'changed fonts')
    root=Path(os.environ['ORGAN_OUT_TTS'])
    need(digest((root/'libespeak-ng.so').read_bytes())==ENGINE,'different speech engine')
    folder=root/'espeak-ng-data'
    files=sorted(f for f in folder.rglob('*') if f.is_file())
    blob=''.join(digest(f.read_bytes())+'  '+f.relative_to(folder).as_posix()+'\n' for f in files)
    need(digest(blob.encode())==VOICE_DATA and len(files)==364,'different speech bank')


def seal():
    raw=(HERE/'organ_out_frozen.sha256').read_bytes()
    for row in raw.decode().splitlines():
        pin,name=row.split('  ',1)
        site=HERE/name if name.startswith('organ_out') else cell.BASE/name
        need(Path(name).name==name and digest(site.read_bytes())==pin,'changed source '+name)
    return digest(raw)


def cube(model):
    inputs=[]
    oracle=[]
    for key in cell.KEYS:
        for bits in itertools.product((0,1),repeat=6):
            inputs.append(cell.code(key,bits))
            tag={(1,1,1,0,0,0):(1,1),(1,1,0,1,0,0):(1,2),(1,0,0,0,1,1):(2,3)}.get(bits)
            oracle.append((*key,*tag) if tag else None)
    decoded,report=model.forward(inputs)
    need(decoded==oracle and len(set(decoded))==37,'incorrect physical truth table')
    report.update(authorized=sum(v is not None for v in decoded),stopped=decoded.count(None))
    return report


def jobs():
    # Two independent fixture suites exercise matching and mismatching claims for every key.
    for mismatch in (0,1):
        for key in cell.KEYS:
            lang,task,ticket=key
            n=2*lang+ticket+2
            if task==1:
                actual=sum(range(1,n+1))
                total=n*(n+1)//2
            else:
                doc='\n'.join('sample '+str(i) for i in range(n))+'\n'
                actual=len(doc.splitlines())
                total=n
            yield key,mismatch,cell.observed(key,actual,total+mismatch,1)


def receipt(model,state,packet,remaining,prior=None):
    # Emitted only after all independent channel checks and local acceptance.
    record=dict(child=model.info['child'],semantic_digest=digest(canonical(state)),revision=state[3],
                channels={k:dict(sha256=digest(packet[k]),size=len(packet[k])) for k in ROUTES},
                agreed=True,remaining=remaining,prior=prior)
    return digest(canonical(record))


def chronology(model,guard):
    work=list(jobs())
    first,report=model.forward([event for _,_,event in work])
    need(first==[(*k,1,m+1) for k,m,_ in work],'initial jobs')
    archive={}
    chains=[]
    issued=[]
    for state in first:
        msg=tx.render(state)
        packet,carry=tx.release(msg,ALLOWANCE,guard)
        book=rx.Ledger()
        ack=book.accept(packet,state)
        issued.append(cell.revoke(state[:3],ack,1))
        chains.append((book,state,carry,receipt(model,state,packet,carry)))
        archive[state]=packet
    late,second=model.forward(issued)
    need(late==[(*k,2,3) for k,_,_ in work],'withdrawal decisions')
    replays=Counter()
    balances=[]
    seals=[]
    for state,(ledger,old,carry,prior) in zip(late,chains,strict=True):
        msg=tx.render(state)
        packet,left=tx.release(msg,carry,guard)
        need(ledger.accept(packet,state)==state,'cancellation')
        if state in archive:
            need(packet==archive[state],'non-deterministic repeated rendering')
        archive[state]=packet
        balances.append(left)
        seals.append((prior,receipt(model,state,packet,left,prior)))
        for label,b,target in [('old_replay',archive[old],old),('withdrawal_replay',packet,state)]:
            reject(lambda:ledger.accept(b,target),label,replays)
            need(ledger.last=={state[:3]:state},'old delivery resurrected')
        reject(lambda:rx.Ledger().accept(packet,state),'orphan_withdrawal',replays)
    need(len({h for row in seals for h in row})==48,'unbound receipt transitions')
    need(set(archive)==set(rx.STATES),'missing media state')
    return archive,dict(initial=report,withdrawal=second,chains=len(chains),deliveries=2*len(chains),
                         linked_digest=digest(canonical(seals)),unique_receipts=48,minimum_carry=min(balances),maximum_carry=max(balances),rejected=replays)


def reject(fn,label,counter,kind=(ValueError,ParseError,OSError,wave.Error)):
    try:
        fn()
    except kind:
        counter[label]+=1
    else:
        raise ValueError('unexpected acceptance '+label)


def modify_audio(wav,noise):
    with wave.open(BytesIO(wav),'rb') as f:
        samples=np.frombuffer(f.readframes(f.getnframes()),'<i2').astype(float)
    if noise:
        seed=np.random.default_rng(72931)
        samples=.8*samples+seed.normal(size=len(samples))*.0008*np.sqrt(np.mean(samples**2))
    else:
        samples[:]=0.
    data=BytesIO()
    with wave.open(data,'wb') as f:
        f.setparams((1,2,22050,0,'NONE',''))
        f.writeframes(np.rint(samples).clip(-32768,32767).astype('<i2').tobytes())
    return data.getvalue()


def challenge(pool,guard):
    refusals=Counter()
    accepted=Counter()
    for s,b in pool.items():
        # Pair only after independent generation. Choose a different verdict or a stale receipt.
        other=(*s[:3],1,1) if s[-1]!=1 else (*s[:3],1,2)
        swapped=pool[other]
        need(rx.decode(b)==s and rx.decode(swapped)==other,'coherent control')
        accepted['coherent_but_wrong_without_binding']+=1
        empty=rx.Ledger()
        reject(lambda:empty.accept(swapped,s),'coherent_wrong_intent',refusals)
        for route in ROUTES:
            missing={k:v for k,v in b.items() if k!=route}
            reject(lambda:empty.accept(missing,s),'missing_'+route,refusals)
            mixed={**b,route:swapped[route]}
            reject(lambda:rx.decode(mixed),'crossed_'+route,refusals)
        lang,job,serial,version,verdict=s
        for slot,target in [('text',(lang%3+1,job,serial,version,verdict)),
                            ('image',(lang,3-job,serial,version,verdict)),
                            ('audio',(lang,job,3-serial,version,verdict)),
                            ('video',(lang,job,3-serial,version,verdict))]:
            other_event={**b,slot:pool[target][slot]}
            reject(lambda:rx.decode(other_event),'address_'+slot,refusals)
        bad=b['text'].replace(b'aria-live="polite"',b'aria-live="off"')
        reject(lambda:rx.decode(dict(b,text=bad)),'accessibility',refusals)
        silent=modify_audio(b['audio'],False)
        reject(lambda:rx.decode(dict(b,audio=silent)),'silent',refusals)
        noisy=modify_audio(b['audio'],True)
        need(rx.decode(dict(b,audio=noisy))==s,'mild audio change')
        accepted['noise_and_gain']+=1
        with Image.open(BytesIO(b['image'])) as image:
            image.paste((255,255,255),(133,184,833,236))
            damaged=tx.image_bytes(image)
        reject(lambda:rx.decode(dict(b,image=damaged)),'erased_verdict',refusals)
        with Image.open(BytesIO(b['video'])) as video:
            frames=[]
            for i in range(3):
                video.seek(i)
                frames.append(video.copy())
        for event,parts in [('short_animation',frames[:2]),('reversed_animation',frames[::-1])]:
            edited=tx.video_bytes(parts)
            reject(lambda:rx.decode(dict(b,video=edited)),event,refusals)
        with Image.open(BytesIO(swapped['video'])) as v:
            v.seek(1)
            frames[1]=v.copy()
        wrong=tx.video_bytes(frames)
        reject(lambda:rx.decode(dict(b,video=wrong)),'mixed_middle_frame',refusals)
        need(not empty.last,'failed message was applied')
        total=sum(map(len,b.values()))
        need(tx.release(b,total,guard)[1]==0,'exact byte budget')
        accepted['exact_budget']+=1
        reject(lambda:tx.release(b,total-1,guard),'one_byte_short',refusals,HIAProgramTrap)
    reject(lambda:guard.remaining(2**32-1,[2**32-1,1,0,0]),'overflow',refusals,HIAProgramTrap)
    return dict(rejected=refusals,other_controls=accepted)


def run(args):
    dependencies(args.vm)
    lock=seal()
    model=cell.Cell(args.weights)
    guard=cell.Budget()
    basis=cube(model)
    print('truth table',basis['events'],'model',model.info['child'],file=sys.stderr,flush=True)
    pool,delivery=chronology(model,guard)
    print('recovered',len(pool),'distinct receipts',file=sys.stderr,flush=True)
    counts=challenge(pool,guard)
    sizes={k:[len(pool[s][k]) for s in sorted(pool)] for k in ROUTES}
    bank=rx.bank()
    report=dict(schema='hepta.research.organ.out.v1',lock=lock,physical=model.info,cube=basis,
        deliveries=delivery,distinct=len(pool),routes={k:dict(min_bytes=min(v),max_bytes=max(v),total_bytes=sum(v),
        states=len(v),distinct_files=len({digest(pool[s][k]) for s in pool}),
        ordered_digest=digest(canonical([digest(pool[s][k]) for s in sorted(pool)]))) for k,v in sizes.items()},
        controls=counts,budget=dict(source=cell.GUARD,core=cell.CANON,calls=guard.calls,traps=guard.traps,
        unit='serialized byte',initial=ALLOWANCE),templates=dict(phrases=len(bank),
        worst_pair_cosine=float((bank@bank.T-np.eye(len(bank))).max()),engine=ENGINE,data=VOICE_DATA),
        device_actions=0,production_authority=False)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vm',type=Path,required=True)
    parser.add_argument('--weights',type=Path,required=True)
    print(json.dumps(run(parser.parse_args()),sort_keys=True,indent=2,allow_nan=False))
