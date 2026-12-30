"""Independent symbolic SCAN interpreter. Not imported by the threshold model."""
from itertools import product
from random import Random
import re


VERBS=('walk','run','look','jump')
PATTERN=re.compile(r'(walk|run|look|jump|turn)(?: (opposite|around))?(?: (left|right))?(?: (twice|thrice))?')


def single(clause):
    m=PATTERN.fullmatch(clause)
    if not m:
        return None
    verb,modifier,direction,mult=m.groups()
    if (modifier or verb=='turn') and not direction:
        return None
    base=() if verb=='turn' else ('I_'+verb.upper(),)
    turn=() if direction is None else ('I_TURN_'+direction.upper(),)
    if modifier=='around':
        action=(turn+base)*4
    elif modifier=='opposite':
        action=turn*2+base
    else:
        action=turn+base
    return action*{None:1,'twice':2,'thrice':3}[mult]


def reference(text):
    if type(text) is not str or len(text)>1800 or not text.isascii():
        return None
    seq=' '.join(text.split())
    pieces=re.split(r' (and|after) ',seq)
    if len(pieces)>63:
        return None
    head=single(pieces[0])
    if head is None:
        return None
    for op,tail in zip(pieces[1::2],pieces[2::2]):
        result=single(tail)
        if result is None:
            return None
        head=head+result if op=='and' else result+head
    return head


def phrases():
    for verb in VERBS+('turn',):
        for direction in ('','left','right'):
            if verb=='turn' and not direction:
                continue
            for modifier in ('','opposite','around'):
                if modifier and not direction:
                    continue
                for multiple in ('','twice','thrice'):
                    yield ' '.join(x for x in (verb,modifier,direction,multiple) if x)


def generated():
    bank=list(phrases())
    yield 'one',bank
    yield 'two',[a+' '+op+' '+b for a,op,b in product(bank,('and','after'),bank)]
    rng=Random(33611)
    for size in (3,8,16,32):
        batch=[]
        for _ in range(192):
            cmd=rng.choice(bank)
            for _ in range(size-1):
                cmd+=' '+rng.choice(('and','after'))+' '+rng.choice(bank)
            batch.append(cmd)
        yield 'extra_'+str(size),batch
    yield 'maximum',[' and '.join(['jump around right thrice']*32)]


def invalid():
    return ['', '   ',None,7,'jump and','turn','turn twice','twice walk','left turn',
        'after walk','look twice twice','run walk','run jumps','walk around','jump both',
        'turn left right','turn opposite','run twice around left','and turn left','walk turn right',
        'run and after jump','run after and jump','run opposite left twice thrice','walk thrice after',
        'turn left around', 'run thrice thrice','look around left opposite', 'jump Jump',
        'walk\x00 and jump','jump around twice right', 'turn opposite around left',
        ' and '.join(['jump']*33),' after '.join(['look around left thrice']*33)]
