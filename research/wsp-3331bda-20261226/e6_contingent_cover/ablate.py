"""Post-hoc scope diagnosis on the five failures of the new edge panel."""
from pool import *
from screen import two
from mix import Union

def remaining():
    issued=json.loads((HERE/'decisions_edge.json').read_text())
    pending=[item['i'] for item in issued if item['edit']['stage'] in ('domain','failed')]
    assert pending==[8,63,67,81,92]
    rows=two(known()['old'][0])
    for i in pending:
        p=rows[i]
        old,batch,goal=search(p,'full')
        flow=Union(p,batch)
        g=Game(p,retime(p,old))
        outside=sum(1 for atom in flow.table if atom.path not in g.fees)
        yield i,p,old,batch,goal,flow.size(),outside

if __name__=='__main__':
    for i,p,old,batch,goal,count,external in remaining():
        print(i,'parts',len(batch),'count',count,'external',external,flush=True)
