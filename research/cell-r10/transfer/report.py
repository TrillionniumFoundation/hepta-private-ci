from learn import *
from pathlib import Path
import collections
out=[]
for task in ['wikidev','insvalid','wikitest','instest']:
    a=np.genfromtxt(p/(task+'-utility.csv'),delimiter=',',names=True,dtype=int)
    spec=list(csv.DictReader((p/(task+'-metrics.csv')).open()))
    for left,right in [('newfit','newall'),('newfit','oldgap'),('newall','oldall'),('tree','treeold'),('tree','newfit')]:
        u,v=[next(row for row in spec if row['mode']==k)for k in (left,right)]
        b=int(u['hits'])-int(v['hits']);c=int(v['calls'])-int(u['calls'])
        delta=a[left]-a[right];assert delta.sum()==b*50+c
        out.append([task,left,right,b,c,delta.sum()/50,*metric(delta,a['group']),np.count_nonzero(delta>0),np.count_nonzero(delta<0)])
with (p/'paired.csv').open('w')as f:
    w=csv.writer(f,lineterminator='\n');w.writerow('task left right extra_hits saved_calls net low_pp high_pp wins losses'.split());w.writerows(out)
if (p/'lazy.csv').exists():
    rows=list(csv.DictReader((p/'lazy.csv').open()))
    assert len(rows)==20
    for r in rows:
        assert int(r['hits'])+int(r['errors'])==int(r['n'])
        assert float(r['max_logit_error'])<1e-10
        if r['method']=='hia':
            assert all(r['output_sha']==q['output_sha'] for q in rows if q['task']==r['task']and q['method']in ('hia','pocket_fit'))
