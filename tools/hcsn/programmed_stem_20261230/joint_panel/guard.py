"""Additional letter-by-letter support for a valid whole-place prediction."""
from string import ascii_letters
import numpy as np
from display import SEEN,stamp
from register import write
from retina import Bank,PLACES,project,crop,runs,Q


class Guard:
    def __init__(self,reader=None):
        self.reader=reader or write()
        entries=[(c,np.asarray(stamp(c,f,z),'f4')/255)
                 for c in ascii_letters for f in SEEN for z in (19,26)]
        self.letters=Bank(entries,12)
        self.letters.marks=()

    def supported(self,tile,place):
        # The receiver has only its own proposed word. No source spelling is passed in.
        ink=tile.ink
        pieces=runs((ink>.38).any(0))
        target=place.replace(' ','')
        if len(pieces)!=len(target):
            return False
        try:
            glyphs=[crop(ink[:,a:b]) for a,b in pieces]
        except ValueError:
            return False
        ratio,q,_=project(glyphs,12)
        table=self.letters
        scores=q.astype('f8')@table.full.astype('f8').T/(Q*Q)
        scores-=.95*np.log(ratio[:,None]/table.ratios)**2
        for c,row in zip(target,scores,strict=True):
            intended=row[table.ids==table.names.index(c)].max()
            if intended<.60 or intended<row.max()-.05:
                return False
        return True

    def observe(self,pixels):
        try:
            readings,tiles,hits,assignments,_,_=self.reader.inspect(pixels)
        except ValueError:
            return None,None
        basic=readings['full']
        if not basic or basic[1] not in PLACES:
            return basic,basic
        matches={a['place'] for (i,mode),a in assignments.items()
                 if i==0 and hits[0][a['place']].name==basic[1]}
        ok=len(matches)==1 and self.supported(tiles[next(iter(matches))],basic[1])
        return basic,basic if ok else None

    def read(self,pixels):
        _,fields=self.observe(pixels)
        phase,site,ticket,clock=fields or ('unknown',None,None,None)
        return dict(status=phase,answer=site,ticket=ticket,time=clock,
                    execution='unobserved',completed=False,external_actions=0,authority='DENY_ALL')
