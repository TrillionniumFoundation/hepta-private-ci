"""Independent speaker-group and kernel checks, rank-nine replay via physical bisection."""
from pathlib import Path
import os
os.sched_setaffinity(0,{0})
import io,sys,json,zipfile,numpy as np
from scipy.special import expit
from ..audit import setup,sha,read,peak
import hashlib
here=Path(__file__).resolve().parent

def check(path):
    result=read(here/'RESULT.json')
    pin=read(here/'SOURCE_MANIFEST.json')
    assert sha(here/'SOURCE_MANIFEST.json')==result['source']
    with zipfile.ZipFile(path) as z:
        def payload(name):
            b=z.read('audio/new_'+name+'.npz')
            assert hashlib.sha256(b).hexdigest()==pin['inputs']['audio/new_'+name+'.npz']
            return np.load(io.BytesIO(b),allow_pickle=False)
        c,d=payload('cal'),payload('dev')
        assert not np.intersect1d(c['speaker'],d['speaker']).size
        a=np.vstack((c['x'],d['x'])).astype(float)
        y=np.r_[c['y'],d['y']]
        group=np.r_[np.unique(c['speaker'],return_inverse=True)[1],np.unique(d['speaker'],return_inverse=True)[1]+4]
    bisect,p=setup()
    gain=(.25,.25)
    anchors=np.array(p['targets'])
    first=read(here.parent/'deep/RESULT.json')['calibration']['first']
    export=dict(source=sha(here/'RESULT.json'),audit=sha(Path(__file__)),roots=0,residual=0.,predictions=0,arms={})
    def physical(x,head=False):
        z,v,e=bisect(x if head else x+p['center_a'],gain)
        export['roots']+=x.size
        export['residual']=max(export['residual'],e)
        return v if head else z
    def fit(x,T):return np.linalg.solve(x.T@x+.001*len(x)*np.eye(x.shape[1]),x.T@T)
    def add(x):return np.column_stack((x,np.ones(len(x))))
    for name,B in [('flat',a),('centered',a-a.mean(1,keepdims=True))]:
        results={}
        for fold in [4,0,1,2,3]:
            tr=(group<4)&(group!=fold)
            te=group>=4 if fold==4 else group==fold
            Z=B.reshape(960,96)
            x=add((Z-Z[tr].mean(0))/Z[tr].std(0))
            T=np.where(y[tr,None]==np.arange(10),anchors[1],anchors[0])
            A=x[tr];Q=x[te]
            n=len(A)
            K=A@A.T
            C=np.linalg.solve(K**2+.001*n*np.eye(n),T)
            D=np.diag(K)[:,None]+np.diag(K)[None,:]-2*K
            denom=2*np.median(D[np.triu_indices(n,1)])
            R=np.linalg.solve(np.exp(-D/denom)+n*.001*np.eye(n),T)
            testD=(Q*Q).sum(1)[:,None]+np.diag(K)[None,:]-2*Q@A.T
            scores={'linear':Q@fit(A,T),'rbf':np.exp(-testD/denom)@R,'quadratic':(Q@A.T)**2@C}
            directions=[]
            for alpha in C.T:
                M=(A.T*alpha)@A
                values,P=np.linalg.eigh((M+M.T)/2)
                directions.append(P[:,np.argsort(abs(values))[::-1][:9]])
            U=np.hstack(directions)*1.5
            raw=np.vstack((A,Q))@U
            q=np.column_stack((raw,-raw))
            for style in ['hx_9','sigmoid_9']:
                if style=='hx_9':
                    fn=physical
                    slope,curv=first,p['curvature']
                else:
                    fn=lambda u:expit(u+np.log(3))-.75
                    slope,curv=3/16,-3/32
                z=fn(q)
                m=z[:n].mean(0);s=z[:n].std(0)
                teacher=(z[:n]-m)/s
                h=(z[n:].astype('f4').astype(float)-m)/s
                W=fit(add(teacher),T)
                W0=W
                for k in range(4):
                    tag=style+'_'+str(k+1)
                    if k:
                        e=T-add(teacher)@W
                        ms=np.array([(teacher.T*r)@teacher/n for r in (e-e.mean(0)).T])
                        _,V=np.linalg.eigh(np.einsum('nij,nkj->ik',ms,ms))
                        P=V[:,-7:][:,::-1]
                        def basis(p,squares):
                            col=[]
                            for i in range(7):
                                for j in range(i,7):
                                    u,v=p[:,i],p[:,j]
                                    col.append((u*v*(1 if i==j else np.sqrt(2.))) if squares else
                                               (u if i==j else (u+v)/np.sqrt(2.)))
                            return np.column_stack(col)
                        z=teacher@P
                        power=basis(z,True)
                        so=(3.e-7/12.)**(1./3)/max(1.,peak(teacher))
                        se=(24.e-7/110.)**.25/max(1.,peak(basis(z,False)))
                        mean=power.mean(0);sd=np.std(power-mean)
                        teacher=np.c_[teacher,(power-mean)/sd]
                        W=fit(add(teacher),T)
                        signal=np.column_stack((so*h,se*basis(h@P,False)))
                        out=fn(np.column_stack((signal,-signal))).astype('f4').astype(float)
                        plus,minus=np.hsplit(out,2)
                        width=h.shape[1]
                        old=(plus[:,:width]-minus[:,:width])/(2*so*slope)
                        sq=(plus[:,width:]+minus[:,width:])/(se**2*curv)
                        diag=sq[:,[0,7,13,18,22,25,27]]
                        ix=0
                        for i in range(7):
                            for j in range(i,7):
                                if i!=j:sq[:,ix]=(2*sq[:,ix]-diag[:,i]-diag[:,j])/np.sqrt(2.)
                                ix+=1
                        h=np.c_[old,(sq-mean)/sd]
                    scores[tag]=physical(add(h)@W,True)
                scores[style+'_carry']=add(h[:,:180])@W0
            for k,values in scores.items():
                if k not in results:results[k]=np.full(960,-1,int)
                results[k][te]=values.argmax(1)
            print(name,fold,flush=True)
        for i,phase in enumerate(['cal_loso','dev']):
            mask=(group//4)==i
            rows={}
            for tag,pred in results.items():
                expected=result['sets'][name][phase]['models'][tag]
                h=hashlib.sha256(pred[mask].astype('u1').tobytes()).hexdigest()
                correct=[int(((pred==y)&(group==g)).sum()) for g in range(i*4,i*4+4)]
                export['predictions']+=int(mask.sum())
                rows[tag]=dict(winners_match=h==expected['winner_hash'],groups_match=correct==expected['group_correct'])
            export['arms'][name+'_'+phase]=rows
    return export

if __name__=='__main__':
    out=check(Path(sys.argv[1]))
    print(out)
    with Path(sys.argv[2]).open('x') as g:json.dump(out,g,indent=2)

