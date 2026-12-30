"""Recheck development decisions on the sealed aggregates, preserving all failed gates."""
from pathlib import Path
import hashlib,json,sys
def require(x):
    if not x:raise ValueError('receipt inconsistent')
def run(root,front):
    def get(n):return json.loads((root/n).read_bytes())
    r=get('propara_dev_primary.json')
    s=get('propara_dev_second.json')
    f=json.loads(front.read_bytes())
    require(s['verified']and s['arms']==17 and s['measures']==17 and s['contrasts']==23)
    require(f['seal']==r['seal'] and f['capture']=={k:r[k] for k in ('program','input','outputs')})
    require(set(r['comparisons'])==set(f['comparisons']))
    for key,detail in r['comparisons'].items():
        a,b=key.split('/')
        for metric,pair in detail.items():
            left,right=[r['arms'][n]['scores'][metric]for n in [a,b]]
            require(left['n']==right['n']==pair['n'])
            require(left['correct']==pair['both_correct']+pair['gain'])
            require(right['correct']==pair['both_correct']+pair['loss'])
            require(left['correct']-right['correct']==pair['delta'])
    def lift(a,baselines,k='post'):
        return all(r['comparisons'][a+'/'+b][k]['delta']>0 for b in baselines.split())
    def better(a):return all(lift(a,'seed',k)for k in ['named_location','changed_event'])
    def safe(a):return r['comparisons'][a+'/seed']['post']['loss']==0
    main=lift('policy','seed short selfedit retrieval blend')and better('policy')
    autos=lift('selfedit','seed greedy')and better('selfedit') and safe('selfedit')
    direct=r['outputs']
    require(direct['policy']==direct['host']and direct['muted']==direct['short'])
    online=lift('online','short causal')
    return dict(seal=r['seal'],verified_pairs=23*17,host_equal=True,muted_equal=True,main_net=main,
          main_retains=safe('policy'),selfedit=autos,selfedit_retains=safe('selfedit'),
          online_strict=online,joint=main and safe('policy') and autos and online,
          seed_contrasts={k:r['comparisons'][k+'/seed']['post']for k in ('policy','selfedit','online')})
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
