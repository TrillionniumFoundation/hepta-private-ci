"""Synthetic deck comparison. Uses no acoustic label hints in decoding."""
from hashlib import sha256
from pathlib import Path
import tempfile
import json
import sys
import numpy as np
from organ import open_signal,open_layer,checked,encode,NBITS,PIN,require,HERE
from tasks import tasks,phrase,DIGITS,STATES
from observer import inspect
from listen import Listener,perturbed


def data(rows):
    count=len(rows)
    exact=first=number=empty=0
    matrix=np.zeros((4,5),int)
    errors=[]
    for target,hyp in rows:
        state,value=target
        words=hyp.split()
        exact+=int(phrase(target)==hyp)
        first+=int(bool(words) and words[0]==state)
        found=''.join(str(DIGITS.index(w)) for w in words if w in DIGITS)
        number+=int(found==str(value))
        empty+=int(not words)
        j=STATES.index(words[0]) if words and words[0] in STATES else 4
        matrix[STATES.index(state),j]+=1
        if phrase(target)!=hyp:
            errors.append([phrase(target),hyp])
    return dict(n=count,exact=exact,status=first,amount=number,empty=empty,
                first_matrix=matrix.tolist(),all_errors=errors)


def assessment(head,held,work,media,inputs=None):
    listener=Listener(work)
    rows={k:[] for k in ('wide','format','wide10','format10','no_state_dynamics')}
    frames=sounded=words=changed=0
    rejected=np.zeros(3,int)
    aggregate=sha256()
    for i,(wire,target) in enumerate(tasks(held) if inputs is None else inputs):
        clip=head.emit(wire)
        path=clip.save(media/('case%02d'%i))
        label,pcm,n,l,faults,digest=inspect(path)
        require(label==target and len(pcm)==640*n and np.array_equal(clip.pcm,pcm))
        aggregate.update(bytes.fromhex(digest))
        frames+=n
        sounded+=l
        words+=1+len(str(target[1]))
        rejected+=faults
        bare=head.emit(wire,stateful=False)
        changed+=int(not np.array_equal(bare.pcm,pcm))
        for k,signal,scope in (('wide',pcm,'wide'),('format',pcm,'format'),
                               ('wide10',perturbed(pcm,76041+i),'wide'),
                               ('format10',perturbed(pcm,76041+i),'format'),
                               ('no_state_dynamics',bare.pcm,'wide')):
            rows[k].append((target,listener.decode(signal,scope,head.rate)))
        del clip,bare,pcm
    return dict(cases=len(rows['wide']),frames=frames,sounded=sounded,spoken_tokens=words,
                visual_and_text_verified=len(rows['wide']),wav_mux_identical=len(rows['wide']),sound_changed_without_envelope=changed,
                rejected_faults=rejected.tolist(),decoded_sha=aggregate.hexdigest(),
                recognition={k:data(v) for k,v in rows.items()})


def run(held,layer=None,keep=None):
    head=open_signal(encode()) if layer is None else open_layer(layer)
    scratch=HERE/'.scratch'
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        folder=Path(temp)
        media=folder if keep is None else scratch/keep
        if keep is not None:
            require(keep in ('kept','examples','review'))
            media.mkdir(mode=0o700)
        return assessment(head,held,folder,media)
