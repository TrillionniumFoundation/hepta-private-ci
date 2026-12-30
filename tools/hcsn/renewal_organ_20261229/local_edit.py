"""A copy-on-write permutation head. Feedback is one bit about a chosen input-output pair."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import bijection as b

N=7
ID=tuple(range(N))
LOCAL=sum(1<<ix for ix,p in enumerate(b.ITEMS) if sum(i!=j for i,j in enumerate(p))<=2)


def rows_for(perm):
    return tuple((perm.index(j),perm.index(j),b.S,0,0) for j in ID)+((0,0,0,0,0),)*13


def unique(mask):
    if mask.bit_count()!=1:raise ArithmeticError('ambiguous state')
    return b.ITEMS[mask.bit_length()-1]


class Transfer:
    """The public mapping is pitch -> actual icon. Internally icons are parent-normalized.

    guard=True certifies edits against all 7! child permutations before commit.
    guard=False may silently mis-edit if the local promise fails.
    lies=0 or 1 is the total allowable feedback-flip count, across every stage.
    """
    def __init__(self,parent,lies=1,guard=True):
        parent=tuple(parent)
        if any(type(x) is not int for x in parent) or tuple(sorted(parent))!=ID:
            raise ValueError('parent must be a permutation of seven integer IDs')
        if type(lies) is not int or lies not in (0,1) or type(guard) is not bool:
            raise ValueError('invalid policy')
        self.parent=parent
        self.guard=guard
        self.lies=lies
        self._zero=b.ALL
        self._one=0
        self._accepted=set()
        self.history=[]
        self.edits=[]
        self.savings_from_implied=0
        self.fallback_at=None
        self.stage='probe'
        self._answer=None
        self._rows=rows_for(parent)
        self._driver=self._policy()
        self._q=next(self._driver)

    @property
    def calls(self):
        return len(self.history)

    @property
    def _possible(self):
        return self._zero|self._one

    def counts(self):
        return self._zero.bit_count(),self._one.bit_count()

    def candidate_count(self):
        return self._possible.bit_count()

    def local_count(self):
        return (self._possible&LOCAL).bit_count()

    def next_query(self):
        if self._q is None:return None
        i,j=self._q
        return i,self.parent[j]

    def mapping(self):
        if self._answer is None:raise RuntimeError('uncommitted')
        return self._answer

    def hia_rows(self):
        return self._rows

    def observe(self,bit):
        if self._q is None:raise RuntimeError('closed')
        if type(bit) not in (int,bool) or bit not in (0,1):raise ValueError('one binary answer')
        i,j=self._q
        equal=b.YES[i][j] if bit else b.ALL^b.YES[i][j]
        z=self._zero&equal
        u=((self._one&equal)|(self._zero&(b.ALL^equal))) if self.lies else 0
        if not (z|u):raise ValueError('feedback violates the global model')
        self._zero,self._one=z,u
        if bit:self._accepted.add((i,j))
        self.history.append((i,self.parent[j],int(bit)))
        try:self._q=self._driver.send(int(bit))
        except StopIteration:self._q=None

    def _local_probe(self):
        if not self.lies:
            misses=[]
            for i in range(6):
                if not (yield (i,i)):misses.append(i)
                if not self.guard and len(misses)==2:return
            if self.guard and len(misses)==2:
                yield (6,6)
            return
        misses=[]
        for i in ID:
            if not (yield (i,i)):misses.append(i)
        if len(misses)==1:
            # Exactly one flip has occurred even under the unrestricted permutation model.
            z=misses[0]
            if (yield (z,z)):return
            for partner in [x for x in ID if x!=z][:-1]:
                if (yield (z,partner)):return
        elif len(misses)==3:
            # Under the local model, one of the three negative coordinates was extra.
            x,y,z=misses
            if not (yield (x,y)):
                yield (x,z)

    def _certify(self,p):
        self.stage='check'
        for i,j in enumerate(p):
            if self.candidate_count()==1 or self.local_count()==0:return
            if (i,j) in self._accepted:continue
            if not (yield (i,j)):
                if self.local_count() and self.candidate_count()>1:
                    yield (i,j)

    def _restart(self):
        # Once no fully consistent child remains, the error budget has been spent.
        self.stage='fallback'
        self.fallback_at=self.calls
        fresh=b.Learner(self.lies if self._zero else 0)
        while self.candidate_count()>1:
            i,j=fresh.next_query()
            support=self._possible&b.YES[i][j]
            if not support or support==self._possible:
                value=int(bool(support))
                self.savings_from_implied+=1
            else:
                value=yield (i,j)
            fresh.observe(value)
        return unique(self._possible)

    def _policy(self):
        yield from self._local_probe()
        local=self._possible&LOCAL
        if local.bit_count()>1:raise ArithmeticError('unfinished local test')
        if local and self.guard and self.candidate_count()>1:
            yield from self._certify(unique(local))
        if not self.local_count():
            p=yield from self._restart()
        else:
            p=unique(self._possible&LOCAL)
        if self.guard and unique(self._possible)!=p:
            raise ArithmeticError('cannot certify')
        final=tuple(self.parent[j] for j in p)
        old=self._rows
        changed=list(old)
        for i,j in enumerate(final):
            if j!=self.parent[i]:
                changed[j]=(i,i,b.S,0,0)
                self.edits.append((self.calls,i,j))
        if tuple(changed)!=rows_for(final):raise ArithmeticError('invalid sparse replacement')
        self._rows=tuple(changed)
        self._answer=final
        self.stage='committed'

    def snapshot(self):
        return dict(version=1,parent=list(self.parent),lies=self.lies,guard=self.guard,
                    history=[list(item) for item in self.history])

    @classmethod
    def restore(cls,state):
        if not isinstance(state,dict) or set(state)!={'version','parent','lies','guard','history'}:
            raise ValueError('snapshot fields')
        if type(state['version']) is not int or state['version']!=1:raise ValueError('version')
        if not isinstance(state['history'],list) or len(state['history'])>40:raise ValueError('length')
        s=cls(state['parent'],state['lies'],state['guard'])
        for row in state['history']:
            if (not isinstance(row,list) or len(row)!=3 or type(row[0]) is not int or
                    type(row[1]) is not int or tuple(row[:2])!=s.next_query()):
                raise ValueError('bad replay order')
            s.observe(row[2])
        return s


if __name__=='__main__':
    parent=(5,1,0,2,6,3,4)
    target=(4,1,0,2,6,3,5)
    s=Transfer(parent)
    while s.next_query() is not None:
        i,j=s.next_query()
        s.observe((target[i]==j)^(s.calls==6))
    print(json.dumps(dict(mapping=s.mapping(),edits=s.edits,calls=s.calls,
                          exact=s.mapping()==target,fallback=s.fallback_at)))
