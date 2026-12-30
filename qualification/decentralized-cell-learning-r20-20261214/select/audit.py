"""Independent standard-library verification and common array accounting."""
from pathlib import Path
from collections import Counter
import hashlib,json
D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'drift').exists() else D.parent/'r20'
G=(574*575//2+574*27)*8
W=574*27*8
NAMES=('shared','locked','confirm','adaptive')
RULES=NAMES+('cheap','selector','guard')
ROSTER=573*2*(9+4)

def read(path):return json.loads(path.read_bytes())
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def verify(record,trial,packet,ix,initial):
    assert record['active']==trial['active']==packet['active']
    controls=record['local']
    if controls:
        assert len(controls)==trial['sources']
        assert sum(v['valid_rows']+v['fit_rows']for v in controls)==trial['rows']
        for row in controls:
            assert all(row['votes'][2*j]+row['votes'][2*j+1]<=row['valid_rows']for j in range(4))
        gain={rule:sum(row['votes'][2*j]-row['votes'][2*j+1]for row in controls)
              for j,rule in enumerate(NAMES)}
        assert record['mode']==max(NAMES,key=gain.get)
        assert record['cheap']==max(NAMES[:3],key=gain.get)
        if record['mode']=='adaptive':assert gain['adaptive']>gain[record['cheap']]
    else:
        assert record['cheap']==record['mode']==('locked' if ix else 'adaptive')
        assert trial['owners']==24
    if record['mode']=='adaptive':
        assert record['search']['total']==initial['search']['total']
        assert abs(record['search']['gain']-initial['gain'])<1e-5
    else:assert record['search']=={}
    for field,s in record['measured'].items():
        assert trial['metrics'][field][record['mode']]==s
    assert packet['packet_bytes']==trial['sources']*ROSTER

def selected(strategy,record,t):
    if strategy=='guard':
        mode=record['mode']
        if not t:return mode
        k=2*NAMES.index(mode)
        if all(v['votes'][k]-v['votes'][k+1]>v['votes'][2]-v['votes'][3] for v in record['local']):
            return mode
        return 'locked'
    if strategy=='selector':return record['mode']
    if strategy=='cheap':return record['cheap']
    if strategy=='locked' and t==0:return 'adaptive'
    return strategy

def account(strategy,record,trial,initial,t):
    actual=selected(strategy,record,t)
    src=trial['sources']
    search=actual=='adaptive'
    branched=actual!='shared'
    active=len(record['local']) if strategy in ('cheap','selector','guard') else 0
    if active:assert src==active
    fields=dict(delta=trial['common_bytes']['delta_gram'],calibration=active*(9+2+(32 if strategy!='cheap' else 24)),
        shared_down=src*W*int(search),support=src*ROSTER*int(search),candidates=initial['search']['total']*int(search),
        chosen=src*G*int(branched),instruction=src*2,heads=src*W*(1+int(branched)))
    fields['total']=sum(fields.values())
    # Hypothetical cached side-moment deltas only for unchanging predicates.
    fields['fixed_delta_total']=fields['total']
    if strategy in ('locked','confirm'):
        fields['fixed_delta_total']-=max(0,fields['chosen']-fields['delta'])
    return fields

def run():
    original=R/'drift/results.json'
    records=read(original)['folds']
    roster=read(R/'drift/roster.json')['folds']
    current=read(D/'decisions.json')
    for name,dg in current['pins'].items():
        path=next(folder/name for folder in (D,R/'drift',R/'split',R/'views') if (folder/name).is_file())
        assert dg==digest(path)
    all_rows=[]
    for panel,base,bitmaps in zip(current['logs'],records,roster,strict=True):
        assert panel['fold']==base['fold']==bitmaps['fold']
        assert panel['calibration']==(base['events'][1]['owners']-24)//2
        for i,(record,trial,packet)in enumerate(zip(panel['episodes'],base['events'],bitmaps['visits'],strict=True)):
            initial=base['events'][trial.get('reproduces',i)]
            verify(record,trial,packet,i,initial)
            all_rows.append((record,trial,initial,i))
            if trial['audit_return']:
                prior=panel['episodes'][trial['reproduces']]
                if trial['reproduces']==0:
                    assert record['measured']==prior['measured'] and record['mode']=='locked' and prior['mode']=='adaptive'
                else:assert record==prior
    panels=dict()
    for name,indices in [('noninitial',(1,2,3,4,6)),('all_visits',range(9)),('full_sources',(3,)),
                         ('A_all',(1,)),('AB_all',(2,)),('AC_all',(6,)),('core_ABC',(4,))]:
        picked=[z for z in all_rows if z[3] in indices]
        out={}
        for strategy in RULES:
            fees=Counter()
            scores={k:Counter()for k in ('all','clean','past')}
            choices=Counter()
            fits=Counter()
            for r,b,init,t in picked:
                actual=selected(strategy,r,t)
                choices[actual]+=1
                fees.update(account(strategy,r,b,init,t))
                for k,total in scores.items():total.update(b['metrics'][k][actual])
                if strategy in ('selector','cheap','guard'):
                    for local in r['local']:
                        fits.update(site_fits=local['fits'] if strategy!='cheap' else 3,
                                    candidates=local['candidates'] if strategy!='cheap' else 0,
                                    site_visits=1,calibrated_blocks=local['valid_rows'])
            out[strategy]=dict(choices=choices,scores=scores,bytes=fees,local_overhead=fits)
        panels[name]=out
    pins={p.name:digest(p)for p in (D/'decisions.json',D/'audit.py',original,R/'drift/roster.json',D/'guard.md')}
    return dict(pins=pins,panels=panels)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(json.dumps(run(),indent=2,sort_keys=True))
