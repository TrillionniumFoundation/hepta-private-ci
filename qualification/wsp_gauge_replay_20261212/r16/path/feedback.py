"""Separate committed-return prediction error from the realized effect of replanning."""
from source import *
from labels import released
from evaluate import slices
from audit import hour
from argparse import ArgumentParser
def test(x,y,model,doc,base):
    u=doc[x.k+'__'+model+'__actions'].reshape(-1,4)
    w=doc[x.k+'__'+model+'__table']
    s=[doc[x.k+'__'+base+'__q'+str(j)].reshape(-1,len(patterns(j)),3)*4 for j in range(4)]
    counts=np.zeros(4,int);tape=np.zeros((x.hr,4),int);chosen=np.zeros((x.hr,3));direct=chosen.copy()
    limit=np.zeros(x.hr);seen=np.zeros(x.hr,bool);first=np.full(x.hr,-1)
    for i,pos in enumerate(x.ix):
        h,j=divmod(int(pos),4);a=counts[j];counts[j]+=1
        if seen[h]:continue
        seen[h]=True;first[h]=j;initial=w[i,1]
        assert u[h,j]==initial
        allq=patterns(j);z=s[j][a];p=allq[:,0]==initial
        if model in ('immediate','wait'):p&=(allq[:,1:]==0).all(1)
        v=z[:,1]if model=='nominal'else z.min(1)
        pick=np.where(p,v,-np.inf).argmax()
        tape[h,j:]=allq[pick];chosen[h]=z[pick]*G**j
        actual=y.data['q'+str(j)].reshape(-1,len(allq),3)[a]*4
        direct[h]=actual[pick]*G**j
        limit[h]=actual.min(1).max()*G**j
    # If a requested future action has no available input, its scheduled reward is zero.
    impossible=np.ones(len(x.t),bool);impossible[x.ix]=False;tape.ravel()[impossible]=0
    paths=np.zeros((2,x.hr,3,4))
    for m,t in enumerate((tape,u)):
        for h in range(x.hr):
            for l in range(3):paths[m,h,l]=hour(y.pay[4*h:4*h+4,l],t[h],.1)
    assert np.allclose(direct,paths[0,:,:,1],atol=1.e-12,rtol=0)
    assert np.all(limit>=paths[1,:,:,1].min(1)-1.e-11)
    return chosen,paths,tape,u,limit,first
def report(k,file):
    q=get('seal_'+k+'.json');assert q['source']==sha(file)
    assert get('seal_B.json')['predictions']==sha(O/'predictions.npz')
    cfg=get('preregistered.json');x=load(k);y=released(x,file)
    models=list(cfg['forecast']);rows=[];details=[];worst=0.
    with np.load(O/'predictions.npz',allow_pickle=False)as doc:
        for n in models+cfg['additional_controls']:
            base=n if n in models else 'direct_full'
            forecast,paths,tape,u,limit,j=test(x,y,n,doc,base)
            for l,tag in enumerate(['lag1','lag250','lag1000','worst']):
                if tag=='worst':
                    a=forecast.min(1);b,c=paths[:,:,:,1].min(2);holes=paths[:,:,:,3].max(2)>0
                else:
                    a=forecast[:,l];b,c=paths[:,:,l,1];holes=paths[:,:,l,3]>0
                diff=(tape!=u).any(1)
                err=b-a;feedback=c-b;net=c-a
                worst=max(worst,float(np.max(abs(net-err-feedback))))
                for group,mask in list(slices(x)):
                    if not mask.any():continue
                    clean=mask&~holes.any(0)
                    rows.append(dict(panel=k,group=group,arm=n,lag=tag,hours=mask.sum(),active=(mask&(j>=0)).sum(),
                                changed=(mask&diff).sum(),committed_trades=abs(tape[mask]).sum(),closed_trades=abs(u[mask]).sum(),
                                committed_holes=(mask&holes[0]).sum(),closed_holes=(mask&holes[1]).sum(),
                                forecast=a[mask].sum(),committed=b[mask].sum(),closed=c[mask].sum(),
                                forecast_error=err[mask].sum(),feedback=feedback[mask].sum(),net_error=net[mask].sum(),
                                committed_rmse=np.sqrt(np.mean(err[mask]**2)),clean_hours=clean.sum(),clean_feedback=feedback[clean].sum(),
                                hindsight_upper=limit[mask].sum()if tag=='worst'else None))
                if tag=='worst':
                    details.extend(dict(panel=k,arm=n,hour=int(x.t[4*h]),slot=j[h],change=int(diff[h]),forecast=a[h],
                                  committed=b[h],closed=c[h],prediction_error=err[h],feedback=feedback[h],upper=limit[h],
                                  committed_hole=int(holes[0,h]),closed_hole=int(holes[1,h]))for h in range(x.hr))
    assert worst<1.e-12
    save(k+'_feedback.csv',rows);save(k+'_feedback_hours.csv',details);print(k,len(details),worst)
if __name__=='__main__':
    parser=ArgumentParser();parser.add_argument('panel',choices=['B','C','F']);parser.add_argument('file',type=Path)
    q=parser.parse_args();report(q.panel,q.file)
