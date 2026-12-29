"""Counterbalance audit. Reports both directions instead of inferring a speedup."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import verify

def separate():
    tables,roots=verify.run()
    pair=tables['pair_deltas.csv']
    out=[]
    for trial,can in ((1,0),(2,3)):
        for group in verify.GROUPS+['first_key','later_inserts','multiple_rows']:
            def present(op):
                if group=='first_key':return op['index']==1
                if group=='later_inserts':return op['op']=='insert' and op['index']>1
                if group=='multiple_rows':return op['op']=='lookup' and op['n']>=2
                return verify.select(op,group)
            selected=[p for p in pair if p['trial']==trial and p['candidate']==can and present(p)]
            for metric in ('before_clock','commit','readback_rows','overall'):
                xs=[p[metric] for p in selected]
                out.append(dict(trial=trial,candidate=can,group=group,metric=metric,lower=sum(v<0 for v in xs),
                                same=xs.count(0),higher=sum(v>0 for v in xs),**verify.line(xs)))
    return out
if __name__=='__main__':
    verify.check((D/'order.csv').read_text()==verify.csv_text(separate()),'order')
    print('OK | both orderings | first key, later inserts and row groups')
