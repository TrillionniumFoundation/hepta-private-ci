"""Replay selection and group outcomes. No NumPy, model fitting, raw windows, or network."""
import base64,hashlib,json,math,re,sys,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
ARMS='FRM'
def need(v,n):
    if not v:raise ValueError(n)
def hashval(x):return hashlib.sha256(x).hexdigest()
def read(path):
    return json.loads(zlib.decompress(base64.b64decode(Path(path).read_bytes(),validate=True)))
def digest(v):return isinstance(v,str) and re.fullmatch('[0-9a-f]{64}',v)
def unpack(rec,n):
    need(len(rec['correct'])==n and digest(rec['pred']) and math.isfinite(rec['margin']) and rec['margin']>0,'score receipt')
    cells=[]
    for s in rec['correct']:
        b=base64.b64decode(s,validate=True)
        need(len(b)==152,'19 masks')
        v=[int.from_bytes(b[j:j+8],'little')for j in range(0,152,8)]
        need(all(t<2**60 for t in v),'four spare bits')
        cells.append(v)
    need(type(rec['hits'])is int and rec['hits']==sum(t.bit_count()for row in cells for t in row),'hits')
    return cells
def pair(now,ref):
    need(len(now)==len(ref)==8 and all(len(r)==19 for r in now+ref),'subjects')
    def scores(table):
        person=[sum(x.bit_count() for x in row)for row in table]
        label=[sum(x.bit_count() for x in col)for col in zip(*table,strict=True)]
        need(sum(person)==sum(label),'total')
        return person,label
    p,c=scores(now)
    u,d=scores(ref)
    delta=[a-b for a,b in zip(p,u)]
    classes=[a-b for a,b in zip(c,d)]
    wins=[[a&~b for a,b in zip(x,y)]for x,y in zip(now,ref)]
    losses=[[b&~a for a,b in zip(x,y)]for x,y in zip(now,ref)]
    wp,wc=scores(wins);lp,lc=scores(losses)
    need([x-y for x,y in zip(wp,lp)]==delta and [x-y for x,y in zip(wc,lc)]==classes,'pair')
    total=sum(delta)
    deleted=[total-d for d in delta]
    both=sum(p)-sum(wp)
    neither=9120-sum(wp)-sum(lp)-both
    gate=dict(higher=total>0,weakest_person=min(p)>=min(u),weakest_class=min(c)>=min(d),
              person_floor=20*min(delta)>=-1140,class_floor=20*min(classes)>=-480,
              stable_mean=min(deleted)>0,equal_size=True,no_ensemble=True)
    return dict(hits=sum(p),reference=sum(u),gain=total,gain_pp=100*total/9120,
        retained=both,neither=neither,wrong_to_right=sum(wp),right_to_wrong=sum(lp),
        person_delta=delta,class_delta=classes,person_improved=wp,person_lost=lp,class_improved=wc,class_lost=lc,
        worst_person_change=min(p)-min(u),worst_class_change=min(c)-min(d),delete_min=min(deleted),
        conditions=gate,passes=all(gate.values()))
PINS={'8ebb41424deb93b4eb9e2cdc8ce9308a18c65bf1c0b83c2a88165c6d05471d0b',
      'a2244660dd22bea01bee63cd8952ce3ac798841822fbd6e4cdd792c53554c79b'}
SETTINGS=[math.sqrt(.001),1e-7,48,12]
def canonical(data):
    return json.dumps(data,allow_nan=False,separators=(',',':'),sort_keys=True).encode()
