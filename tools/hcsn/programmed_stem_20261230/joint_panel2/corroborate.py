"""An additional screen. Can only suppress an unsupported place name."""
from string import ascii_letters
import numpy as np
from enhance import Reader,record,small_bank
from guard import Guard
from retina import crop,project,runs,Q


def letter_sequences(ink,count):
    # Resegment at several levels to let weak ink bridges fall away.
    seen=set()
    for t in (.38,.28,.48,.58,.68):
        blocks=tuple(runs(ink.max(0)>t))
        if len(blocks)!=count or blocks in seen:
            continue
        seen.add(blocks)
        try:
            parts=[crop(ink[:,a:b]/max(.5,float(ink[:,a:b].max()))) for a,b in blocks]
        except ValueError:
            continue
        yield parts


def evidence(table,x,glyphs):
    ratios,q,_=project(glyphs,12)
    score=q.astype('f8')@table.full.astype('f8').T/(Q*Q)
    score-=.50*np.log(ratios[:,None]/table.ratios)**2
    intended=np.array([row[table.ids==table.names.index(c)].max()
                       for row,c in zip(score,x,strict=True)])
    gaps=score.max(1)-intended
    return bool(intended.min()>=.48 and gaps.max()<=.13 and gaps.sum()<=.20)


class Corroborated:
    def __init__(self,base=None):
        self.base=base or Reader()
        self.old=Guard(self.base.original)
        self.small=small_bank([(c,c) for c in ascii_letters],12)

    def keep(self,fields,ink):
        if not fields or not fields[1]:
            return fields
        name=fields[1].replace(' ','')
        for letters in letter_sequences(ink,len(name)):
            if evidence(self.old.letters,name,letters) or evidence(self.small,name,letters):
                return fields
        return None

    def read(self,rgb):
        return record(self.keep(*self.base.one(rgb)))
