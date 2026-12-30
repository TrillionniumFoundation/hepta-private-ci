"""Exchangeable causal expert mixture, using only archived sequence log likelihoods."""
from pathlib import Path
import numpy as np
import math,hashlib,argparse,json,io,zipfile

def check(ok):
    if not ok:raise ValueError('archive or arithmetic')

def fetch(ids,root,k):
    oid=ids[k];f=root/oid
    check(len(oid)==40 and set(oid)<=set('0123456789abcdef') and not f.is_symlink() and f.is_file() and f.stat().st_size<1000000)
    buf=f.read_bytes()
    check(hashlib.sha1(b'blob '+str(len(buf)).encode()+b'\0'+buf).hexdigest()==oid)
    return buf


def numeric(raw):
    check(raw[:8]==b'\x93NUMPY\x01\x00'and len(raw)<=3_000_000)
    dims,_,dtype=np.lib.format.read_array_header_1_0(io.BytesIO(raw[8:]))
    check(dtype.kind in 'biuf'and math.prod(dims)*dtype.itemsize<=len(raw))
    arr=np.load(io.BytesIO(raw),allow_pickle=False)
    check(np.isfinite(arr).all())
    return arr

def arrays(raw,names=None):
    with zipfile.ZipFile(io.BytesIO(raw))as buf:
        files=buf.infolist()
        check(0<len(files)==len(set(v.filename for v in files))<=64)
        check(sum(t.file_size for t in files)<10_000_000)
        return {t.filename[:-4]:numeric(buf.read(t))for t in files if t.filename.endswith('.npy')and(names is None or t.filename[:-4]in names)}

def evaluate(ids,root):
    get=lambda n:fetch(ids,root,'P'+str(n))
    row=lambda n:json.loads(fetch(ids,root,'R'+str(n)))
    audio=row(11048)
    source=audio['dataset']
    cal=audio['panels']['new_cal']
    a=get(2741)
    check(hashlib.sha256(a).hexdigest()==cal['sha256']and len(a)==cal['bytes'])
    features=arrays(a,['x'])['x']
    check(list(features.shape)==cal['shape']==[480,6,16]and not audio['feature_pipeline']['uses_labels'])
    order=numeric(get(2744))
    check(order.dtype.str=='<u2'and order.shape==(3,128,32)and order.max()<len(features))
    panel=dict(input_shape=list(features.shape),schedule=list(order.shape),
        revision=source['revision'],unique_in_each=[len(np.unique(v))for v in order])
    currents=[]
    for i in [2269,2270,2271]:
        x=arrays(get(i))
        check(x['currents'].shape[0]==x['y'].shape[0]==19000 and x['y'].dtype.str=='|b1')
        currents.append(x)
    exposure=[dict(length=19000,input_channels=x['currents'].shape[1],repetitions=x['y'].shape[1],events=int(x['y'].sum()))for x in currents]
    check(np.array_equal(currents[0]['currents'],currents[1]['currents']))
    risk=[]
    for i,m in enumerate(row(14050)['results']):
        b=get(2781+i)
        check(m['seed']==1801+i and hashlib.sha256(b).hexdigest()==m['data_sha256'])
        truth=arrays(b,['test_true_risk'])['test_true_risk']
        check(truth.shape==(256,))
        means={}
        for name,v in m['models'].items():
            y=np.array(v['test_predictions'],dtype=np.float64)
            check(y.shape==truth.shape and np.all((y>0)&(y<1)))
            nll=-float(np.mean(truth*np.log(y)+(1-truth)*np.log1p(-y)))
            rmse=float(np.mean((truth-y)**2)**.5)
            check(abs(nll-v['test_expected_nll'])<1e-12 and abs(rmse-v['test_risk_rmse'])<1e-12)
            means[name]=[round(nll,11),round(rmse,11)]
        risk.append(means)
    source=row(9972)
    edit={}
    for study in source['runs']:
        vals=study['metrics']['held']
        arm=study['arm']
        delta=[];hit=[];counts=[]
        for k in ['current','past','protected']:
            v,p=vals['metrics'][k],vals['parent'][k]
            counts.append(v['count'])
            check(v['count']==p['count'])
            delta.append(v['nll']-p['nll']);hit.append(v['top1']-p['top1'])
        check(counts==[12,24,72]and delta[0]<0 and delta[1]<0 and delta[2]>0)
        lam=-(12*delta[0]+24*delta[1])/(72*delta[2])
        entry=dict(per_group_nll=delta,per_group_top1=hit,critical_relative_cost=lam,
            equal_weight_delta=(12*delta[0]+24*delta[1]+72*delta[2])/108,quality_gate=vals['quality_gate'])
        if arm in edit:check(edit[arm]==entry)
        else:edit[arm]=entry
    history=row(14211)
    diff={}
    for regime in ['reset','held']:
        d=np.array([v[regime]for v in history['differences']])
        diff[regime]={k:dict(diverged=int((v!=0).sum()),max=int(np.abs(v).max()))for k,v in zip(history['units'],d.T)}
        check(diff[regime]==history['summary'][regime])
    states=arrays(get(1805))
    maxima=[float(np.abs(v-states[k.replace('_direct','_segmented')]).max())for k,v in states.items()if k.endswith('_direct')]
    check(len(maxima)==12)
    trajectory=arrays(get(2785))
    check(len(trajectory['time'])==8001 and np.all(np.diff(trajectory['time'])>0))
    span=[round(float(np.ptp(trajectory['x_gamma_'+g])),10)for g in ['0.2','0.8']]
    q=row(12077)
    check(q['passed']and not any(q[k]for k in ['training_executed','lp_executed','data_factory_executed']))
    e=row(17384)
    check(sum(e['counts'])==e['samples']and not e['native_owner_used'])
    proto=row(17571)
    return dict(audio=panel,exposure=exposure,first_two_current_arrays_equal=True,risk=risk,edit=edit,
       raw_runs=len(source['runs']),controller=diff,analytic_protocol_only=True,
       direct_segment_pairs=len(maxima),max_numerical_error=max(maxima),trajectory_span=span,
       event_histogram_total=e['samples'],protocol_warmup=proto['warmup_calls'],protocol_repeats=proto['measured_repeats'])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('map',type=Path);p.add_argument('cache',type=Path)
    a=p.parse_args()
    print(json.dumps(evaluate(json.loads(a.map.read_text()),a.cache),sort_keys=True,indent=1))
