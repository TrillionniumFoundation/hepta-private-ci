"""Direct six-channel residual for relation, output, condition, group, order and traversal."""
import numpy as np
from functools import lru_cache
from collections import Counter
from sheet_split import check,sha
# Concept vocabulary is schema-agnostic. All coefficients are written directly.
CHANNELS=('table','select','predicate','group','order','route')
FEATURES={
    'named':(42,44,27,36,32,21),
    'fuzzy':(12,18,10,12,12,7),
    'alias':(20,26,15,22,20,10),
    'explicit_table':(25,19,11,14,12,20),
    'implicit_table':(6,8,5,6,5,6),
    'literal':(36,-11,46,0,0,16),
    'projection':(24,23,-6,10,0,24),
    'measure':(4,12,3,0,17,5),
    'entity':(4,9,0,9,7,5),
    'primary':(3,2,-2,19,-1,5),
    'foreign':(-4,-10,0,-7,0,5),
    'id':(0,-7,-8,0,-12,-2),
    'asked_id':(7,18,11,8,2,0),
    'subject':(11,19,2,15,6,18),
    'near':(7,12,36,20,27,10),
    'before':(4,4,13,6,7,6),
    'cold':(-6,-10,-6,-6,-8,-6),
    'filtered':(4,-39,0,-14,-7,0),
    'grouped':(4,10,2,40,7,8),
    'ordered':(3,-18,1,0,32,6),
    'numeric':(0,1,3,0,12,0),
    'quantifier':(5,13,16,5,15,6),
    'first':(4,6,1,3,1,3),
    'generic':(-5,-4,-5,-3,-2,-5),
    'attached':(5,14,29,17,16,15),
    'local_role':(4,13,10,7,8,5),
    'remote_role':(-3,-14,-8,-7,-5,-6),
    'relation':(5,3,10,5,3,26),
    'direct':(8,10,5,7,7,18),
    'hop':(0,0,0,0,0,-46),
    'junction':(0,0,0,0,0,8),
    'empty':(-14,-8,-6,-9,-9,-26),
    'incompatible':(-32,-42,-52,-42,-42,-46),
    'qualified':(13,16,17,18,15,18),
    'aggregate':(6,18,-10,-4,10,8),
}
class Field:
    def __init__(self,vm=None):
        self.vm=vm
        self.keys=tuple(FEATURES)
        self.f=np.asarray([FEATURES[k]for k in self.keys],dtype='<f4')
        self.binary=(self.f+64).ravel().astype(int).tolist()
        self.calls=Counter()
        self.score=lru_cache(65536)(self._score)
    def _score(self,j,keys):
        self.calls[j]+=1
        s=0
        for name in keys:
            i=self.keys.index(name);index=6*i+j
            if self.vm:check(self.vm('address',i,j)==index,'address')
            weight=self.binary[index]
            nxt=self.vm('vote',s,weight)if self.vm else s+weight
            check(nxt==s+weight,'vote')
            s=nxt
        total=s-64*len(keys)
        check(total==sum(FEATURES[name][j]for name in keys),'exact')
        return total
    def ask(self,name,features):
        return self.score(CHANNELS.index(name),tuple(x for x in features if x))
    def report(self):
        start=np.zeros_like(self.f)
        changed=np.nonzero(self.f)
        work=start.copy();work[changed]=self.f[changed]
        check(work.tobytes()==self.f.tobytes(),'write')
        patched=sha(work.tobytes());work[changed]=0.
        check(work.tobytes()==start.tobytes(),'undo')
        return dict(rows=self.keys,channels=CHANNELS,shape=self.f.shape,edits=len(changed[0]),
                    before=sha(start.tobytes()),after=patched,undo=sha(work.tobytes()),distinct_signals=dict(self.calls))
