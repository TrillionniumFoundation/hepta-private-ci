"""Read saved predictions only; no forward, gradient, optimizer or data split."""
import argparse,hashlib,json,math
from fractions import Fraction
from pathlib import Path
import numpy as np

def read_npz(path,ledger):
    b=path.read_bytes();ledger.append({'path':str(path),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
    with np.load(path,allow_pickle=False) as z:return {k:z[k].copy() for k in z.files}
def pair_sign(y,p):
    a=p[y==1,None];b=p[None,y==0]
    return (a>b).astype(np.int8)-(a<b).astype(np.int8)
def exact_auc(sign):return Fraction(int((sign.astype(np.int64)+1).sum()),2*sign.size)
def dump(path,obj):
    with path.open('x') as f:json.dump(obj,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--local',required=True);ap.add_argument('--cloud',required=True);ap.add_argument('--out',required=True);args=ap.parse_args()
    local=Path(args.local);cloud=Path(args.cloud);out=Path(args.out);out.mkdir(exist_ok=False)
    ledger=[];rows=[]
    for d in sorted(local.glob('fresh-*-s*')):
        if not d.is_dir():continue
        c=cloud/d.name/'wsp_init';left=read_npz(d/'predictions.npz',ledger);right=read_npz(c/'predictions.npz',ledger)
        lw=read_npz(d/'weights.npz',ledger);cw=read_npz(c/'initial.npz',ledger)
        if set(lw)!=set(cw) or not all(np.array_equal(lw[k],cw[k]) for k in lw):raise ValueError('initial model differs')
        y=left['y'];p=left['wsp'];q=right['step0']
        if not np.array_equal(y,right['y']) or p.shape!=q.shape:raise ValueError('labels/order differ')
        if not all(np.isfinite(x).all() and ((x>=0)&(x<=1)).all() for x in (p,q)):raise ValueError('probability domain')
        a=pair_sign(y,p);b=pair_sign(y,q);changed=a!=b;lp=exact_auc(a);cp=exact_auc(b)
        gap=np.abs(p[y==1,None]-p[None,y==0]);bits_p=p.view(np.uint64);bits_q=q.view(np.uint64)
        delta=np.maximum(bits_p,bits_q)-np.minimum(bits_p,bits_q)
        transitions={f'{i}_to_{j}':int(np.sum((a==i)&(b==j))) for i in (-1,0,1) for j in (-1,0,1) if i!=j}
        row={'key':d.name,'dataset':d.name[6:].rsplit('-s',1)[0],'n':len(y),'same_labels_order':True,'same_initial_model_arrays':True,
             'different_probability_words':int(np.sum(bits_p!=bits_q)),'max_abs_probability_delta':float(np.max(np.abs(p-q))),
             'max_ulp_distance':int(delta.max()),'changed_threshold_actions':int(np.sum((p>.5)!=(q>.5))),
             'local_auc_exact':str(lp),'cloud_auc_exact':str(cp),'auc_delta_exact':str(cp-lp),
             'local_auc':float(lp),'cloud_auc':float(cp),'changed_cross_class_pairs':int(changed.sum()),
             'all_cross_class_pairs':int(changed.size),'local_ties':int(np.sum(a==0)),'cloud_ties':int(np.sum(b==0)),
             'changed_pair_local_max_gap':float(gap[changed].max()) if changed.any() else 0.,'pair_transitions':transitions,
             'local_brier_fsum':math.fsum((float(x)-int(z))**2 for x,z in zip(p,y))/len(y),
             'cloud_brier_fsum':math.fsum((float(x)-int(z))**2 for x,z in zip(q,y))/len(y)}
        rows.append(row)
    if len(rows)!=20:raise ValueError('expected twenty step0 programs')
    summary={}
    for ds in sorted({r['dataset'] for r in rows}):
        rr=[r for r in rows if r['dataset']==ds]
        summary[ds]={'local_auc_mean':math.fsum(r['local_auc'] for r in rr)/len(rr),'cloud_auc_mean':math.fsum(r['cloud_auc'] for r in rr)/len(rr),
            'changed_probability_words':sum(r['different_probability_words'] for r in rr),'max_abs_delta':max(r['max_abs_probability_delta'] for r in rr),
            'changed_cross_class_pairs':sum(r['changed_cross_class_pairs'] for r in rr),'changed_threshold_actions':sum(r['changed_threshold_actions'] for r in rr),
            'maximum_changed_pair_gap':max(r['changed_pair_local_max_gap'] for r in rr)}
    result={'status':'completed','scope':'Read-only comparison of saved local WSP and cloud step0 arrays; no model evaluation or training',
        'models':20,'same_model_and_labels_all':True,'forward_calls':0,'gradient_calls':0,'worlds_generated':0,'summary':summary,'rows':rows,
        'attribution_limit':'Tiny saved prediction changes explain exact Mann-Whitney AUC differences. This does not uniquely identify NumPy, BLAS, CPU or preprocessing as the upstream numerical cause.'}
    dump(out/'RESULT.json',result);dump(out/'READ_LEDGER.json',ledger);print(json.dumps(result['summary'],indent=2))

if __name__=='__main__':main()
