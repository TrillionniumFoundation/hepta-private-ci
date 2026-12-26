"""Frozen repair-only necessary norm bounds; ideal real fixed-feature head."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib,json
from pathlib import Path
import numpy as np

def q(x):return Fraction.from_float(float(x))
def parse(x):return Fraction(int(x['numerator']),int(x['denominator']))
def rr(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator)}

def run(science,out):
    result={'scope':'ideal real affine head on observed F32 repair features; not an arbitrary F32 kernel proof',
            'repair_only':True,'new_model_calls':0,'new_optimizer_updates':0,'new_test_access':False,'cases':[]}
    for case in ['MNIST_7_1001','FashionMNIST_9_1001','FashionMNIST_2_1001']:
        folder=science/case;fit=json.loads((folder/'FIT_RESULT.json').read_text());row=fit['radius']['row']
        with np.load(folder/'COMMON_REPAIR_INPUTS.npz',allow_pickle=False) as b:
            H=b['H'];W=b['source_weight'];bias=b['source_bias'];Z=b['source_logits'];labels=b['repair_labels']
        R2=q(fit['radius']['radius'])**2;cap2=parse(fit['radius']['physical_cap2_exact'])
        arrays={};alias={};stats=Counter();details=[]
        for i,(h,y) in enumerate(zip(H,labels)):
            identity=hashlib.sha256(h.tobytes()).hexdigest();alias.setdefault(identity,set()).add(int(y))
            winner=int(np.argmax(Z[i]));y=int(y)
            if winner==y:continue
            hf=[q(v) for v in h];h2=sum(v*v for v in hf)
            margin=sum((q(W[y,j])-q(W[winner,j]))*hf[j] for j in range(32))+q(bias[y])-q(bias[winner])
            entry={'repair_index':i,'source_winner':winner,'label':y,'ideal_correct_minus_winner_margin':rr(margin)}
            stats['source_F32_errors']+=1
            for domain,coefficient in [('full',2),('row',1 if row in (y,winner) else 0)]:
                if margin>=0:
                    status='shadow_margin_nonnegative';needed=Fraction(0)
                elif not coefficient or not h2:
                    status='uneditable_negative_margin';needed=None
                else:
                    needed=margin*margin/(coefficient*h2)
                    status='finite_necessary_radius'
                excluded_R=(margin<0 and (needed is None or R2<needed))
                excluded_cap=(margin<0 and (needed is None or cap2<needed))
                entry[domain]={'status':status,'necessary_radius2_lower':None if needed is None else rr(needed),
                               'excluded_by_continuous_R':excluded_R,'excluded_by_physical_cap':excluded_cap}
                stats[domain+'_excluded_R']+=int(excluded_R);stats[domain+'_excluded_cap']+=int(excluded_cap)
                stats[domain+'_'+status]+=1
            details.append(entry)
        result['cases'].append({'case':case,'diagnosed_row':row,'counts':dict(stats),
                                'conflicting_label_exact_feature_aliases':sum(len(x)>1 for x in alias.values()),
                                'per_error_bounds':details})
    with out.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps({'cases':[{k:v for k,v in x.items() if k!='per_error_bounds'} for x in result['cases']]}))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--science',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();run(a.science,a.out)
