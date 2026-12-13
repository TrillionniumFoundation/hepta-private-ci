"""Retrospective sensitivity to fixed, correlated and repeated sign strings."""
import json,gzip,sys,csv,hashlib,io,subprocess
from pathlib import Path
from scipy.sparse.csgraph import connected_components
import numpy as np
from scipy.stats import t
def prepare(repo):
    oid='8c30294d79ac2b2f4c71b2769b74057d86143fbf'
    b=subprocess.check_output(['git','-C',repo,'cat-file','blob',oid])
    assert hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid
    return [np.array([float(v)for v in row[1:]if v not in ('','NA')])for row in list(csv.reader(io.StringIO(b.decode())))[1:]]
def main(repo):
    data=prepare(repo)
    assert len(data)==414
    labels=[np.diff(v)>0 for v in data]
    before={x.tobytes()for x in labels[:192]}
    after=[x.tobytes()for x in labels[192:]]
    metrics=dict(series=len(after),values=len(set(v.tobytes()for v in data[192:])),signs=len(set(after)),
                 identical_prior=sum(v in before for v in after))
    rows=list(csv.DictReader(open('hour193.second.csv')))
    credit=list(csv.DictReader(open('hour193.credit.csv')))
    values=[]
    for a,b in zip(rows,credit,strict=True):
        assert a['series']==b['series'] and a['window']==b['window']
        values.append([float(a[k])for k in ['meta','reset','old_learned','bases','old_v8']]+[int(b['pooled'])/int(b['n'])])
    means=np.array(values).reshape(222,6,6).mean(1)
    out=[]
    groups={}
    for window in ['tail599','prefix180']:
        mat=np.stack([x[-599:] if window=='tail599' else x[:180] for x in labels])
        sim=np.corrcoef(mat.astype(float));assert np.isfinite(sim).all()
        for level in [.8,.9,.95,.99,.9999999999]:
            # Component clustering includes historic rows; all members linked to history are excluded on the second pass.
            _,cluster=connected_components(sim>=level,directed=False)
            historic=set(cluster[:192]);new=cluster[192:]
            tag=window+'_'+str(level)
            groups[tag]=new.tolist()
            for filter_old in [0,1]:
                keep=[g for g in sorted(set(new)) if not filter_old or g not in historic]
                count=sum(g in keep for g in new)
                if len(keep)<2: continue
                m=np.array([means[new==g].mean(0)for g in keep])
                a,b,c,d,e,f=m.T
                gain=a-b
                low=gain.mean()-t.ppf(1-.05/144,len(m)-1)*gain.std(ddof=1)/np.sqrt(len(m))
                out.append([window,level,filter_old,int((sim[192:,:192].max(1)>=level).sum()),count,len(m),
                            *m.mean(0),gain.mean(),low,(f-b).mean(),(a-c).mean()])
    with open('dependence.csv','w')as handle:
        w=csv.writer(handle,lineterminator='\n')
        w.writerow('comparison rho remove_connected prior_near kept clusters meta reset old bases old_v8 pooled meta_reset lower pooled_reset meta_old'.split())
        w.writerows(out)
    Path('clusters.json').write_text(json.dumps(dict(summary=metrics,membership=groups),sort_keys=True))
    print(metrics)
if __name__=='__main__':main(sys.argv[1])
