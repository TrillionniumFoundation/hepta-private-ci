"""Sparse pointer weights for four required fields. No text retained here."""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parent
W=json.loads((ROOT/'WEIGHTS.json').read_bytes())
F=tuple(W['fields'])
Q=W['q']
L=W['limits']
R={int(k):tuple(v) for k,v in W['required'].items()}
C=W['write']
CUT=Q*C['cutoff']
ZERO=(0,0,0,0)
if tuple(F)!=('date','time','title','location') or Q!=1<<24:
    raise ValueError('feature order')


class Board:
    def __init__(self,task):
        if type(task) is not int or task not in R:
            raise ValueError('task')
        self.task=task
        self.rows=[ZERO]*4
        self.tries=[0]*4

    def complete(self):
        return all(self.rows[i][0]>=CUT for i in R[self.task])

    def snapshot(self):
        return tuple((F[i],j,a,b) for i in R[self.task] for w,j,a,b in [self.rows[i]] if w>=CUT)

    def scores(self):
        # A dot product with [1, attempted, has_weak_evidence].
        p=W['question']
        return tuple((p['bias'][i]+p['retry']*self.tries[i]+
                      p['uncertain']*int(0<self.rows[i][0]<CUT))*Q
                     if i in R[self.task] and self.rows[i][0]<CUT and self.tries[i]<L['max_tries']
                     else None for i in range(4))

    def choose(self,flat=False):
        scores=self.scores()
        possible=[i for i in W['order'] if scores[i] is not None]
        if not possible:
            return None
        return possible[0] if flat else max(possible,key=lambda i:(scores[i],-i))

    def write(self,j,candidates,replace=False):
        # Row i has one nonzero weight at the numeric pointer (j, a, b).
        # A conflict never clears an existing value unless a revision is explicit.
        if type(j) is not int or not 0<=j<L['max_turns']:
            raise ValueError('turn out of range')
        new=self.rows.copy()
        blocked=[]
        for i,(strength,a,b) in candidates.items():
            if i not in R[self.task] or not 0<=a<b<=16384 or strength not in ('prior','bound','literal','marked'):
                raise ValueError('pointer out of range')
            score=Q*C[strength]
            prev=self.rows[i][0]
            if not replace and prev>=CUT:
                blocked.append(i)
            elif replace or score>=prev:
                new[i]=(score,j,a,b)
        self.rows=new
        return tuple(blocked)
