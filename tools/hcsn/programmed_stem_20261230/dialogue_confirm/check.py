"""No downloads. Check immutable receipts, controls and the arithmetic of all panels."""
from collections import Counter
from pathlib import Path
import json,sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_confirm import model as M,run as T,overlap as H
from dialogue_ground import old as O
from context_transfer.model import need

PIN='9d1f31769a46bdbfc23cb8f0bc3e08810a707a0cafde1abbb07abbb4ede184ef'
END={'RESULTS':'0a51073d6fbe04b5331bb622f2825ed3867ebbd43351e5245a48869d2d62cd7b','TIMING':'16017a462d47aff36322d4445faae7ff3b2e48456370d7f4643d3a912cb47432','PRESSURE':'83b3a201c1e9c8882b9a84a436138a041d656a2b33f5f01581b0e25517254f61'}


def read(name):
    d=json.loads((ROOT/(name+'.json')).read_bytes())
    need(d['authority']=='DENY_ALL' and d['executed'] is False)
    return d


def panel(name,p,z):
    s=Counter(p['support'])
    need(s['n']==z['n']==sum(s[q] for q in ('full','partial','outside','inactive')))
    need(set(p['methods'])==set(M.MODES))
    top=Counter(p['methods']['strict'])
    need(top['system_addresses']==0)
    for m,xx in p['methods'].items():
        v=Counter(xx)
        for label in ('full','partial','outside','inactive'):
            need(0<=v[label+'_ready']<=v[label+'_routed']<=s[label])
        need(v['exact']+v['wrong']==v['full_ready'])
        need(v['full_ready']+v['missing']==s['full'])
        for field in ('name','location','time'):
            c=sum(v[field+'_'+t] for t in ('right','wrong','missing'))
            need(s['full']<=c<=s['full']+s['partial'])
        if m!='strict':
            d=Counter(p['strict_vs'][m])
            need(top['exact']-v['exact']==d['added']-d['lost'])
            need(top['wrong']-v['wrong']==d['wrong_added']-d['wrong_removed'])
            need(top['outside_routed']-v['outside_routed']==d['false_added']-d['false_removed'])
    if name.startswith('old.') or not name.startswith('train.') and name.split('.')[1] in ('complete','novel','other','away','entry','multi'):
        old=name.startswith('old.')
        path='RESULTS.json' if old else 'HOLDOUT_RESULTS.json'
        prior=json.loads((O.ROOT/path).read_bytes())['panels'][name[4:] if old else name]
        need(prior['support'].get('n',0)==s['n'])
        for src,now in [('direct','direct'),('ground','previous')]:
            earlier=Counter(prior['counts'][src])
            current=Counter(p['methods'][now])
            for k in ('exact','wrong','missing','full_routed','outside_routed','outside_ready'):
                need(earlier[k]==current[k])


def verify():
    T.verify(PIN)
    need(read('OVERLAP')['pre']==T.PRE)
    need(read('TEST')['checks']==T.test.run())
    decision=read('DECISIONS')
    split=read('SPLIT')
    need(split['lock']==decision['lock']==PIN and decision['split']==H.digest('SPLIT.json'))
    tables={}
    for name,h in END.items():
        need(h==H.digest(name+'.json'))
        doc=read(name)
        need(doc['lock']==PIN and doc['decisions']==H.digest('DECISIONS.json'))
        tables[name]=doc
    panels=tables['RESULTS']['panels']
    for name,p in panels.items():
        part,k=name.split('.',1)
        panel(name,p,decision['parts'][part]['panels'][k])
        if part!='old':
            f=Counter(split['parts'][part]['filters'][k])
            need(f['candidate']==sum(f[q] for q in ('prior_text','same_panel','history_text','kept')))
            need(f['kept']==p['support']['n'])
    for name,d in tables['TIMING']['parts'].items():
        n=d['n']
        need(n==sum(d['length'].values())==panels[name+'.complete']['support']['n'])
        for mode,c in d['methods'].items():
            need(c['first_exact']+c['first_wrong']+c['not_ready']==n)
            need(c['ready_immediate']+c['ready_after_wait']+c['not_ready']==n)
            need(c['ready_immediate']==panels[name+'.complete']['methods'][mode]['full_ready'])
            need(c['observed_user_turns']==n+c['extra_user_turns'])
    for part,data in tables['PRESSURE']['parts'].items():
        s=Counter(data['support'])
        key='old.strict.complete' if part=='old' else part+'.complete'
        need(s['included']+s['skipped']==panels[key]['support']['n'])
        for mode,c in data['methods'].items():
            for tag in ('offer','delay','self','duplicate','cancel','shift','matched','slot_0','slot_1','slot_2'):
                need(0<=c.get(tag+'_linked',0)<=s[tag]<=s['included'])
            if mode=='strict':
                need(not any(n for k,n in c.items() if k.endswith(('_linked','_carry','_changed_address'))))
    print('OK',len(panels),'panels',len(M.MODES),'methods','DENY_ALL')


if __name__=='__main__':
    verify()
