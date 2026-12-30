"""Slot columns are addressed by task and original entity, not by utterance identity."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
from types import MappingProxyType

HERE = Path(__file__).resolve().parent
LABEL_DIGEST = 'b5365f085315b0b904ad3f800eccf84a26da132bbb3d945ea23d1668e19077c5'
raw = (HERE/'LABELS.json').read_bytes()
if sha256(raw).hexdigest()!=LABEL_DIGEST:
    raise ValueError('unknown entity schema')
LABELS = MappingProxyType({k:tuple(v) for k,v in json.loads(raw).items()})
ADDRESSES = tuple((t,s) for t,labels in LABELS.items() for s in labels)
INDEX = MappingProxyType({pair:i for i,pair in enumerate(ADDRESSES)})
CHANNELS = {'quote':16,'lexicon':15,'syntax':14,'position':12,'case':11,'residual':9}
# Each sparse row below is activated once by a local syntactic or orthographic cue.
VOTES = {
    'add_default':('AddToPlaylist',{'artist':10,'entity_name':6}),
    'work_words':('AddToPlaylist',{'entity_name':8}),
    'long_work':('AddToPlaylist',{'entity_name':9}),
    'artist_link':('AddToPlaylist',{'artist':8}),
    'music_default':('PlayMusic',{'artist':10,'track':5,'album':5,'playlist':5,'genre':3}),
    'collection':('PlayMusic',{'playlist':16}),
    'style':('PlayMusic',{'genre':15}),
    'performed_by':('PlayMusic',{'artist':15}),
    'credit_follows':('PlayMusic',{'album':12,'track':8}),
    'explicit_album':('PlayMusic',{'album':16}),
    'explicit_track':('PlayMusic',{'track':16}),
    'station_follows':('PlayMusic',{'playlist':8,'artist':1}),
    'long_title':('PlayMusic',{'track':9,'album':4}),
    'described_artist':('PlayMusic',{'artist':6}),
}
CAPACITY = 4
CUT = ' \t\n\r,.;:?!…'
MASK = '\x00'


def compiled():
    rows = {k:[v]*len(ADDRESSES) for k,v in CHANNELS.items()}
    for cue,(task,votes) in VOTES.items():
        rows[cue] = [votes.get(slot,0) if name==task else 0 for name,slot in ADDRESSES]
    return dict(addresses=ADDRESSES,threshold=9,min_gap=2,occurrences=CAPACITY,rows=rows)


def canonical():
    return json.dumps(compiled(),indent=1,sort_keys=True)+'\n'


class Weights:
    def __init__(self,edits=None):
        serialized = (HERE/'WEIGHTS.json').read_text()
        if serialized!=canonical():
            raise ValueError('stale compiled field')
        doc = json.loads(serialized)
        self.threshold,self.gap = doc['threshold'],doc['min_gap']
        edits = {} if edits is None else edits
        if type(edits) is not dict:
            raise ValueError('invalid edits')
        for key,value in edits.items():
            if (type(key) is not tuple or len(key)!=3 or key[:2] not in INDEX or key[2] not in doc['rows']
                    or type(value) is not int or not 0<=value<=16):
                raise ValueError('invalid local weight')
            doc['rows'][key[2]][INDEX[key[:2]]] = value
        self.rows = MappingProxyType({k:tuple(v) for k,v in doc['rows'].items()})


@lru_cache(maxsize=256)
def phrase(words):
    choices = '|'.join(re.escape(k) for k in sorted(words.split('|'),key=len,reverse=True))
    return re.compile(r"(?<!\w)(?:"+choices+r")(?!\w)",re.I)


def trim(text,a,b,chars=CUT):
    while a<b and text[a] in chars:
        a+=1
    while b>a and text[b-1] in chars:
        b-=1
    return a,b


class Tape:
    """Original offsets, masked recognized spans, and local evidence channels."""
    def __init__(self,task,text,model):
        self.task,self.text,self.model = task,text,model
        self.mask = text
        self.rows = []
        self.review = set()

    def hide(self,a,b):
        self.mask = self.mask[:a]+MASK*(b-a)+self.mask[b:]

    def propose(self,slot,a,b,channel='syntax',chars=CUT):
        a,b = trim(self.text,a,b,chars)
        if a>=b or MASK in self.mask[a:b]:
            return
        col = INDEX[(self.task,slot)]
        score = self.model.rows[channel][col]
        self.hide(a,b)
        if score:
            self.rows.append((a,b,slot,score,channel))

    def vote(self,a,b,features):
        a,b = trim(self.text,a,b)
        if a>=b or MASK in self.mask[a:b]:
            return
        labels = LABELS[self.task]
        scores = sorted(((sum(self.model.rows[f][INDEX[self.task,slot]] for f in set(features)),slot)
                         for slot in labels),reverse=True)
        score,slot = scores[0]
        self.hide(a,b)
        if score==0:
            return
        if score-scores[1][0]<self.model.gap:
            self.review.update(s for v,s in scores if score-v<self.model.gap and v>0)
        else:
            self.rows.append((a,b,slot,score,'vote'))

    def lex(self,groups,lower=False,channel='lexicon'):
        options = []
        for slot,words in groups.items():
            weight = self.model.rows[channel][INDEX[(self.task,slot)]]
            if not weight:
                continue
            for m in phrase(words).finditer(self.mask):
                if lower and m[0][0].isupper() and m.start()>0:
                    continue
                options.append((-weight,-len(m[0]),m.start(),m.end(),slot))
        for neg,_,a,b,slot in sorted(options):
            if MASK in self.mask[a:b]:
                continue
            ties = {s for n,_,i,j,s in options if i==a and j==b and n-neg<self.model.gap}
            if len(ties)>1:
                self.review.update(ties)
                self.hide(a,b)
            else:
                self.propose(slot,a,b,channel)

    def regex(self,slot,pattern,channel='syntax',group=0,flags=re.I,chars=CUT):
        for m in re.finditer(pattern,self.mask,flags):
            self.propose(slot,*m.span(group),channel,chars)

    def remains(self):
        return [m.span() for m in re.finditer(r'[^\x00]+',self.mask)]

    def finish(self):
        slots,spans = {},[]
        for a,b,slot,score,channel in sorted(self.rows):
            value = self.text[a:b]
            if (score<self.model.threshold or len(value.encode('utf8'))>96
                    or len(slots.get(slot,[]))>=CAPACITY):
                self.review.add(slot)
                continue
            spans.append(dict(slot=slot,start=a,end=b,value=value))
            slots.setdefault(slot,[]).append(value)
        for key in self.review:
            slots.pop(key,None)
        spans = [s for s in spans if s['slot'] not in self.review]
        return dict(task=self.task,spans=spans,slots=slots,review=sorted(self.review),
                    authority='DENY_ALL',executed=False)


if __name__=='__main__':
    print(canonical(),end='')
