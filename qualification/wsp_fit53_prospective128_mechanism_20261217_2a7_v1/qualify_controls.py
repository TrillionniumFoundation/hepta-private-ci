"""Abstract proof fixtures and static names; no real-world reads."""
from pathlib import Path
from fractions import Fraction as F
import builtins,json,symtable
from saved_core import canonical,decompose,sha
ROOT=Path(__file__).resolve().parent
def main():
    law={'n':2,'masks':[[False,True,False,False,False,False],[False,False,False,False,True,True]],
        'rewards':[[F(0)]*6,[F(0),F(0),F(0),F(0),F(0),F(1)]],
        'edges':[{1:((F(1),1,F(1,4)),)},{}]}
    cost={};d=decompose(law,[1,5],[1,4],[F(-1,4),F(0)],[F(3,4),F(1)],[{'tick':0},{'tick':1}],0,cost)
    assert d['delta']['exact']==d['positive_contributions']['exact']==1 and d['negative_contributions']['exact']==0
    assert len(d['contributions'])==1 and d['contributions'][0]['state_index']==1
    rewards={'independent':[F(0),F(1),F(-1)],'learned':[F(0),F(-1),F(1)]}
    sets=[{i for i,r in enumerate(row) if r>=1} for row in rewards.values()]
    assert all(sets) and not set.intersection(*sets)
    assert all(sum((row[a]-1 for row in rewards.values()),F(0))<0 for a in range(3))
    unresolved=[]
    for path in sorted(ROOT.glob('*.py')):
        table=symtable.symtable(path.read_text(),str(path),'exec')
        allowed=set(dir(builtins))|{'__file__','__name__'}|{s.get_name() for s in table.get_symbols() if s.is_imported() or s.is_assigned()}
        def walk(node):
            for s in node.get_symbols():
                if s.is_global() and s.is_referenced() and s.get_name() not in allowed:unresolved.append([path.name,s.get_name()])
            for child in node.get_children():walk(child)
        walk(table)
    assert not unresolved
    record={'status':'PASS','checks':['exact occupancy decomposition','one-state two-law counterexample','nonnegative separation','static global names'],
        'new_real_worlds':0,'new_entropy':0,'new_Actor':0,'synthetic_occupancy_edges':cost['occupancy_edge_updates'],
        'source_sha256':{p.name:sha(p.read_bytes()) for p in ROOT.glob('*.py')}}
    with (ROOT/'CONTROL_QUALIFICATION.json').open('xb') as handle:handle.write(canonical(record)+b'\n')
    print(json.dumps(record))
if __name__=='__main__':main()
