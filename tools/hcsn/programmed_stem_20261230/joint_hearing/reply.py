"""Return one closed-vocabulary candidate or ask to repeat. No OS audio I/O."""
from io import BytesIO
import wave
import numpy as np
from acoustic import SITES,VOCAB,classes,field,need,old_window,q24,synthetic_word,Q

MARKS=['Maybe.']+['Maybe '+s.title()+'.' for s in SITES]+['Please repeat.']


def silence(ms):
    return np.zeros(ms*8,'<i2')


def downsample(wav):
    with wave.open(BytesIO(wav),'rb') as f:
        need((f.getframerate(),f.getsampwidth(),f.getnchannels())==(16000,2,1))
        y=np.frombuffer(f.readframes(f.getnframes()),'<i2')
    return np.rint(y.reshape(-1,2).mean(1)).astype('<i2')


def tag(labels):
    return labels[0]-9 if labels[0]>=10 else 0


def title(labels):
    return (SITES[tag(labels)-1].title()+' ' if tag(labels) else '')+''.join(
        str(v) for v in labels if v<10)


def split(y):
    # Infer a long inter-section pause and shorter inter-digit pauses from PCM alone.
    need(type(y) is np.ndarray and y.ndim==1 and y.dtype==np.dtype('<i2')
         and 1600<=len(y)<=48000)
    z=np.pad(y.astype('f8'),(0,(-len(y))%80))
    power=(z.reshape(-1,80)**2).mean(1)
    active=np.flatnonzero(power>max(np.percentile(power,15)*2, power.max()*6.e-4,1))
    jump=np.diff(active)
    long,=np.flatnonzero(jump>=48)
    # All phrases should have exactly one marker before the long pause.
    front=y[:80*(active[long]+8)]
    tail=active[long+1:]
    runs=np.split(tail,np.flatnonzero(np.diff(tail)>=15)+1)
    need(1<=len(runs)<=4)
    return front,[y[80*(r[0]-2):80*(r[-1]+3)] for r in runs]


class Decoder:
    def __init__(self,weights,labels,reference):
        self.weights=weights
        self.labels=labels
        self.markers=q24(field(np.stack([synthetic_word(x)[0] for x in reference])))

    def listen(self,y):
        try:
            head,body=split(y)
            row=q24(field(synthetic_word(head)[0][None,:]))
            scores=(row.astype('i8')@self.markers.astype('i8').T)[0]/(Q*Q)
            idx=int(scores.argmax())
            need(idx<len(MARKS)-1 and scores[idx]>.65 and
                 scores[idx]-np.partition(scores,-2)[-2]>.04)
            val=classes(old_window(body),self.weights,self.labels)
            need(np.all(val.max(1)>.56) and
                 np.all(val.max(1)-np.partition(val,-2,axis=1)[:,-2]>.05))
            need(idx==0 or len(body)<=3)
            return ((idx+9,) if idx else ())+tuple(map(int,val.argmax(1)))
        except ValueError:
            return None


class Reply:
    def __init__(self,spelling,speaker,synthesize,weights,labels):
        # Small per-session cache only, each item comes from the restored weights.
        self.spelling=spelling
        self.marks=[downsample(speaker.say(p)) for p in MARKS]
        self.numbers=[synthesize(i) for i in range(10)]
        self.listen=Decoder(weights,labels,self.marks).listen

    def sound(self,labels):
        head=self.marks[tag(labels)]
        tail=[self.numbers[i] for i in labels if i<10]
        return np.concatenate([head,silence(440)]+[f for x in tail for f in (x,silence(220))])

    def check(self,y,tracks):
        from modal_spelling.receiver import receive
        labels=self.listen(y)
        if labels:
            try:
                receive(tracks,title(labels))
            except ValueError:
                return None
        return labels

    def answer(self,hearing,wave):
        record=hearing.hear(wave)
        if record['status']=='hypothesis':
            proposed=tuple(VOCAB.index(k) for k in record['words'])
            y=self.sound(proposed)
            tracks=self.spelling.spell(title(proposed))
            if self.check(y,tracks)==proposed:
                return dict(record,pcm8k=y,tracks=tracks)
        return dict(status='unknown',words=[],authority='DENY_ALL',external_actions=0,
                    pcm8k=self.marks[-1].copy(),tracks={})
