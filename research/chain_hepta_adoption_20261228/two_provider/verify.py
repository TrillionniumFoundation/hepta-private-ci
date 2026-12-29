"""Check transaction order, status and native readback against prior archived outcomes."""
from pathlib import Path
import json,runpy,hashlib
P=Path(__file__).resolve().parent
r=json.loads((P/'evidence.json').read_bytes())
a=runpy.run_path(str(P/'audit365.py'))
check=a['check']
def main():
    totals=a['review'](r['pack'],[r['A'],r['B']],[[r['g'+str(i)] for i in g] for g in (range(5),[5,6],[7,8])])
    check(totals==r['totals'],'reconcile totals')
    check([x['wire_B'] for x in totals['stores']]==[22640,11320,11320],'payload')
    check([x[5] for x in totals['stores'][0]['steps']]==[0,1,1,2,3],'stable pointer')
    for i in [1,3,4,6,8]:
        s=r['s'+str(i)]
        v=r['g'+str(i)]['active']['version']
        check(s['trial']['n']==2280 and s['trial']['stop']>s['trial']['start'],'reader')
        for k,m in r['expected'][v].items():check(s.get(k,s['trial'].get(k))==m,'reader '+k)
    d=r['transfer']
    check([[q['len'],q['sha']] for q in d]==[r['pack']['packages']['B']]+[[q['response_B'],q['sha']]for q in r['B']['replies']],'relay')
    print(json.dumps(dict(runs=5,hits=[r['s'+str(i)]['hits'] for i in [1,3,4,6,8]],
        main_wire_B=totals['stores'][0]['wire_B'],relay_logical_files_B=sum(q['len'] for q in d),reconciled=True)))
if __name__=='__main__':main()
