"""Supplementary checks on two local synthetic voices. No speaker records."""
import numpy as np
from front import ENGINE,check,NONE
from source import UNSEEN,synth,stamp,DIGITS
from acoustic import Hearing
from listen import PIN
from measure import tally,compact,gated
from ears import Ear,voice
from duplex import HARD


def literal(w):
    # Retain the original 8 kHz signal. Trim and reject spans longer than 4096.
    active=np.flatnonzero(abs(w.astype('i4'))>abs(w.astype('i4')).max()*.04)
    return w[max(0,int(active[0])-80):int(active[-1])+81]


def separately(learner,w):
    seq,accepted,_=learner.analyze(w)['overlay']
    return int(seq[0]) if accepted and len(seq)==1 and 0<=seq[0]<10 else -1


def pair(summary,decoded,hits,y):
    top=gated(hits['signed'])
    a=np.array(decoded)
    both=np.where(a[y]==top,top,-1)
    hard=np.where(a[HARD[y]]==top,top,-1)
    summary.update(audio10=tally(np.arange(10),a),agreement=tally(y,both),
                   hard_accept=compact(hard>=0),
                   all_accept=sum(compact((a[(y+r)%10]==top)&(top>=0)) for r in range(1,10)))


def compare(hits,y):
    ear=Ear()
    wrap=Hearing.load(ear.keys,ear.ids,(ENGINE/'joint_hearing/ENROLLED.json').read_bytes(),PIN)
    report=dict(visual=len(y),all_pairs=len(y)*9,enrollment=PIN)
    for voice_id in UNSEEN:
        tokens=[synth(voice_id,k) for k in DIGITS]
        clips=[literal(x) for x in tokens]
        closed=[voice(h) for h in ear.batch(clips)]
        broad=[separately(wrap,w) for w in tokens]
        counts=dict(pcm=stamp(tokens),overlong=sum(len(v)>4096 for v in clips),
                    original={},enrolled={})
        pair(counts['original'],closed,hits,y)
        pair(counts['enrolled'],broad,hits,y)
        report[voice_id]=counts
    return report
