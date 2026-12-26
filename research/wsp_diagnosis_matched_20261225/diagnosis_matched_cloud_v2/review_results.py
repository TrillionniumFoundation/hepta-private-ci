"""Independent saved-result audit: integer raw residuals, no model forward/BP."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import time
import numpy as np

def f(v):return Fraction(int(v['numerator']),int(v['denominator']))
def q(v):return Fraction.from_float(float(v))
def sha(b):return hashlib.sha256(b).hexdigest()
def lift(values):
    values=[[Fraction(x) for x in row] for row in values]
    exponent=max(x.denominator.bit_length()-1 for row in values for x in row)
    assert all(x.denominator&(x.denominator-1)==0 for row in values for x in row)
    return np.array([[x.numerator*((1<<exponent)//x.denominator) for x in row] for row in values],dtype=object),exponent

def raw_loss_gradient(H,T,D):
    h,he=lift([[q(x) for x in row] for row in H]);t,te=lift([[q(x) for x in row] for row in T]);d,de=lift(D)
    pred=h@d.T;exponent=max(he+de,te)
    residual=pred*(1<<(exponent-he-de))-t*(1<<(exponent-te))
    J=Fraction(sum(int(x)**2 for x in residual.flat),2*len(H)*(1<<(2*exponent)))
    gradient=residual.T@h
    gradient=[[Fraction(int(x),len(H)*(1<<(exponent+he))) for x in row] for row in gradient]
    return J,gradient

def full_delta(D,rows):
    result=[[Fraction(0) for _ in range(32)] for _ in range(10)]
    for r,values in zip(rows,D):result[r]=[q(x) for x in values]
    return result

def main(science,program,out):
    start=time.process_time();wall=time.perf_counter();audit={'qualified':False,'model_calls':0,'optimizer_updates':0,'cases':[]}
    complete=json.loads((science/'COMPLETION.json').read_text());assert complete['science_complete'] and complete['exit_code']==0
    seal=json.loads((science/'SELECTION_SEAL.json').read_text())
    for name,pin in seal['files'].items():assert sha((science/name).read_bytes())==pin
    spec=json.loads((program/'reused/ASSET_SPEC.json').read_text());expected_updates=0
    for case in spec['cases']:
        folder=science/case['id'];fit=json.loads((folder/'FIT_RESULT.json').read_text());R=q(fit['radius']['radius'])
        with np.load(folder/'COMMON_REPAIR_INPUTS.npz',allow_pickle=False) as b:H=b['H'];T=b['T'];W=b['source_weight'];Z=b['source_logits'];labels=b['repair_labels']
        cap=sum(q(x)**2 for x in W.flat)/40000;assert cap==f(fit['radius']['physical_cap2_exact'])
        source=np.argmax(Z,1);row=min(range(10),key=lambda i:int((source[labels==i]==i).sum()))
        assert row==fit['radius']['row']
        other=Z.astype(np.float64);other[np.arange(200),labels]=-np.inf;target=np.zeros_like(T)
        target[np.arange(200),labels]=np.maximum(0.,other.max(1)+3.-Z[np.arange(200),labels].astype(np.float64));assert target.tobytes()==T.tobytes()
        cases={};bounds={};serials={}
        for name in ['full_direct','full_Adam','row_direct','row_Adam']:
            item=fit['candidates'][name];domain=name.split('_')[0];rows=item['rows']
            assert rows==(list(range(10)) if domain=='full' else [row])
            path=folder/item['artifact'];assert sha(path.read_bytes())==item['artifact_SHA256']
            with np.load(path,allow_pickle=False) as b:D=b['continuous_delta'];edited=b['classifier_weight']
            assert edited.dtype==np.float32 and D.dtype==np.float64
            full=full_delta(D,rows);n2=sum(x*x for a in full for x in a)
            assert (R*(1-Fraction(1,1<<34)))**2<=n2<=R*R
            actual=[[q(edited[i,j])-q(W[i,j]) for j in range(32)] for i in range(10)]
            for i in range(10):
                if i not in rows:assert edited[i].tobytes()==W[i].tobytes()
            actualn2=sum(x*x for a in actual for x in a);assert actualn2<=cap
            e2=sum((actual[i][j]-full[i][j])**2 for i in range(10) for j in range(32))
            s=item['serialization'];assert actualn2==f(s['effective_norm2_exact']) and e2==f(s['rounding_error2_exact'])
            assert e2<=q(s['rounding_error_upper'])**2
            J,gradient=raw_loss_gradient(H,T,full);storedJ,_=raw_loss_gradient(H,T,actual)
            assert J==f(item['continuous_J_exact']) and storedJ==f(item['stored_F32_J_exact'])
            if name.endswith('direct'):
                if R:
                    mu=q(item['fit']['mu'])
                    r2=sum((gradient[i][j]+mu*full[i][j])**2 for i in rows for j in range(32))
                    LB=J+mu*(n2-R*R)/2-r2/(2*mu);physical=J+mu*(n2-cap)/2-r2/(2*mu)
                    assert LB==f(item['continuous_LB_exact']) and physical==f(item['physical_cap_LB_exact'])
                else:LB=J;physical=None
                bounds[domain]=(LB,physical)
            else:expected_updates+=item['fit']['actual_updates'];assert item['fit']['actual_updates']==(1024 if R else 0)
            LB,physical=bounds[domain]
            assert LB==f(item['continuous_LB_exact']) and J>=LB and (physical is None or storedJ>=physical)
            serials[name]=(actualn2,q(s['rounding_error_upper']))
            cases[name]={'continuous_J':float(J),'raw_integer_objective_equal':True,'stored_J':float(storedJ),'continuous_gap':float(J-LB),'stored_norm2':float(actualn2)}
        for domain in ['full','row']:
            dn,de=serials[domain+'_direct'];an,ae=serials[domain+'_Adam']
            envelope=de+ae+2*R*Fraction(1,1<<34)
            assert fit['pairs'][domain]['qualified']==(True if not R else envelope<=R/4096)
            assert fit['pairs'][domain]['exact_stored_norm_equal']==(dn==an)
        selection=json.loads((folder/'SELECTION.json').read_text())
        for split in ['repair','validation','exposed_test_repeat']:
            result=json.loads((folder/(split+'_evaluation.json')).read_text())
            assert sha((folder/result['predictions_file']).read_bytes())==result['predictions_SHA256']
            with np.load(folder/result['predictions_file'],allow_pickle=False) as p:
                y=p['labels'];src=p['source']
                if split=='exposed_test_repeat':
                    raw=struct.pack('>II',2049,10000)+y.astype(np.uint8).tobytes()
                    assert sha(raw)==spec['data'][case['dataset']]['t10k-labels-idx1-ubyte']['sha256']
                recalls={}
                for name in ['source','full_direct','full_Adam','row_direct','row_Adam']:
                    pred=p[name];matrix=np.zeros((10,10),dtype=np.int64);np.add.at(matrix,(y,pred),1)
                    assert matrix.tolist()==result['metrics'][name]['confusion']
                    rec=[Fraction(int(matrix[i,i]),int(matrix[i].sum())) for i in range(10)];recalls[name]=rec
                    assert abs(float(sum(rec)/10)-result['metrics'][name]['BA'])<1e-15
                    if name!='source':
                        lost=int(((src==y)&(pred!=y)).sum());gained=int(((src!=y)&(pred==y)).sum())
                        assert lost==result['metrics'][name]['paired']['source_correct_lost'] and gained==result['metrics'][name]['paired']['source_wrong_gained']
                if split=='validation':
                    for name,choice in selection['choices'].items():
                        eligible=fit['pairs'][name.split('_')[0]]['qualified'];base=recalls['source'];new=recalls[name]
                        accepted=eligible and sum(new)>sum(base) and max(x-y for x,y in zip(base,new))<=Fraction(1,50)
                        assert accepted==choice['accepted']
        audit['cases'].append({'case':case['id'],'candidates':cases,'paired_norm_and_raw_objective_verified':True,'all_confusion_and_selection_counts_verified':True})
    assert expected_updates==complete['completed_Adam_updates']<=6144
    audit.update(qualified=True,actual_saved_Adam_updates=expected_updates,CPU_seconds=time.process_time()-start,wall_seconds=time.perf_counter()-wall)
    with out.open('x') as stream:json.dump(audit,stream,indent=2);stream.write('\n')
    print(json.dumps({'qualified':True,'cases':len(audit['cases']),'Adam_updates':expected_updates,'audit_CPU':audit['CPU_seconds']}))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--science',type=Path,required=True);p.add_argument('--program',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();main(a.science,a.program,a.out)
