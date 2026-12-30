"""Local verification of commitments and count identities, without corpus downloads."""
from collections import Counter
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_ground import run as T, transfer as U, model as M, old as O
from context_transfer.model import need

HOLD='289da8ccd861c8bc5a7143f34e054fdbd6cd0544515ce123e51872902abe97ca'
RESULT='08675c18f35c7f45dceab3e044b3f061b611fde36e3cc3f1fc55327a64384a37'


def read(name):
    data=json.loads((ROOT/(name+'.json')).read_bytes())
    need(data['authority']=='DENY_ALL' and data['executed'] is False)
    return data


def panel(tag,y,seal):
    s=Counter(y['support'])
    need(s['n']==seal['n']==s['full']+s['partial']+s['outside'])
    need(set(y['counts'])==set(M.MODES))
    top=Counter(y['counts']['ground'])
    need(sum(y['ground_error_combinations'].values())+top['exact']==s['full'])
    for m,xx in y['counts'].items():
        x=Counter(xx)
        need(x['exact']+x['wrong']==x['full_ready'])
        need(x['full_ready']+x['missing']==s['full'])
        for k in ('full','partial','outside'):
            need(0<=x[k+'_ready']<=x[k+'_routed']<=s[k])
        if m in y['fields']:
            for side in ('right','wrong'):
                need(sum(q.get(side,0) for q in y['fields'][m].values())==x['slot_'+side])
            for q in y['fields'][m].values():
                need(sum(q.get(side,0) for side in ('right','wrong','missing','no_standard_value'))==s['full']+s['partial'])
        if m=='ground':
            continue
        d=Counter(y['changes_vs'][m])
        need(top['exact']-x['exact']==d['gain']-d['loss'])
        need(top['wrong']-x['wrong']==d['bad_gain']-d['bad_loss'])
        need(top['outside_routed']-x['outside_routed']==d['false_added']-d['false_removed'])
    if 'paired' in y:
        p=y['paired']
        need(tag.endswith('.complete') and p['n']<=seal['pairs']==s['n'])
        for m,c in p['counts'].items():
            need(all(0<=n<=p['n'] for n in c.values()))
        a=p['counts']['ground']
        need(a['cancel_linked']==a['switch_linked']==a['fake_linked']==0)


def verify():
    U.verify(HOLD)
    need(T.dig('HOLDOUT_RESULTS.json')==RESULT)
    need(read('TEST')['tests']==T.test.run())
    hold=read('HOLDOUT_SPLIT')
    need(hold['lock']==HOLD)
    checked=0
    for name,pin in [('',U.BASE),('HOLDOUT_',HOLD)]:
        pred=read(name+'DECISIONS')
        result=read(name+'RESULTS')
        need(pred['lock']==result['lock']==pin)
        need(result['decisions']==T.dig(name+'DECISIONS.json'))
        need(set(pred['panels'])==set(result['panels']))
        if name:
            need(pred['roster']==T.dig('HOLDOUT_SPLIT.json'))
        else:
            need(pred['roster']==O.sha256((O.F.ROOT/'FOOD_SPLIT.json').read_bytes()).hexdigest())
        for tag,y in result['panels'].items():
            panel(tag,y,pred['panels'][tag])
            if not name:
                T.compare(tag,y)
            else:
                v=Counter(hold['panel_filter'][tag])
                need(v['kept']==y['support'].get('n',0))
                need(v['candidates']==sum(v[k] for k in ('kept','sgd_text','test_text','prefix_overlap','same_panel_text')))
            checked+=1
    print('OK',checked,'panels',len(M.MODES),'methods','DENY_ALL')


if __name__=='__main__':
    verify()
