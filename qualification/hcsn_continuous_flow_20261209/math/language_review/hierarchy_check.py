"""Independent, endpoint-based likelihood calibration of each interpolation table."""
from scipy.optimize import brentq
from review import build,read,Path,sys,np,json,HERE,STUDY,sha,LOW,HIGH,LN2,by_region

def cascade(base,seq,w,override=-1,stop=4):
    # Compute the final probability if the selected level is set to zero or one.
    l=r=base
    for j,(empirical,factor,group) in enumerate(seq[:stop]):
        if j==override:
            l=np.where(factor>0,empirical,l)
            r=np.where(factor>0,(1.-factor)*empirical+factor*r,r)
        else:
            z=np.where(factor>0,factor*w[j,group],1.)
            l=(1.-z)*empirical+z*l
            if j<override or override<0: r=l
            else: r=(1.-z)*empirical+z*r
    return l,r

def update(data,w,j,lo,hi,pooled,local):
    a,b=cascade(*data,w,j,j+1 if local else 4)
    active=(a!=b)
    groups=data[1][j][2]
    gap=0.
    for i in range(1 if pooled else 16):
        ix=active if pooled else active&(groups==i)
        if not ix.any():continue
        lower=a[ix]; upper=b[ix]
        delta=upper-lower
        def score(x):return np.sum(delta/((1.-x)*lower+x*upper))
        if score(lo)<=0: x=lo
        elif score(hi)>=0: x=hi
        else: x=brentq(score,lo,hi,xtol=5e-15)
        g=score(x)
        gap+=max((lo-x)*g,(hi-x)*g)
        if pooled: w[j]=x
        else: w[j,i]=x
    return float(gap/len(a))

def metrics(bank,w):
    out={}
    for name,case in bank.items():
        q,_=cascade(*case,w)
        assert (q>0).all() and (q<=1+1e-14).all()
        out[name]=by_region(-np.log(q).reshape(-1,64).sum(axis=1))
    return out

def audit(bank,w,lo,hi,pooled):
    # One-sided stationary condition for the final table, without sweeping again.
    support=0.; max_sign=0.; categories=active=0; sizes=[]
    for j in range(4):
        a,b=cascade(*bank['cal'],w,j)
        groups=bank['cal'][1][j][2]
        for i in range(1 if pooled else 16):
            sel=a!=b
            if not pooled: sel&=groups==i
            if not sel.any(): continue
            x=w[j,i]
            g=np.sum((b[sel]-a[sel])/((1-x)*a[sel]+x*b[sel]))/len(sel)
            step=max((lo-x)*g,(hi-x)*g)
            support+=step
            max_sign=max(step,max_sign)
            categories+=1
            active+=int(x==lo or x==hi)
            sizes.append(int(sel.sum()))
    return dict(direction_support=float(support),max_single_support=float(max_sign),
                identifiable_slots=categories,active_endpoints=active,min_support_targets=min(sizes))

def solve(root):
    layer={}
    data,checks=build(*read(root),layers=layer)
    bank={k:(layer['base'][k],layer['levels'][k]) for k in data}
    w=np.full((4,16),.5)
    peak=max(float(abs(cascade(*bank[k],w)[0]-X[0][:,:,4].ravel()).max()) for k,X in data.items())
    assert peak<1e-14
    del data
    orig=metrics(bank,w)
    full=json.loads((HERE/'EXTENDED.json').read_bytes())['all_train_dictionary']['metrics']
    branches={}
    for phys in (True,False):
        lo,hi=(LOW,HIGH) if phys else (.0001,.9999)
        for pooled in (True,False):
            key=('physical' if phys else 'wide')+('1' if pooled else '16')
            weight=w.copy()
            history=[{k:r['bits_per_byte'] for k,r in orig.items()}]
            gap=0.
            for t in range(9):
                for j in (range(4) if t==0 else reversed(range(4))):
                    gap=max(gap,update(bank['cal'],weight,j,lo,hi,pooled,t==0))
                m=metrics(bank,weight)
                h={k:r['bits_per_byte'] for k,r in m.items()}
                if t: assert h['cal']<=history[-1]['cal']+1e-11
                history.append(h)
            row=dict(table=weight.tolist(),history=history,peak_same_coordinate_support_nats=gap,
                     final=audit(bank,weight,lo,hi,pooled))
            for k in ('valid','test'):
                row[k]={}
                for kind,base in (('prefix',orig[k]),('whole',full[k]['WB_4'])):
                    d=np.subtract(m[k]['regions'],base['regions'])
                    row[k][kind]=dict(delta40=d.tolist(),lower_regions=int(sum(d<0)),
                                      delta_bpb=m[k]['bits_per_byte']-base['bits_per_byte'])
            branches[key]=row
            print(key,history[-1],row['final'],flush=True)
    return dict(peak_base_error=peak,branches=branches)

def verify(replay,source):
    other=json.loads(source.read_bytes())
    assert sha(STUDY/'hierarchy.py')==other['source']
    full=json.loads((HERE/'EXTENDED.json').read_bytes())['all_train_dictionary']['metrics']
    assert max(abs(full[k]['WB_4']['bits_per_byte']-other['meta']['full'][k]) for k in full)<1e-12
    peak=dict(delta40=0.,history=0.,table=0.)
    for name,row in replay['branches'].items():
        ref=other['models'][name]
        assert len(ref['history'])==len(row['history'])==10
        peak['history']=max(peak['history'],max(abs(a[k]-b[k]) for a,b in zip(ref['history'],row['history']) for k in a))
        peak['table']=max(peak['table'],float(abs(np.subtract(ref['table'],row['table'])).max()))
        peak['delta40']=max(peak['delta40'],float(abs(np.subtract(ref['delta40'],row['test']['prefix']['delta40'])).max()))
    assert max(peak.values())<1e-8,peak
    return dict(peak_errors=peak,archive_sha256=sha(source))

if __name__=='__main__':
    out=HERE/'HIERARCHY_REPLAY.json'
    res=json.loads(out.read_bytes()) if sys.argv[1]=='--compare' else solve(Path(sys.argv[1]))
    if len(sys.argv)>2: res['verification']=verify(res,Path(sys.argv[2]))
    out.write_text(json.dumps(res,indent=2,allow_nan=False)+'\n')

