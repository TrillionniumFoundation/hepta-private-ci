"""Handwritten syntax only. Reader sees only text, question and a field."""
from itertools import product
HELD=(('comfort','comforted'),('greet','greeted'),('salute','saluted'),
      ('warn','warned'),('encourage','encouraged'),('notice','noticed'))
NAMES=(('Iris','Vera','Leon','Juno'),('Anya','Orla','Liam','Brin'),
       ('Ivan','Nora','Oren','Iona'),('Niko','Yara','Rina','Omar'))
DEV=('Miro','Alba','Dara','Vera')


def parts(key,names):
    a,b,c,d=names
    anchor=f'{b} was someone {a} {key}.'
    return [(f'{b} {key} {a}.',f'{a} later in the same week publicly {key} {c}.',c),
            (anchor,f'{a} never once in his entire life publicly {key} {c}.',b),
            (anchor,f'{a} ate lunch and {d} {key} {c}.',b),
            (anchor,f'{a} heard that {d} {key} {c}.',b)]


def held(key,stem):
    for names,order,wording in product(NAMES,range(2),range(2)):
        q=f'Who did {names[0]} {stem}?' if not wording else f'Who was {key} by {names[0]}?'
        for j,(first,second,answer) in enumerate(parts(key,names)):
            text=' '.join([first,second] if not order else [second,first])
            yield ('template',j,order,wording,text,q,answer)


def drift(key,stem):
    for a,b,c,d in NAMES:
        other=f'{b} {key} {a}. '
        prior=f'{b} was someone {a} {key}. '
        q=f'Who did {a} {stem}?'
        for label,text,expect in [
            ('shared_subject',other+f'{a} stood up and {key} {c}.',c),
            ('with_phrase',other+f'{a} together with {d} {key} {c}.',c),
            ('negative_idiom',other+f'{a} never failed to mention that he {key} {c}.',c),
            ('short_negation',prior+f'{a} never {key} {c}.',b),
            ('passive',f'{a} was {key} by {b}. {c} was {key} by {a}.',c),
            ('relative',prior+f'{d} {key} {c}.',b),
            ('quote',prior+f'{a} heard that {d} very quietly {key} {c}.',b),
            ('gapped',other+f'{a} later in the week after the trip to the region publicly {key} {c}.',c)
        ]:yield label,text,q,expect


def ambiguous():
    stem='praise'
    q='Who did Miro praise?'
    ref='Alba met Dara before Miro praised her.'
    return [('referent_A',ref,q,'Alba'),('referent_B',ref,q,'Dara'),
       ('two_answers','Miro praised Alba. Miro praised Dara.',q,None),
       ('two_objects','Miro praised Alba and Dara.',q,None),
       ('not_asserted','Miro never praised Dara.',q,None),
       ('overlap','Alba was someone Miro praised. Miro never once in his entire life publicly praised Dara and Miro praised Vera.',q,None),
       ('unknown_predicate','Miro admired Dara.','Who did Miro admire?',None)]
