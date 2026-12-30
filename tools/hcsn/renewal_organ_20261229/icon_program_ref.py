"""Independent expression generator and Python reference. No model or HIA imports.
Integer atoms, tuples for 'cat', 'flip', 'copies' and 'case'. No model predictions
or test string parser enter the answer computation.
"""
from itertools import product,permutations
from random import Random

SEED=748162
ID=tuple(range(1,8))
LABELS=(('','play','pause','stop','plus','minus','previous','next'),
        ('','播放','暂停','停止','加','减','上一项','下一项'))
TERMS=({'cat':'seq','flip':'reverse','copies':'repeat','case':'if_selected'},
       {'cat':'依次','flip':'逆序','copies':'重复','case':'若选中'})


def interpret(tree,focus):
    if isinstance(tree,int):
        return [tree]
    op,*params=tree
    if op=='cat':
        return interpret(params[0],focus)+interpret(params[1],focus)
    if op=='flip':
        return list(reversed(interpret(params[0],focus)))
    if op=='copies':
        return interpret(params[1],focus)*params[0]
    if op=='case':
        branch=1 if params[0]==focus else 2
        return interpret(params[branch],focus)
    raise ValueError(op)


def render(tree,lang):
    if isinstance(tree,int):
        return LABELS[lang][tree]
    op,*args=tree
    if op=='copies':
        count=('','', '二','三')[args[0]] if lang else str(args[0])
        words=[count,render(args[1],lang)]
    else:
        words=[render(a,lang) for a in args]
    left,comma,right='（，）' if lang else '(,)'
    return TERMS[lang][op]+left+comma.join(words)+right


def worst(tree):
    if isinstance(tree,int):
        return 1
    op,*args=tree
    if op=='cat':
        return sum(map(worst,args))
    if op=='copies':
        return args[0]*worst(args[1])
    if op=='flip':
        return worst(args[0])
    return max(map(worst,args[1:]))


def shallow():
    yield from ID
    for a in ID:
        yield ('flip',a)
        for k in (2,3):
            yield ('copies',k,a)
    for a,b in product(ID,repeat=2):
        yield ('cat',a,b)
        for cond in ID:
            yield ('case',cond,a,b)


def primitive_book():
    return {(render(t,l),q):interpret(t,q) for t in shallow() for l in (0,1) for q in ID}


def new_form(rng,height,allow_case):
    if height==0:
        return rng.choice(ID)
    options=['cat','flip','copies']
    if allow_case:
        options.append('case')
    op=rng.choice(options)
    a=new_form(rng,height-1,allow_case)
    if op=='flip':
        return (op,a)
    if op=='copies':
        return (op,rng.choice((2,3)),a)
    b=new_form(rng,rng.randrange(height),allow_case)
    if rng.randrange(2):
        a,b=b,a
    return (op,a,b) if op=='cat' else ('case',rng.choice(ID),a,b)


def unseen():
    # Include all four operators and a length-changing branch in every
    # member of the first stratum. Others are stratified by exact depth.
    rng=Random(SEED)
    seen=set()
    for a,b in permutations(ID,2):
        c,d=[k for k in ID if k not in (a,b)][:2]
        t=('cat',('copies',2,('case',a,('cat',b,c),d)),('flip',('cat',a,b)))
        seen.add(t)
        yield 'four_ops',t
    for height in (2,3,4):
        for varying in (False,True):
            kept=0
            while kept<28:
                t=new_form(rng,height,varying)
                if t in seen or worst(t)>10:
                    continue
                answers={tuple(interpret(t,k)) for k in ID}
                if varying and len(answers)==1:
                    continue
                seen.add(t)
                kept+=1
                yield 'depth%d_%s'%(height,'conditional' if varying else 'plain'),t


def scope_pairs():
    for a,b,c in permutations(ID,3):
        # Same lexical actions and operator multiset but different scope.
        yield ('cat',('flip',('cat',a,b)),c),('flip',('cat',('cat',a,b),c))


def invalid():
    for bad in ('',' ',None,False,1,[],{},'play'*130,'play play','不要播放','do not play',
                'cancel seq(play,pause)','seq(play,pause) cancel','play!','play?', 'Play','play\n',
                'plаy','p l a y','play0','playback','播放吗','播放还是暂停','若选中（播放，暂停）',
                'seq(play)','seq()','seq(play,pause,next)','seq(play,,pause)',
                'seq(,play)','seq(play,pause','seq(play,pause))','reverse(play,pause)',
                'reverse()','reverse(if_selected(future,play,pause))','if_selected(play,stop)',
                'if_selected(seq(play,pause),next,stop)','if_selected(play,stop,broken)',
                'if_selected(play,stop,repeat(4,next))','if_selected(play,stop,repeat(3,repeat(2,seq(play,pause))))',
                'repeat(2.0,pause)','repeat(0,next)','repeat(1,next)','repeat(02,next)',
                'repeat(4,next)','repeat(-2,next)','重复（四，下一项）',
                'repeat(二,next)','seq(播放,stop)','依次（play，暂停）','逆序（reverse（播放））',
                'reverse(reverse(reverse(reverse(reverse(play)))))',
                'repeat(2,repeat(3,seq(play,pause)))','重复（三，重复（二，依次（播放，暂停）））',
                '播放\x00','pause;stop','play|pause','seq(play,pause) '+(' '*520)):
        yield bad,1
    for bad_focus in (0,8,-1,1.0,True,False,'1',[],{}):
        yield 'pause',bad_focus
    for lang in (0,1):
        s=render(('cat',3,('case',1,4,7)),lang)
        yield s,None
        for label in LABELS[lang][1:]:
            yield label+'?',1
            yield label+label,1
            yield label+'\n',1
