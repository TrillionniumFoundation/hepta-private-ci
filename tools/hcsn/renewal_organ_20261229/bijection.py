"""Seven-key, seven-icon assignment by single-cell binary feedback, with at most one flip.
This module never receives a target permutation. Indices are local IDs, both 0..6.
"""
import itertools
import json

N=7
Q,S=1<<24,1<<38
ITEMS=tuple(itertools.permutations(range(N)))
ALL=(1<<len(ITEMS))-1


def _masks():
    result=[[0]*N for _ in range(N)]
    for ix,p in enumerate(ITEMS):
        v=1<<ix
        for i,j in enumerate(p):result[i][j]|=v
    return tuple(tuple(row) for row in result)


YES=_masks()


class Learner:
    """next_query() is idempotent. Only observe(bit) changes the experiment.

    lies=0 assumes all answers are reliable. lies=1 allows one arbitrary flip,
    including a false rejection. Weight entries are populated only after certification.
    """
    def __init__(self,lies=1):
        if type(lies) is not int or lies not in (0,1):raise ValueError('lies must be 0 or 1')
        self.lies=lies
        self._zero=ALL
        self._one=0
        self._assigned=[None]*N
        self._weights=[(0,0,0,0,0)]*20
        self.history=[]
        self.edits=[]
        self.syndrome=None
        self._driver=self._policy()
        self._pending=next(self._driver)

    @property
    def calls(self):
        return len(self.history)

    def next_query(self):
        return self._pending

    def observe(self,bit):
        if self._pending is None:raise RuntimeError('completed')
        if type(bit) not in (int,bool) or bit not in (0,1):raise ValueError('binary feedback only')
        i,j=self._pending
        value=int(bit)
        equal=YES[i][j]
        if not value:equal=ALL^equal
        zero=self._zero&equal
        one=((self._one&equal)|(self._zero&(ALL^equal))) if self.lies else 0
        if not (zero|one):raise ValueError('no compatible bijection')
        self._zero,self._one=zero,one
        self.history.append((i,j,value))
        try:
            self._pending=self._driver.send(value)
        except StopIteration:
            self._pending=None
            if self.candidate_count()!=1:raise ArithmeticError('non-unique final state')

    def _commit(self,i,j):
        # Full finite consistency check, independent of the scheduling proof.
        if (self._one|self._zero)&(ALL^YES[i][j]):raise ArithmeticError('uncertified edit')
        if self._assigned[i] is not None or j in self._assigned:raise ArithmeticError('non-bijection')
        self._assigned[i]=j
        self._weights[j]=(i,i,S,0,0)
        self.edits.append((self.calls,i,j))

    def _policy(self):
        remaining=list(range(N))
        protected=bool(self.lies)
        for i in range(N):
            chosen=None
            start=0
            if protected and len(remaining)>1:
                for offset,j in enumerate(remaining[:-1]):
                    if not (yield (i,j)):continue
                    if (yield (i,j)):
                        chosen=j
                    else:
                        protected=False
                        start=offset
                        self.syndrome=('disagreement',self.calls)
                    break
                else:
                    if (yield (i,remaining[-1])):
                        chosen=remaining[-1]
                    else:
                        protected=False
                        self.syndrome=('all_negative',self.calls)
            if chosen is None:
                # Either reliable from the outset, one remaining key, or the single flip
                # has already been spent. A mismatch repeats its disputed comparison.
                for j in remaining[start:-1]:
                    if (yield (i,j)):
                        chosen=j
                        break
                if chosen is None:chosen=remaining[-1]
            self._commit(i,chosen)
            remaining.remove(chosen)

    def candidate_count(self):
        return (self._zero|self._one).bit_count()

    def counts(self):
        return self._zero.bit_count(),self._one.bit_count()

    def candidates(self):
        # Enumerate only on demand. The regular feedback path uses bit sets.
        state=self._zero|self._one
        possible=[]
        while state:
            low=state&-state
            possible.append(ITEMS[low.bit_length()-1])
            state^=low
        return tuple(possible)

    def mapping(self):
        if self._pending is not None:raise RuntimeError('not complete')
        return tuple(self._assigned)

    def hia_rows(self):
        """Input x[pitch], output y[icon]; 20 output rows, unfilled rows are zero."""
        return tuple(self._weights)

    def snapshot(self):
        return dict(version=1,lies=self.lies,history=[list(row) for row in self.history])

    @classmethod
    def restore(cls,state):
        if not isinstance(state,dict) or set(state)!={'version','lies','history'}:
            raise ValueError('snapshot fields')
        if type(state['version']) is not int or state['version']!=1:raise ValueError('snapshot version')
        if not isinstance(state['history'],list) or len(state['history'])>28:raise ValueError('history length')
        game=cls(state['lies'])
        for row in state['history']:
            if (not isinstance(row,list) or len(row)!=3 or type(row[0]) is not int or
                type(row[1]) is not int or game.next_query()!=tuple(row[:2])):
                raise ValueError('unexpected query')
            game.observe(row[2])
        return game


def replay_integer(rows,pitch):
    """Reference integer evaluation with zero carry. No assembly execution is claimed."""
    if type(pitch) is not int or not 0<=pitch<N:raise ValueError('pitch')
    x=tuple(Q*int(i==pitch) for i in range(32))
    y=[]
    for i,j,a,b,d in rows:
        value,r=divmod(a*x[i]+b*x[j]+d*Q,S)
        if r or not 0<=value<=Q:raise ArithmeticError('Q38 row')
        y.append(value)
    return tuple(y)


if __name__=='__main__':
    truth=(6,5,4,3,2,1,0)
    agent=Learner()
    while agent.next_query() is not None:
        i,j=agent.next_query()
        agent.observe((truth[i]==j)^(agent.calls==6))
    print(json.dumps(dict(calls=agent.calls,edits=agent.edits,mapping=agent.mapping(),
                          syndrome=agent.syndrome,correct=truth==agent.mapping()),sort_keys=True))
