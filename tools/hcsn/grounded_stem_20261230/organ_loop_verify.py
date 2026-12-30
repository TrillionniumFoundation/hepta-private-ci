"""Aggregate consistency checks only. Independent document evidence requires running the trial."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
from copy import deepcopy
from organ_out_verify import sources,require

HERE=Path(__file__).resolve().parent
PIN='eef4846477a9b704f315e9ad983e7d9e3e9f636fde56a825b659d2c64e322795'
MODES=('normal','wrong_row','without_head','absent_target')


def lock():
    sources()
    raw=(HERE/'organ_loop_frozen.sha256').read_bytes()
    require(sha256(raw).hexdigest()==PIN,'changed plan')
    for line in raw.decode().splitlines():
        pin,name=line.split('  ',1)
        require(sha256((HERE/name).read_bytes()).hexdigest()==pin,'source drift')


def verify(r):
    require(r['schema']=='hepta.research.calc.loop.v1' and r['lock']==PIN and
            r['external_actions']==0 and r['production_authority'] is False,'scope')
    require(r['seed']==914726 and
            r['point']=='94eda27f7cb8c42fb130d91003869c87e8f617456d04122b6ba83b6ba4b014cd' and
            r['organ']=='31e325f2332679fc57b1675d8ae7973bf2b464cddbeefe9840bae906a30d833e','models')
    cases=r['plans']
    require([(v['case'],v['mode']) for v in cases]==[(i,m) for i in range(6) for m in MODES],
            'incomplete plan')
    tallies={m:dict(Counter('completed' if a['completed'] else 'failed'
                 for a in cases if a['mode']==m)) for m in MODES}
    require(r['outcome_counts']==tallies,'denominator')
    require(all(a['completed'] for a in cases) and not r['shutdown_failures'],'incomplete run')
    require(len(r['profiles'])==1 and
            r['profiles'][0]['BuildId']=='2c87e51eeaa2b413ff4ae097b2705eea1995d8e5','Kit runtime')
    require(r['budget_calls']==24 and r['budget_traps']==0,'receipts not checked')
    callbacks=Counter()
    locations=set()
    for i in range(6):
        rows=cases[4*i:4*i+4]
        require(len(set(row['initial'] for row in rows))==1,'unpaired opening grid')
        a,b,c,d=rows
        require(a['intended']==a['saved']==b['intended']!=b['saved'],'wrong workbook')
        n,m=a['selection']['index'],b['selection']['index']
        locations.add(n)
        require(n!=m and n%3==m%3 and 0<=n<18 and 0<=m<18,'bad redirected location')
        for j,row in enumerate(rows):
            selected=row['selection']
            require(selected['events']==18 and selected['hia_calls']==int(j!=2),'missing target decisions')
            require(row['stopped']==(j>=2),'invalid action')
            if j>=2:
                require(selected['why']==('invalid_empty_head' if j==2 else 'no_match') and
                        'first' not in row and 'saved' not in row,'unexpected edit')
                continue
            require(row['initial']==row['restored']!=row['saved'] and row['row_match']==(j==0)
                    and row['grand_total_match'] and row['cell_count']==40 and row['formula_count']==10,
                    'failed verification')
            require(type(row['undo_callback']) is bool,'callback status')
            callbacks[str(row['undo_callback'])]+=1
            first,last=row['first'],row['withdrawn']
            key=[i//2+1,1,i%2+1]
            require(first['state']==key+[1,j+1] and last['state']==key+[2,3] and
                    0<=row['remaining']==last['left']<first['left']<2**20,'receipt')
            payload=[row['initial'],row['saved'],first,row['restored'],last]
            require(row['chain']==sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
                    'chain')
    return dict(plans=len(cases),primary_locations=len(locations),undo_callback=callbacks,
                content_verified=12,reopened=24,receipts=24,point_events=18*len(cases))


def controls(result):
    for which in range(6):
        r=deepcopy(result)
        if which==0:
            r['plans'].pop()
        elif which==1:
            r['plans'][1]['row_match']=True
        elif which==2:
            r['plans'][0]['restored']=r['plans'][0]['saved']
        elif which==3:
            r['plans'][2]['stopped']=False
        elif which==4:
            r['plans'][1]['first']['state'][-1]=1
        else:
            r['production_authority']=True
        try:
            verify(r)
        except ValueError:
            continue
        raise ValueError('mutation accepted')
    return 6


if __name__=='__main__':
    lock()
    doc=json.loads((HERE/'organ_loop_results.json').read_bytes())
    print(verify(doc))
    print('mutations rejected',controls(doc))
