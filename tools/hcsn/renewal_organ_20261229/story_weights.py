"""Hand-assign an event field. No task number, stored answer or dataset enters construction."""
import json
from pathlib import Path
import sys
# Operators each own an independently editable enable and indirect-read coefficient.
OPS='hold set copy move acquire detach give uncertain negate pair class_of quality fear purpose edge share past follow body relation inherit'.split()
ACTIONS='move take leave give unknown negative kind color type_fear mood relative'.split()
NOUNS=['']+'Mary John Sandra Daniel Jeff Fred Bill Julie Lily Brian Julius Greg Bernhard Jessica Emily Gertrude Winona Sumit Yann Jason Antoine'.split()
OBJECTS='football milk apple pajamas'.split()
ROOMS='bedroom kitchen garden hallway bathroom office park cinema school'.split()
GROUPS='cat wolf mouse sheep frog lion swan rhino'.split()
COLORS='white yellow gray green'.split()
WANTS='hungry thirsty tired bored'.split()
TOKENS=NOUNS+OBJECTS+ROOMS+GROUPS+COLORS+WANTS
IDS={x.lower():i for i,x in enumerate(TOKENS)}
def layout():
    signals={
        'move':['went','moved','journeyed','travelled','is in'],
        'take':['grabbed','took','got','picked up'],
        'leave':['put down','dropped','discarded','left the'],
        'give':['gave','handed','passed'],
        'unknown':['either'],
        'negative':['not','no longer'],
        'kind':['is a'],
        'color':['is '+c for c in COLORS],
        'type_fear':['afraid'],
        'mood':['is '+m for m in WANTS],
        'relative':['east of','west of','north of','south of','above','below','right of','left of','fits inside','bigger than']}
    vocab=sorted(set(sum(signals.values(),[])))
    encoder=[[int(x in signals[k])for k in ACTIONS]for x in vocab]
    # A direction is represented by displacement of subject relative to complement.
    # Rows of the spatial map are signed. Reversal is a separate, explicit involution.
    dirs={'north of':'n','south of':'s','west of':'w','east of':'e',
          'to the left of':'w','to the right of':'e','above':'n','below':'s',
          'bigger than':'b','fits inside':'f','fit in':'f'}
    goal=[[int(r==v)for r in ROOMS]for v in ['kitchen','kitchen','bedroom','garden']]
    clock={'yesterday':1,'morning':2,'afternoon':3,'evening':4}
    reg=[[int(t!='hold'),int(t in ('copy','acquire','body','share','follow','inherit'))]for t in OPS]
    reg.extend([[0,0]for _ in range(32-len(reg))])
    return dict(lexemes=vocab,affine=encoder,actions=ACTIONS,events=OPS,weights=reg,
        scalar=dict(conjunction=1,pronoun=1,chronological=1,multihop=1,second=1),
        features=TOKENS,directions=dirs,opposite=[0,2,1,4,3,6,5],axes=['','n','s','w','e','b','f'],
        vector=[[0,0],[0,1],[0,-1],[-1,0],[1,0],[0,0],[0,0]],motive=goal,time=clock,
        plural={'cats':'cat','wolves':'wolf','mice':'mouse','sheep':'sheep'},
        count=['none','one','two','three','four'])
def encode(q):return (json.dumps(q,sort_keys=True,indent=1)+'\n').encode()
if __name__=='__main__':sys.stdout.buffer.write(encode(layout()))
