"""Numerical projection for the private literal-and-role task.
Application and media observer have no synthetic oracle imports.
"""
from pathlib import Path
import sys,json,hashlib,struct,base64
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from pizza_autorun import read,pack,sha,write
import pizza_machine as m
import pizza_scope as s
import pizza_hia as h
import pizza_autolex as a
from pizza_autoport import Port

INPUT='c80aad812cfa9d1143dcf28c7d950e36a1895b9356d2bebda89b3f46872214f9'
WEIGHTS='de060e4e71f97fdca912344c223e75d48bf2bc65b97548a49e90ba61def6b6ed'
BASE='7953f497457223bcda952192c41dc1cd0b924f0e2df9e2cdbe1417025d1703b1'
WORDS='6448ea35330167d3ca56b79f203e167a38f4c5f11c2b5782d26cc15a453f509a'
NAMES={1:'COUNT',2:'SIZE',4:'TOPPING',5:'STYLE',6:'AMOUNT',7:'DRINK',8:'PACK',9:'VOLUME',10:'OMIT'}
REGULAR=(1,2,4,5,6,7,8,9,10)
ROTATE=dict(zip(REGULAR,REGULAR[1:]+REGULAR[:1]))
def demand(ok):
    if not ok:raise ValueError('invalid role draft')
def redirect(masks):
    def spin(bits):
        return sum(1<<ROTATE.get(i,i)for i in range(16)if bits>>i&1)
    x,y=json.loads(masks)
    return pack([[[q,[spin(r)for r in v]]for q,v in x],[[q,spin(v)]for q,v in y]])
def ports():
    z=read(ROOT/'pizza_panel_weights.json',WEIGHTS)
    payload=base64.b64decode(z['f32le'],validate=True)
    masks=pack(z['masks'])
    demand(sha(pack(z['words'])+payload+masks)==z['signature']==WORDS)
    lex=s.lexicon()
    reference=Port(lex,z['words'],payload,masks)
    roles={w:s.route(reference.rows[i])for w,i in reference.ids.items()}
    journal=a.Patch(lex,{}, {},{})
    def snapshot(state,masks):
        names=sorted(state)
        raw=np.asarray([a.bits(state[w])for w in names],dtype='<f4').tobytes()
        fp=sha(pack(names)+raw+masks)
        return fp,Port(lex,names,raw,masks)
    base=snapshot(journal.edits,masks)
    receipt=journal.commit(journal.ticket(),roles)
    active=snapshot(journal.edits,masks)
    demand(active[0]==WORDS)
    journal.undo(receipt)
    revert=snapshot(journal.edits,masks)
    demand(base[0]==revert[0]and journal.generation==2)
    bad={w:ROTATE[v]for w,v in roles.items()}
    return {'parent':base,'edited':active,'undo':revert,'wrong':snapshot(bad,redirect(masks)),
            'rows_only':snapshot(bad,masks)}
def validate(item):
    demand(isinstance(item,dict)and set(item)=={'text','focus'})
    text,word=item['text'],item['focus']
    demand(isinstance(text,str)and isinstance(word,str)and text.isascii()and word.isalpha()
           and word.isascii()and word.islower()and len(word)<=8 and word!='none'
           and text.split().count(word)==1 and 2<=len(text.split())<=m.MAXLEN)
    return text,word
def trace(events,W):
    state=0;stream=[]
    for role,span in events:
        idx=state*16+role
        value=int.from_bytes(np.packbits(W[idx]>0).tobytes(),'big')
        state=value>>11
        stream.append([role,value,len(span)])
    return stream
def read_signal(item,signals,tree):
    text,word=validate(item)
    if not tree:return None
    tokens=tree.split()
    if [c for c in tokens if c!=')'and not c.startswith('(')]!=text.split():return None
    if tokens.count(word)!=1:return None
    target=text.split().index(word);i=tokens.index(word)
    pos=0
    for role,v,n in signals:
        if pos<=target<pos+n:
            leaf=(v>>4)&15
            op=(v>>8)&7
            if op not in (m.WRITE,m.OPEN,s.CLOSE,s.FRESH_CLOSE):return None
            if role==10:
                if leaf!=0 or i+1>=len(tokens)or tokens[i+1]!='(NOT':return None
            else:
                if role not in m.CLASS or leaf!=role:return None
                stack=[]
                for p in tokens[:i]:
                    if p.startswith('('):stack.append(p[1:])
                    elif p==')':
                        if not stack:return None
                        stack.pop()
                if not stack or stack[-1]!=m.TAGS[leaf]:return None
            return [NAMES[role],word.upper()]
        pos+=n
    return None
def run(deps):
    data=read(ROOT/'pizza_panel_input.json',INPUT)
    W=s.weights();demand(sha(W.tobytes())==BASE)
    engine=h.Engine(deps)
    result={}
    for epoch,(name,(fp,lx))in enumerate(ports().items()):
        rows=[lx.encode(validate(t)[0])for t in data]
        hardware=h.batch(engine,rows,W)
        demand(hardware==s.streams(rows,lambda indices:W[indices]))
        payload=[]
        for cmd,events,tree in zip(data,rows,hardware):
            signals=trace(events,W)
            out=read_signal(cmd,signals,tree)
            payload.append(dict(signals=signals,focus=cmd['focus'],text=cmd['text'],output=out,top=tree))
        result[name]=dict(epoch=epoch,weights=fp,items=payload)
    demand(result['parent']['items']==result['undo']['items'])
    return dict(version=1,source=INPUT,controller=BASE,arms=result,hia=engine.details())
def mobile(data):
    # No expected labels. The endpoint is free to recompute output from packets and tree.
    return dict(version=1,source=data['source'],controller=data['controller'],arms={name:r for name,r in data['arms'].items()if name!='rows_only'})
if __name__=='__main__':
    target=Path(sys.argv[2]);result=run(sys.argv[1])
    print(write(target/'packet.json',result),write(target/'mobile.json',mobile(result)))
