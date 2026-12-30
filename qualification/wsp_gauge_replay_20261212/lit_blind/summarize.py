"""Independent recomputation of rates and within-network consistency summaries."""
import csv,json,hashlib
from pathlib import Path
from statistics import mean
from collections import defaultdict

root=Path(__file__).resolve().parent
out=root/'results'
def data(p):
    if p.is_file():
        return p.read_bytes()
    import gzip,base64
    return gzip.decompress(base64.b64decode(p.with_name(p.name+'.gz.b64').read_bytes()))
def read(name):
    import io
    return list(csv.DictReader(io.StringIO(data(out/name).decode())))
def write(name,rows):
    with (out/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
def sha(p):
    return hashlib.sha256(data(p)).hexdigest()
def summarize(z):
    u=[a for a in z if a['truth']!='-1']
    h=[a for a in z if a['truth']=='-1']
    fields=dict(n_us=len(u),correct=sum(a['truth']==a['predicted'] for a in u),
        wrong=sum(a['truth']!=a['predicted']!='-1' for a in u),
        missed=sum(a['predicted']=='-1' for a in u),
        n_healthy=len(h),false_alarm=sum(a['predicted']!='-1' for a in h))
    if 'success' in z[0]:
        fields.update(accepted_us=sum(bool(a['selected']) for a in u),
           test_pass_us=sum(a['success']=='True' for a in u),
           gain_us=mean(float(a['gain']) for a in u),
           ba_us=mean(float(a['accuracy']) for a in u),
           tail_loss_us=mean(float(a['loss']) for a in u),
           accepted_healthy=sum(bool(a['selected']) for a in h),
           gain_healthy=mean(float(a['gain']) for a in h),
           ba_healthy=mean(float(a['accuracy']) for a in h),
           gain_joint=mean(float(a['gain']) for a in z),
           calls_joint=sum(int(a['calls']) for a in z))
    assert fields['correct']+fields['wrong']+fields['missed']==fields['n_us']
    return fields

def generate():
    ids=json.loads(data(out/'revealed_keys.json'))
    a=json.loads((out/'diagnosis_seal.json').read_text())
    b=json.loads((out/'selection_seal.json').read_text())
    for fn,h in a['programs'].items():
        assert sha(root/fn)==h==b['programs'][fn]
    assert a['decisions']==sha(out/'blind_choices.csv')
    assert a['reduced']==sha(out/'reduced_choices.csv')
    assert sha(out/'diagnosis_seal.json')==b['diagnosis']
    assert sha(out/'selected.csv')==b['selected']
    events=read('outcomes.csv')
    sel=read('selected.csv')
    assert len(sel)==len(events)==2520
    for r,t in zip(events,sel):
        assert all(r[k]==t[k] for k in t)
        assert int(r['truth'])==ids[r['id']]['truth']
        assert abs(float(r['gain'])+float(r['baseline'])-float(r['accuracy']))<1e-8
        if not r['selected']:
            assert abs(float(r['gain']))<1e-9
        if r['success']=='True':
            assert float(r['gain'])>0 and float(r['loss'])<=2.0000001
    grid=defaultdict(list)
    for r in events:
        for panel in ('all',r['panel']):
            grid[r['form'],r['normalized'],r['diagnostic'],panel].append(r)
    stats=[]
    for (form,n,k,p),z in sorted(grid.items()):
        stats.append(dict(form=form,norm=n,method=k,panel=p,**summarize(z)))
    write('summary.csv',stats)
    primary=[s for s in stats if s['panel']=='all' and s['norm']=='1' and s['form']=='base']
    write('primary.csv',primary)
    reduced=read('reduced_choices.csv')
    mini=[]
    for k in list(reduced[0])[3:]:
        for n in (1,2,5,10,20):
            records=[dict(predicted=e[k],truth=str(ids[e['id']]['truth'])) for e in reduced if int(e['n'])==n]
            row=dict(method=k,per_class=n,**summarize(records))
            if n==20:
                ref=next(s for s in primary if s['method']==k)
                assert all(v==ref[j] for j,v in row.items() if j!='per_class')
            mini.append(row)
    write('sample_size.csv',mini)
    compare=[]
    for k in sorted({(r['diagnostic'],r['normalized']) for r in events}):
        pairs={form:{(r['id'],r['panel']):r for r in grid[form,k[1],k[0],'all']} for form in ('base','rescaled')}
        x=pairs['base']
        y=pairs['rescaled']
        assert x.keys()==y.keys()
        compare.append(dict(method=k[0],norm=k[1],n=len(x),
            different_diagnoses=sum(x[i]['predicted']!=y[i]['predicted'] for i in x),
            different_choices=sum(x[i]['selected']!=y[i]['selected'] for i in x),
            different_ba=sum(abs(float(x[i]['gain'])-float(y[i]['gain']))>1e-9 for i in x),
            max_ba_diff=max(abs(float(x[i]['gain'])-float(y[i]['gain'])) for i in x)))
    write('rescaling.csv',compare)
    blocks=[]
    for p in primary:
        key=p['method']
        z=grid['base','1',key,'all']
        for case in ids:
            s=[r for r in z if r['id']==case]
            assert len(s)==5
            healthy=s[0]['truth']=='-1'
            blocks.append(dict(method=key,case=s[0]['source_name'],healthy=healthy,
                     exact_or_clean=sum(r['predicted']==r['truth'] for r in s),
                     interventions=sum(bool(r['selected']) for r in s),passes=sum(r['success']=='True' for r in s),
                     gain=mean(float(r['gain']) for r in s)))
    write('by_model.csv',blocks)
    print('Verified',len(events),'rows;',len(ids),'distinct models and',len(grid),'groups.')
if __name__=='__main__':
    generate()
