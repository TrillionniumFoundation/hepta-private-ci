"""CPU-only replay. All source phrases, signal transforms and comparisons are local."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from acoustic import Hearing,VOCAB,field,old_window,q24,synthetic_word
from image import restore,stage
from reply import Reply,Decoder,title,tag
from source import REGISTER,UNSEEN,NOVEL,CONTROL,OUTSIDE,enrollment,noise,stamp,synth,text

from listen import PIN


def distance(a,b):
    prior=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        row=[i]
        for j,y in enumerate(b,1):
            row.append(min(prior[j]+1,row[-1]+1,prior[j-1]+(x!=y)))
        prior=row
    return prior[-1]


def faster(y):
    return np.rint(np.interp(np.arange(0,len(y),1.12),np.arange(len(y)),y)).astype('<i2')


def verify_output(reply,weights,labels):
    # Test the return channel separately, with no dependence on front-end success.
    mutated=Decoder(weights,(labels+1)%10,reply.marks)
    counts=Counter()
    evidence=[]
    for i,truth in enumerate(NOVEL):
        y=reply.sound(truth)
        tracks=reply.spelling.spell(title(truth))
        evidence.append(y)
        k=tag(truth)
        runs={
            'clean':y, 'noisy15':noise(y,15,i+800), 'noisy6':noise(y,6,i+900),
            'fast112':faster(y), 'droppedPrefix':y[len(reply.marks[k]):],
            'repeatInstead':np.r_[reply.marks[-1],y[len(reply.marks[k]):]],
            'wrongFinal':reply.sound((*truth[:-1],(truth[-1]+1)%10)),
            'wrongPrefix':np.r_[reply.marks[(k+1)%7],y[len(reply.marks[k]):]]
        }
        for name,buf in runs.items():
            heard=reply.listen(buf)
            confirmed=reply.check(buf,tracks)
            counts[name+'.heardExact']+=int(heard==truth)
            counts[name+'.heardWrong']+=int(heard is not None and heard!=truth)
            counts[name+'.heardRejected']+=int(heard is None)
            counts[name+'.passAllTracks']+=int(confirmed is not None)
        counts['rotatedOldLabels.heardExact']+=int(mutated.listen(y)==truth)
        counts['rotatedOldLabels.heardWrong']+=int(mutated.listen(y) not in (None,truth))
        for channel,v in tracks.items():
            cut={**tracks,channel:v[:-len(v)//2]}
            counts['halfMissing.'+channel+'.passed']+=int(reply.check(y,cut) is not None)
        # A coordinated semantic substitution retains full internal agreement.
        swap=truth[:-1]+((truth[-1]+1)%10,)
        others=reply.spelling.spell(title(swap))
        counts['jointSubstitution.passed']+=int(reply.check(runs['wrongFinal'],others)==swap)
    return dict(n=len(NOVEL),pcm=stamp(evidence),counts=dict(counts))


def report(rows):
    arms=rows[0][1].keys()
    summary={}
    for arm in arms:
        cnt=Counter()
        for truth,outputs in rows:
            proposal,accepted,paths=outputs[arm]
            ok=proposal==truth
            cnt.update(dict(exact=int(ok),wordsEdited=distance(proposal,truth),
                       rightCount=int(len(proposal)==len(truth)),
                       exactGivenCount=int(paths.get(len(truth))==truth),
                       acceptedCorrect=int(accepted and ok),acceptedWrong=int(accepted and not ok),
                       refused=int(not accepted)))
        summary[arm]=dict(cnt)
    details=Counter()
    for truth,outputs in rows:
        proposal,accepted,_=outputs['overlay']
        details.update(dict(contains69=int(bool({6,9}&set(truth))),
            exactContains69=int(bool({6,9}&set(truth)) and truth==proposal),
            repeated=int(len(set(truth))<len(truth)),
            exactRepeated=int(len(set(truth))<len(truth) and truth==proposal),
            sites=int(tag(truth)>0),siteLocated=int(tag(truth)>0 and proposal[:1]==truth[:1]),
            siteAndDigitsExact=int(tag(truth)>0 and proposal==truth),
            swapped69AtSameLength=sum({x,y}=={6,9} for x,y in zip(truth,proposal)) if len(truth)==len(proposal) else 0))
        for name in ('external','wrongOldLabels','raw'):
            alt,gate,_=outputs[name]
            details[name+'.tokenChange']+=int(alt!=proposal)
            details[name+'.statusChange']+=int(gate!=accepted)
            details[name+'.rescued']+=int(alt!=truth and proposal==truth)
            details[name+'.lost']+=int(alt==truth and proposal!=truth)
    return dict(n=len(rows),tokens=sum(len(t) for t,_ in rows),arms=summary,overlayDetail=dict(details))


def run_case(hearing,deployed,reply,y,truth):
    values=hearing.analyze(y,True)
    # Invoke the shipped packet separately. Its inference interface takes PCM only.
    result=reply.answer(deployed,y.copy())
    top,flag,_=values['overlay']
    assert result['authority']=='DENY_ALL' and result['external_actions']==0
    heard=tuple(VOCAB.index(w) for w in result['words'])
    if result['status']=='hypothesis':
        assert flag and heard==top and reply.check(result['pcm8k'],result['tracks'])==top
        outcome='semanticExact' if heard==truth else 'consistentWrong'
    else:
        assert not heard and not result['tracks']
        assert np.array_equal(result['pcm8k'],reply.marks[-1])
        outcome='transportRefused' if flag else 'acousticRefused'
    return values,outcome


def panels(hearing,deployed,reply):
    grouped={}
    profiles={}
    signatures={}
    details=[]
    for i,voice in enumerate(REGISTER+UNSEEN):
        known=voice in REGISTER
        local={}
        clips=[]
        for j,truth in enumerate(NOVEL):
            x=synth(voice,text(truth))
            clips.append(x)
            seed=1000+i*100+j
            jobs={'registeredClean' if known else 'heldClean':x}
            if not known:
                jobs.update(held15=noise(x,15,seed),held6=noise(x,6,seed),heldFast112=faster(x))
            for group,y in jobs.items():
                raw,result=run_case(hearing,deployed,reply,y,truth)
                grouped.setdefault(group,[]).append((truth,raw,result))
                local.setdefault(group,[]).append((truth,raw))
                if group=='heldClean' and result=='consistentWrong':
                    details.append(dict(profile=voice,intended=text(truth),returned=text(raw['overlay'][0])))
        profiles[voice]={key:report(rows)['arms']['overlay'] for key,rows in local.items()}
        signatures[voice]=stamp(clips)
    result={}
    for group,rows in grouped.items():
        summary=report([(t,result) for t,result,_ in rows])
        summary['endToEnd']={k:sum(r==k for _,_,r in rows) for k in
                            ('semanticExact','consistentWrong','transportRefused','acousticRefused')}
        result[group]=summary
    return dict(conditions=result,profiles=profiles,cleanPCM=signatures,
                explicitHeldCleanErrors=details)


def other(hearing,deployed,reply):
    results={}
    for voice in UNSEEN:
        probes=[synth(voice,t) for t in OUTSIDE+CONTROL]
        heard=[reply.answer(deployed,y) for y in probes]
        def row(item):
            return ' '.join(item['words']) if item['words'] else None
        outputs=list(map(row,heard))
        alike=len(CONTROL)
        off=len(OUTSIDE)
        results[voice]=dict(samples=stamp(probes),
           outsideReturned=sum(bool(v) for v in outputs[alike:off]),
           spellingCollisionReturned=sum(bool(v) for v in outputs[:alike]),
           ordinaryReturnedCorrect=sum(outputs[off+j]==t for j,t in enumerate(CONTROL)),
           samePCM=[bool(np.array_equal(probes[j],probes[off+j])) for j in range(alike)],
           answers=dict(zip(OUTSIDE+CONTROL,outputs,strict=True)))
    invalid=[None,np.zeros(8000,'<i2'),np.ones(8000,'<f4'),np.zeros(8000,'<i2').reshape(2,4000),
             np.full(8000,99,'<i2'),np.zeros(100,'<i2'),np.zeros(48001,'<i2')]
    assert all(hearing.hear(x)['status']=='unknown' for x in invalid)
    return dict(other=results,invalidRefused=len(invalid))


def run(path,folder):
    assert __debug__
    archive,old,labels=restore(path)
    packet=(HERE/'ENROLLED.json').read_bytes()
    deployed=Hearing.load(old,labels,packet,PIN)
    examples=enrollment()
    hearing=Hearing(old,labels,examples)
    assert np.array_equal(deployed.keys['full'],hearing.keys['full'])
    assert np.array_equal(deployed.rates,hearing.rates)
    for data in [packet[:-1],packet+b' ',packet[:128]+bytes([packet[128]^1])+packet[129:]]:
        try:
            Hearing.load(old,labels,data,PIN)
        except ValueError:
            continue
        raise AssertionError('damage not refused')
    reply=Reply(*stage(archive,folder),old,labels)
    check=q24(field(np.stack([synthetic_word(w)[0] for w in examples]),backend='hia48'))
    head=old_window(reply.numbers)
    delta=abs(old_window(reply.numbers,backend='hia48')-head)
    sources={k:sha256(v).hexdigest() for k,v in archive.parts.items() if
             k.startswith(('modal_words/','modal_spelling/','voice_output/'))}
    facts=dict(physical=archive.image,old=sha256(old.tobytes()).hexdigest(),
               enrolled=PIN,sourcePCM=stamp(examples),oldBytes=old.nbytes,
               enrolledBytes=deployed.keys['full'].nbytes+deployed.rates.nbytes,
               markerBytes=8*384*4,rawControlBytes=hearing.keys['raw'].nbytes+deployed.rates.nbytes,
               auxiliary=sources,damageRefused=3,
               hia48MaxDeltaQ24=int(np.abs(check-hearing.keys['full']).max()),
               digitHia48MaxDeltaQ24=int(delta.max()),
               ffmpeg=subprocess.check_output(['ffmpeg','-version'],text=True).split()[2],
               numpy=np.__version__,python=sys.version.split()[0])
    return dict(weights=facts,transport=verify_output(reply,old,labels),
                perception=panels(hearing,deployed,reply),outside=other(hearing,deployed,reply))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('image',type=Path)
    args=p.parse_args()
    with TemporaryDirectory(dir=HERE/'.scratch') as folder:
        output=run(args.image,Path(folder))
    print(json.dumps(output,sort_keys=True,indent=1,allow_nan=False))
