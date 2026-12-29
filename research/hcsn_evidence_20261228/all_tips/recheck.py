"""Re-aggregate numerical records downstream of the new branch-tip metadata."""
import argparse
from fractions import Fraction as F
from hashlib import sha1,sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent

def need(test,label):
    if not test:raise ValueError(label)

def blob(raw):
    return sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()

def load(folder,oid):
    for name in (oid,'src-'+oid):
        if (folder/name).is_file():
            raw=(folder/name).read_bytes()
            need(blob(raw)==oid,'object differs')
            return raw
    raise FileNotFoundError(oid)

def evaluate(words,coordinates,scores,action):
    comparison=words['comparison']
    blocks=comparison['blocks']
    body=sorted(k for k in blocks if k not in ('feature_major_readout','readout_bias'))
    changes={}
    for name,items in (('body76',body),('readout90',sorted(set(blocks)-set(body))),('whole166',sorted(blocks))):
        delta=sum(F(blocks[k]['squared_exact']) for k in items)
        n=sum(blocks[k]['changed_words'] for k in items)
        need(delta==F(comparison[name+'_delta']['squared_exact']),'squared norm')
        changes[name]=dict(changed=n,squared=str(delta))
    need(changes['whole166']['changed']==comparison['changed_binary64_words']==166,'nonmatching words')
    norms=coordinates['norms']
    def quantity(prefix):
        head=F(norms[prefix+'_head90']['squared_fraction'])
        need(head==sum(F(norms[prefix+'_'+k]['squared_fraction']) for k in ('weight80','bias10')),'head')
        return head
    scale=quantity('fixed_coordinate')/quantity('effective')
    need(scale==F(norms['squared_norm_ratio_new_over_old']['fraction']),'coordinate ratio')
    need(coordinates['coefficient_identity']['nonzero_exact_residuals']==0,'symbolic relation')
    need(scores['fresh_blind_claim'] is False and action['production_activation']=='NONE','scope')
    decisions={(x['model'],x['arm']):x for x in action['decisions']}
    result={}
    for row in action['incumbents']:
        key=row['model']
        need(words['models'][key]['sha256']==row['sha256'],'checkpoint mismatch')
        m=scores['models'][key]
        table=m['scores']
        base=table['zero_edit']
        total=base['rows']
        need(row['correct']==base['correct'] and total==row['rows']==3498,'baseline')
        for arm,v in table.items():
            need(v['rows']==total and abs(v['accuracy']-v['correct']/total)<1.e-12,'accuracy')
            if arm=='zero_edit':continue
            record=decisions.pop((key,arm))
            need(v['correct']-base['correct']==record['correct_delta']<0,'paired sign')
            need(record['action']=='REJECT_PROMOTION','gate')
        for typ,ct in m['paired'].items():
            need(sum(ct.values())==total,'pair size')
            for solver in ('ridge','adam'):
                need(ct[solver+'_only_correct']+ct['both_correct']==table[solver+'_'+typ]['correct'],'paired total')
        result[key]={'rows':total,'original_correct':base['correct'],
                     'arms':{k:{f:v[f]-base[f] for f in ['correct','logit_mse','probability_brier_per_row','cross_entropy']}
                             for k,v in sorted(table.items()) if k!='zero_edit'}}
    need(not decisions and len(result)==2,'missing arms')
    arms=[a for m in result.values() for a in m['arms'].values()]
    return dict(changes=changes,coordinate_squared_ratio=str(scale),coordinate_squared_ratio_display=float(scale),
                compared=result,n=len(arms),correct_lower=sum(v['correct']<0 for v in arms),
                loss_lower_accuracy_worse=sum(v['logit_mse']<0 and v['correct']<0 for v in arms),
                probability_brier_worse=sum(v['probability_brier_per_row']>0 for v in arms),
                cross_entropy_worse=sum(v['cross_entropy']>0 for v in arms))

def reproduce(folder,keys):
    raw=[load(folder,k) for k in keys]
    records=[json.loads(b) for b in raw]
    need(sha256(raw[2]).hexdigest()==records[3]['test_result_sha256'],'receipt')
    return evaluate(*records)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    args=p.parse_args()
    claim=json.loads((HERE/'counterexample.json').read_bytes())
    need(reproduce(args.folder,claim['objects'])==claim['results'],'aggregate results')
    print('Exact rational norms, candidate rejection counts and totals checked')
