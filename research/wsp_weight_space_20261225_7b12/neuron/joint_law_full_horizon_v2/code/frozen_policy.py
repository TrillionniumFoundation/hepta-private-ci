"""Read-only complete action tables: PMF evaluation cannot invoke a compiler."""
from types import MappingProxyType
from hull_core import Algebra


class FrozenHeads:
    def __init__(self,laws,heads,counts):
        expected={(i,6-row['tick']) for i,row in enumerate(laws[0])}
        assert len(expected)==396 and set(heads)==expected
        def one(value):
            return MappingProxyType({'vectors':tuple(tuple(v) for v in value['vectors']),
                                     'cuts':tuple(value['cuts'])})
        self.cache=MappingProxyType({key:MappingProxyType({
            'actions':MappingProxyType({a:one(h) for a,h in value['actions'].items()}),
            'value':one(value['value'])}) for key,value in heads.items()})
        self.laws=laws
        self.counts=counts
        self.algebra=Algebra(counts)
        counts['complete_frozen_policy_views_created']+=1

    def compile(self,index,depth):
        assert type(index) is int and type(depth) is int
        key=(index,depth)
        assert key in self.cache
        self.counts['frozen_policy_head_lookups']+=1
        return self.cache[key]