def costs():
    m=2*9*8
    one=8+m
    features=8*(1+144+19+144*145//2+144*19)
    total=4*(one+m+features)
    return dict(raw=one,header=m,features=features,model=m+4*145*19,per_fold=total,
                four_folds=total*4,added_exchange_vs_F=0,delivery_excluded=True,
                per_window_heads=1,actual_network_measured=False)
def objective_audit(records):
    need(len(records)==19,'classes')
    for r in records:
        need(all(math.isfinite(v) for k,v in r.items() if k not in ('dual_mix','stop')),'finite')
        need(r['stop']in ('limit','gap','stalled')and type(r['steps'])is int and 0<=r['steps']<=48,'iterations')
        need(type(r['solves'])is int and 1+2*r['steps']<=r['solves']<=1+13*48,'work')
        w=r['dual_mix']
        need(len(w)==4 and min(w)>=0 and max(w)<=1+1e-12 and abs(sum(w)-1)<1e-12,'dual simplex')
        need(0<=r['max_abs_residual']<=1e-8,'residual')
        need(abs(r['primal']-r['lower']-r['gap'])<=1e-15 and r['gap']>=-1e-10,'gap')
        need(-1e-10<=r['primal']<=r['start'] and r['lower']>=-1e-10,'bounds')
        need((r['gap']<=1e-7)==(r['stop']=='gap')and(r['stop']!='limit'or r['steps']==48),'stop')
        need(all(r[k]>=r['lower']-1e-9 for k in ARMS),'rounded diagnostics')
    return dict(solve_count=sum(r['solves'] for r in records),max_steps=max(r['steps']for r in records),
        reasons={k:sum(r['stop']==k for r in records)for k in ('gap','limit','stalled')},
        max_gap=max(r['gap']for r in records),max_residual=max(r['max_abs_residual']for r in records),
        max_rounded_M_minus_lower=max(r['M']-r['lower']for r in records),
        max_abs_rounding_delta=max(abs(r['M']-r['primal'])for r in records),
        risk_sums={k:math.fsum(r[k]for r in records)for k in ('start','lower','primal','F','R','M')},
        rounded_worse_columns={k:sum(r['M']>r[k]for r in records)for k in 'FR'})

def run(path,anchor,folder=None):
    raw=Path(path).read_bytes()
    need(0<len(raw)<=65536,'file size')
    data=read(path)
    base=dict(stage=data['stage'],receipt=hashval(raw),bytes=len(raw))
    if data['stage']!='complete':
        return dict(**base,eligible=False,primary_pass=False,error=data.get('error'),line=data.get('line'),
                    http=data.get('http'))
    prior=hashval(Path(anchor).read_bytes())
    need(prior in PINS,'prior')
    ref=read(anchor)
    need(data['protocol']=='P350-v1'and data['arms']==list(ARMS)and data['settings']==SETTINGS,'version')
    need(data['source']in('uci-zip','precomputed-windows'),'source')
    need(data['origin']==ref['origin']and data['projection']==ref['projection'],'projection')
    need(len(data['outer'])==len(data['locked'])==len(data['solve_ns'])==4,'folds')
    need(hashval(canonical(data['locked']))==data['commit'],'sealed models')
    need(len(data['ns'])==2 and all(type(n)is int and n>0 for n in data['ns']),'elapsed')
    cost=costs()
    mismatch=[];folds=[]
    def anchor_eq(v,u,name):
        if v!=u:mismatch.append(name)
    for f,(r,old,ns) in enumerate(zip(data['locked'],ref['locked'],data['solve_ns'],strict=True)):
        idx=[p for p in range(1,9)if (p-1)//2 in ((f+2)%4,(f+3)%4)]
        need(idx==r['ids']==old['people'],'train roster')
        need(len(ns)==3 and all(type(k)is int and k>0 for k in ns),'timing')
        need(r['exchange']==cost['per_fold']and r['model_bytes']==[cost['model']]*3,'format')
        need(len(r['models'])==3 and all(map(digest,r['models'])),'identities')
        need(0<=r['R_residual']<=1e-8 and math.isfinite(r['F_residual']) and r['F_residual']>=0,'baseline solve')
        for key in ('header','packets'):
            anchor_eq(r[key],old['fit'][key],f'{f}/{key}')
        anchor_eq(r['signals'],old['signals'],f'{f}/signals')
        anchor_eq(r['models'][:2],old['fit']['models'][:2],f'{f}/baseline_models')
        if folder is not None:
            blob=(Path(folder)/f'M{f}.bin').read_bytes()
            need(len(blob)==11164 and hashval(blob)==r['models'][2]and hashval(blob[:144])==r['header'],'exported head')
        folds.append(dict(fold=f,heads=dict(zip(ARMS,r['models'])),solve_ns=dict(zip(ARMS,ns)),objective=objective_audit(r['columns'])))
    panels={k:[]for k in ARMS}
    margins=[]
    for f,(row,old)in enumerate(zip(data['outer'],ref['outer'],strict=True)):
        need(row['ids']==old['ids']==[2*f+1,2*f+2]and len(row['arms'])==3,'test roster')
        for j,arm in enumerate(row['arms']):
            panels[ARMS[j]].extend(unpack(arm,2))
            margins.append(arm['margin'])
            if j<2:
                for k in ('correct','hits','pred'):
                    anchor_eq(arm[k],old['arms'][j][k],f'{f}/{ARMS[j]}/{k}')
        folds[f]['M_decisions']=row['arms'][2]['pred']
        folds[f]['M_min_margin']=row['arms'][2]['margin']
    vs={key:pair(panels['M'],panels[key])for key in 'FR'}
    good=not mismatch
    converged=sum(f['objective']['reasons']['gap']for f in folds)
    return dict(**base,protocol=data['protocol'],source=data['source'],numpy=data['numpy'],anchor=prior,
                locked_sha256=data['commit'],anchors_failed=mismatch,eligible=good,
                denominator=dict(windows=9120,classes=19,per_class=480,people=8,per_person=1140,new_blind=0),
                ns=data['ns'],solve_ns={k:sum(f['solve_ns'][k]for f in folds)for k in ARMS},
                smallest_margin=min(margins),cost=cost,folds=folds,gap_reached=converged,column_runs=76,
                linear_systems_M=sum(f['objective']['solve_count']for f in folds),
                vs=vs,primary_pass=good and all(x['passes']for x in vs.values()))
if __name__=='__main__':
    src=sys.argv[1]if len(sys.argv)>1 else 'select350.b64'
    prior=sys.argv[2]if len(sys.argv)>2 else ROOT/'recap331/select331.b64'
    folder=sys.argv[3]if len(sys.argv)>3 else None
    print(json.dumps(run(src,prior,folder),indent=2,sort_keys=True,allow_nan=False))
