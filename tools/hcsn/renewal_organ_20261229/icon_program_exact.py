"""Post-freeze fix for mutually exclusive long branches.
Same single propose(text,selected=None,engine=None) interface and same HIA weights.
The host checks resource bounds separately for each possible fixed selection.
"""
from icon_program import _test,_tokens,_Reject,_run,h,EN,ZH,OPS,MAX_DEPTH,N,PIN

__all__=['propose']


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
            return ('word',(1,)*7,(name,))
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
            args=(('word',(1,)*7,(label,)),yes,no)
            bound=tuple(a if i==vocab.index(label) else b
                        for i,(a,b) in enumerate(zip(yes[1],no[1])))
        elif op=='repeat':
            count=take()
            _test(count in counts)
            take(',')
            x=expr(depth+1)
            args=(x,)
            bound=tuple(counts[count]*a for a in x[1])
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
            bound=tuple(a+b for a,b in zip(x[1],y[1]))
        take(')')
        _test(all(1<=v<=N for v in bound))
        return (op,bound,args)

    tree=expr(0)
    _test(pos==len(tokens))
    return tree


def propose(text,selected=None,engine=None):
    """No dispatch. Refuse if any subexpression on ANY fixed focus could overflow."""
    try:
        tree=_parse(text,selected)
    except _Reject:
        return []
    engine=h.CarryNative() if engine is None else engine
    slots=_run(tree,engine,selected)
    size=sum(v!=0 for v in slots)
    if size!=tree[1][0 if selected is None else selected-1]:
        raise ArithmeticError('declared and observed action lengths differ')
    if any(slots[size:]) or any(not 1<=v<=7 for v in slots[:size]):
        raise ArithmeticError('invalid action slots')
    return list(slots[:size])
