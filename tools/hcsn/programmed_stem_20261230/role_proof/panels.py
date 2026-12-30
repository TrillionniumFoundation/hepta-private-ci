"""A factorial design over small hand-authored facts. All content is synthetic."""
from itertools import product

NAMES=(('Miro','Dara','Alba','Vera'),('Grant','Dara','Alba','Vera'))
VERBS=(('invite','invited','invite','invited'),
       ('appoint','appointed','nominate','nominated'),
       ('protect','protected','defend','defended'))


def clause(actor,verb,patient,voice,gap):
    adv='quietly ' if gap else ''
    if voice:return f'{patient} was {adv}{verb} by {actor}'
    return f'{actor} {adv}{verb} {patient}'


def constructed():
    # The actor pair is exchanged, with the anchor held fixed in both queries.
    for identity,event,sep,order,voice1,voice2,gap,role,style,swap in product(
            range(2),range(3),*[range(2)]*8):
        a,b,c,d=NAMES[identity]
        verb,past,syn,synpast=VERBS[event]
        subject1,subject2=(c,a) if swap else (a,c)
        s1=clause(subject1,past,b,voice1,gap)
        s2=clause(subject2,past,d,voice2,1-gap)
        parts=(s2,s1) if order else (s1,s2)
        doc=('. ' if sep==0 else ' and ').join(parts)+'.'
        if role==0:
            question=f'Who {past} {b}?' if not style else f'By whom was {b} {synpast}?'
            expected=subject1
        else:
            question=f'Who did {a} {verb}?' if not style else f'Who was {synpast} by {a}?'
            expected=d if swap else b
        assert doc.count(expected)==1
        pos=doc.index(expected)
        yield ((identity,event,sep,order,voice1,voice2,gap,role,style,swap),
               doc,question,(pos,pos+len(expected)))


def boundaries():
    return [
        ('polysemy_A','Rangers found Delta. Miners found Delta.','Who established Delta?','Rangers'),
        ('polysemy_B','Rangers found Delta. Miners found Delta.','Who established Delta?','Miners'),
        ('ambiguous_name','Grant invited Miro. Miro invited Dara.','Who did Grant invite?','Miro'),
        ('phrase','Miro invited Ada Lane.','Who did Miro invite?','Ada Lane'),
        ('long','Miro '+'often '*8+'invited Dara.','Who invited Dara?','Miro'),
        ('copied','Miro invited Dara. Miro invited Dara.','Who did Miro invite?','Dara'),
        ('conflicting','Miro invited Dara. Miro invited Vera.','Who did Miro invite?',None),
        ('negative','Miro never invited Dara.','Who did Miro invite?',None),
        ('joint','Miro invited Dara and defeated Vera.','Who did Miro invite and defeat?',None),
        ('occlusion','Miro invited Dara and Alba invited Vera.','Who did Miro invite?','Dara'),
        ('unrelated','Miro invited Dara and Alba defeated Vera.','Who did Miro defeat?',None),
        ('repeated','Miro invited Miro.','Who did Miro invite?','Miro'),
        ('modal','Will invited Vera and Alba invited Miro.','Who did Will invite?','Vera'),
        ('other','Miro persuaded Dara.','Who did Miro persuade?','Dara'),
    ]
