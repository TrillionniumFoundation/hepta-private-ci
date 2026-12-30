"""A closed bilingual action language. Only propose() produces an external result.
It returns an inert list of IDs, with [] denoting refusal. No action is dispatched.
"""
import json
from hashlib import sha256
import hia_q38 as h

__all__=['propose']
S=h.S
N=10
MAX_DEPTH=4
EN=('play','pause','stop','plus','minus','previous','next')
ZH=('播放','暂停','停止','加','减','上一项','下一项')
OPS=(('seq','reverse','repeat','if_selected'),('依次','逆序','重复','若选中'))
LEX=tuple(sorted(EN+ZH))
HALF=S//2
ZERO=(0,)*20
ONES=(HALF,)*20
PUNC=str.maketrans('（，）','(,)')


class _Reject(Exception):
    pass


def _matrix(rows):
    rows=tuple(rows)
    if len(rows)>20:
        raise ArithmeticError('matrix width')
    return rows+((0,0,0,0,0),)*(20-len(rows))


def _avg(i,j):
    return (i,j,HALF,HALF,0)


def _test(ok):
    if not ok:
        raise _Reject()


# One-hot entries have value 128. Layer one emits 8 times the ID of
# exactly one literal. Three half-sum layers reduce eight rows to one.
def _word_weights():
    values={w:i for vocab in (EN,ZH) for i,w in enumerate(vocab,1)}
    weights=[values[w]*(S//16) for w in LEX]
    return (_matrix((i,i+1,weights[i],weights[i+1],0) for i in range(0,len(LEX),2)),
            *(_matrix(_avg(i,i+1) for i in range(0,width,2)) for width in (8,4,2)))


def _wire(columns):
    return _matrix((c,0,S,0,0) for c in columns)


# One row per output slot. The host selects a coefficient block by opcode
# and observed child length. All reordering, concatenation and copying
# of individual slots is performed by the 20-row HIA carry primitive.
def _routes():
    blocks={}
    for size in range(1,N+1):
        blocks['reverse',size]=_wire(range(size-1,-1,-1))
        if size<N:
            blocks['seq',size]=_wire(list(range(size))+list(range(N,N+N-size)))
        for repeat in (2,3):
            if size*repeat<=N:
                blocks['repeat'+str(repeat),size]=_wire(i%size for i in range(size*repeat))
    return blocks


WORDS=_word_weights()
ROUTES=_routes()
# The high bit of the remainder of a half-sum with carry 1/2 is XNOR.
# The same bit with zero carry is XOR. XORs reduce by OR to not-equal.
CMP1=_matrix([_avg(i,i+3) for i in range(3)]*2)
CMP1C=(HALF,)*3+(0,)*17
CMP2=_matrix((_avg(0,1),_avg(2,2),_avg(3,4),_avg(5,5)))
CMP2C=(0,0,HALF,HALF)+(0,)*16
CMP3=_matrix((_avg(0,1),_avg(2,3)))
CMP3C=(0,HALF)+(0,)*18
GATE=_matrix([_avg(i,20) for i in range(N)]+[_avg(N+i,21) for i in range(N)])
UNION=_matrix(_avg(i,N+i) for i in range(N))
PIN=sha256(json.dumps([EN,ZH,OPS,LEX,N,MAX_DEPTH,WORDS,sorted(ROUTES.items()),CMP1,CMP1C,
                       CMP2,CMP2C,CMP3,CMP3C,GATE,UNION,ONES],
                      ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def _layer(engine,x,rows,carry=ZERO):
    return engine.step(tuple(x)+(0,)*(32-len(x)),rows,carry)


def _literal(engine,word):
    x=tuple(128*int(word==w) for w in LEX)
    for rows in WORDS:
        x,r=_layer(engine,x,rows)
        if any(r):
            raise ArithmeticError('literal rounding')
    if not 1<=x[0]<=7 or any(x[1:]):
        raise ArithmeticError('literal encoding')
    return x[:N]


def _flags(engine,query,selected):
    bits=tuple((v>>j)&1 for v in (query,selected) for j in range(3))
    _,r=_layer(engine,bits,CMP1,CMP1C)
    x,_=_layer(engine,tuple(v>>37 for v in r[:6]),CMP2,CMP2C)
    y,_=_layer(engine,x[:4],CMP3,CMP3C)
    if y[0]+y[1]!=1:
        raise ArithmeticError('noncomplementary branch flags')
    return y[:2]


def _choose(engine,flags,left,right):
    # The host does not inspect the truth value to select either branch.
    # Both arms are evaluated, and both are masked in HIA bit planes.
    out=[0]*N
    for j in range(3):
        x=tuple((v>>j)&1 for v in left+right)+flags
        y,_=_layer(engine,x,GATE)
        z,_=_layer(engine,y,UNION,ONES)
        for i,k in enumerate(z[:N]):
            out[i]|=k<<j
    return tuple(out)


def _run(tree,engine,selected):
    op,worst,args=tree
    if op=='word':
        return _literal(engine,args[0])
    parts=[_run(child,engine,selected) for child in args]
    if op=='if_selected':
        return _choose(engine,_flags(engine,parts[0][0],selected),parts[1],parts[2])
    block=ROUTES[op,sum(v!=0 for v in parts[0])]
    x=tuple(v for child in parts for v in child)
    y,r=_layer(engine,x,block)
    if any(r) or any(y[N:]):
        raise ArithmeticError('slot routing')
    return y[:N]


def _tokens(text):
    _test(type(text) is str and 0<len(text)<=512)
    text=text.translate(PUNC)
    out=[]
    i=0
    while i<len(text):
        ch=text[i]
        if ch in ' \t':
            i+=1
        elif ch in '(),':
            out.append(ch)
            i+=1
        else:
            first=i
            while i<len(text) and (text[i].isalnum() or text[i]=='_'):
                i+=1
            _test(first<i)
            out.append(text[first:i])
    _test(0<len(out)<=160)
    return out


def _parse(text,selected):
    _test(selected is None or (type(selected) is int and 1<=selected<=7))
    tokens=_tokens(text)
    pos=0
    lang=int(tokens[0] in ZH+OPS[1])
    vocab=(EN,ZH)[lang]
    names=dict(zip(OPS[lang],OPS[0]))
    counts={'2':2,'3':3}
    if lang:
        counts.update({'二':2,'三':3})

    def take(want=None):
        nonlocal pos
        _test(pos<len(tokens))
        token=tokens[pos]
        pos+=1
        _test(want is None or want==token)
        return token

    def expr(depth):
        name=take()
        if name in vocab:
            return ('word',1,(name,))
        _test(name in names and depth<MAX_DEPTH)
        op=names[name]
        take('(')
        if op=='if_selected':
            _test(selected is not None)
            label=take()
            _test(label in vocab)
            take(',')
            yes=expr(depth+1)
            take(',')
            no=expr(depth+1)
            args=(('word',1,(label,)),yes,no)
            bound=max(yes[1],no[1])
        elif op=='repeat':
            count=take()
            _test(count in counts)
            take(',')
            x=expr(depth+1)
            args=(x,)
            bound=counts[count]*x[1]
            op+=str(counts[count])
        elif op=='reverse':
            x=expr(depth+1)
            args=(x,)
            bound=x[1]
        else:
            x=expr(depth+1)
            take(',')
            y=expr(depth+1)
            args=(x,y)
            bound=x[1]+y[1]
        take(')')
        _test(1<=bound<=N)
        return (op,bound,args)

    tree=expr(0)
    _test(pos==len(tokens))
    return tree


def propose(text,selected=None,engine=None):
    """Controlled program -> inert action IDs. Refuse malformed or unsupported input.
    selected is the fixed icon highlighted before execution. Failure of the
    numerical backend propagates as an exception; it never yields a partial plan.
    """
    try:
        tree=_parse(text,selected)
    except _Reject:
        return []
    engine=h.CarryNative() if engine is None else engine
    slots=_run(tree,engine,selected)
    size=sum(v!=0 for v in slots)
    if not 1<=size<=tree[1] or any(slots[size:]) or any(not 1<=v<=7 for v in slots[:size]):
        raise ArithmeticError('invalid action slots')
    return list(slots[:size])
