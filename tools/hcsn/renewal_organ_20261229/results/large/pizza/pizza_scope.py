"""Post-development controller. Scope edits depend on development diagnostics."""
from pathlib import Path
import sys,hashlib,json,collections
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import pizza_machine as m
from pizza_machine import NUM,SIZE,NOUN,TOP,STYLE,QUANT,DRINK,CAN,VOLUME,NEG,AND,OR,HALF,EMPTY,EOS
from pizza_machine import STOP,HOLD,WRITE,OPEN,FINISH,HEAD,WRAP,TAGS,pack,unpack
CLOSE,FRESH_CLOSE=5,6


def weights(*,arm='scope'):
    if arm not in ('scope','reset','single','nowrap'):raise ValueError('arm')
    w=m.weights(arm='single'if arm=='single'else'main')
    for s in range(32):
        for e in range(16):
            i=16*s+e
            ns,op,tag,root,prev=unpack(w[i])
            if op==STOP:continue
            neg=s%16==NEG
            push=0
            if e in (TOP,STYLE):
                push=1 if neg else 0
                op=FRESH_CLOSE if op==OPEN else CLOSE
            elif e==QUANT:push=3 if neg else 2
            if neg and e==NUM:
                ns,op,tag,root=NEG,HOLD,0,0
            elif neg and e==OR:
                ns=NEG
            if s%16==NOUN and e==NOUN and s<16:
                op=WRITE;root=0
            if arm=='nowrap':push=0
            w[i]=pack(ns,op,tag,root,push)
    if arm=='reset':w[:]=np.tile(w[:16],(32,1))
    return w


def route(row):
    return sum(int(v>0)<<(3-i)for i,v in enumerate(row))


def edit(d,gram,key):
    d[tuple(gram)]=np.array(m.bits(key,4),dtype='<f4')


def lexicon(*,learned=False,hand=False):
    lex=m.lexicon(catalog=not hand)
    for phrase in ('an order','a total of','a side of','a combination of','a mix of'):
        edit(lex,phrase.split(),0)
    for phrase in ('without','no','not','hold','skip','except','exclude','excluding','omit','remove','avoid','minus',
                   'leave off','leave out','do not',"don't","dont",'not include','instead of','free of','make sure no'):
        edit(lex,phrase.split(),NEG)
    for gram in list(lex):
        if route(lex[gram])==CAN and len(gram)>1 and gram[-1]=='of':del lex[gram]
    if learned:update(lex)
    return lex


def update(lex):
    """Optional dev-only aliases and negative markers. No complete input is a key."""
    from pizza_score import labels,tree
    counts=collections.defaultdict(collections.Counter)
    cues=collections.defaultdict(collections.Counter)
    numbers=collections.defaultdict(collections.Counter)
    names={TAGS[i]:i for i in m.CLASS}
    for line in labels('dev'):
        words,nodes=tree(line)
        z=[x.lower().strip('.,?!;:')for x in words]
        used=set()
        span=[]
        negatives={(i,j)for (t,i,j)in nodes if t=='NOT'}
        for (t,i,j)in nodes:
            if t not in names:continue
            used.update(range(i,j))
            span.append((t,i,j))
            if 1<=j-i<=6 and j-i<len(z):
                counts[tuple(z[i:j])][names[t]]+=1
        for t,i,j in span:
            if t not in ('TOPPING','STYLE','QUANTITY'):continue
            for k in (1,2,3):
                if i-k<0 or i-k in used:break
                gram=tuple(z[i-k:i])
                cues[gram][int(any(left==i and end>=j for left,end in negatives))]+=1
        for i,word in enumerate(z[:-1]):
            if word not in ('a','an'):continue
            if i+1 in used:continue
            numbers[tuple(z[i:i+2])][int(i in used)]+=1
    for gram,c in sorted(counts.items()):
        k=max(c,key=lambda event:(c[event],-event))
        if gram not in lex or len(c)==1:edit(lex,gram,k)
    for gram,c in cues.items():
        if gram in lex:continue
        if c[1]>=2 and c[1]>3*c[0]:edit(lex,gram,NEG)
    for gram,c in numbers.items():
        if c[0]>=2 and c[1]==0 and gram not in lex:edit(lex,gram,0)


def dispatch(stream):
    """Only numerical instructions plus immutable copy payload."""
    out=['(ORDER']
    depth=0
    pending=[]
    start=None
    done=False
    def close():
        nonlocal start,depth
        if start is not None:
            out.extend([')']*(1+depth))
            start=None;depth=0
    for (_,op,leaf,subject,push),copy in stream:
        if done or op not in (HOLD,WRITE,OPEN,FINISH,CLOSE,FRESH_CLOSE)or leaf>=len(TAGS)or subject>=len(HEAD):
            return None
        if op==HOLD:
            if leaf or subject or push:return None
            pending.extend(copy);continue
        if op in (OPEN,FRESH_CLOSE,FINISH):close()
        out.extend(pending)
        pending.clear()
        if op==FINISH:
            if copy or leaf or subject or push:return None
            out.append(')');done=True;continue
        if op in (OPEN,FRESH_CLOSE):
            if not subject:return None
            start=len(out);out.append('('+HEAD[subject])
        elif start is None:return None
        if subject:out[start]='('+HEAD[subject]
        for flag in (1,2):
            if push&flag:
                depth+=1
                if depth>3:return None
                out.append('('+WRAP[flag])
        if leaf:
            if not TAGS[leaf]:return None
            out.append('('+TAGS[leaf])
        out.extend(copy)
        if leaf:out.append(')')
        if op in (CLOSE,FRESH_CLOSE):
            out.extend([')']*depth);depth=0
    return ' '.join(out)if done else None


def control(events,port,trace=None):
    state=0
    stream=[]
    for i,(event,copy)in enumerate(events):
        if i>m.MAXLEN or type(event)is not int or not 0<=event<16:return None
        index=state*16+event
        if trace is not None:trace.append(index)
        row=port(index)
        state=row[0]
        stream.append((row,copy))
    return dispatch(stream)


def parse(text,table,lexical):
    events=m.lex(text,lexical)
    if events is None:return None
    return control(events,lambda i:unpack(table(i)if callable(table)else table[i]))


def batch(texts,table,lexical):
    rows=tuple(map(unpack,table))
    if len(rows)!=512:raise ValueError('shape')
    return [control(seq,rows.__getitem__)if(seq:=m.lex(t,lexical))else None for t in texts]


def streams(rows,controller):
    """Only state and event affect addresses. Spans do not enter the numerical controller."""
    state=np.zeros(len(rows),dtype='i8')
    track=[[]for _ in rows]
    indices=[i for i,x in enumerate(rows)if x is not None and len(x)<=m.MAXLEN+1]
    for j in range(m.MAXLEN+1):
        ids=[i for i in indices if j<len(rows[i])]
        if not ids:break
        ev=np.array([rows[i][j][0]for i in ids],dtype='i8')
        if ev.min()<0 or ev.max()>15:raise ValueError('event')
        data=np.asarray(controller(state[ids]*16+ev))
        if data.shape!=(len(ids),16):raise ValueError('dimensions')
        for i,v in zip(ids,data):
            z=unpack(v);state[i]=z[0];track[i].append((z,rows[i][j][1]))
    return [dispatch(t)for t in track]
