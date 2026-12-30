"""Two partially visible tasks under a single change of the intermediate codebook."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import track as t
from track_fast import Interleaved


class Bridge:
    """A: source syllable ID -> visual ID. B: visual ID -> action ID.
    A is accessible only on rows with old A-value below eight.
    B can be asked only about the old action labels of visual IDs eight through fifteen.
    A common hidden permutation C changes the tasks to C*A and B*C^{-1}.
    """
    def __init__(self,a,b):
        self.a=t.perm(a)
        self.b=t.perm(b)
        self.old=(t.rows_for(self.a),t.rows_for(self.b))
        self.active=self.old
        self.edits=((),())
        self.model=Interleaved(t.ID)
        self.history=[]
        self._result=None

    def next_query(self):
        q=self.model.next_query()
        if q is None:return None
        x,y=q
        if x<8:return ('A',self.a.index(x),y)
        return ('B',y,self.b[x])

    def observe(self,bit):
        q=self.next_query()
        if q is None:raise RuntimeError('closed')
        self.model.observe(bit)
        self.history.append((*q,int(bit)))
        if self.next_query() is None and self.model.mapping() is not None:
            c=t.from_rows(self.model.hia_rows())
            left=tuple(c[x] for x in self.a)
            right=tuple(self.b[c.index(i)] for i in t.ID)
            rows1,edit1=t.write_rows(self.old[0],left)
            rows2,edit2=t.write_rows(self.old[1],right)
            t.need(t.compose(left,right)==t.compose(self.a,self.b),'task composition')
            self.active=(rows1,rows2)
            self.edits=(edit1,edit2)
            self._result=(left,right)

    def mapping(self):
        if self.next_query() is not None:raise RuntimeError('pending')
        return self._result

    def hia_rows(self):return self.active
