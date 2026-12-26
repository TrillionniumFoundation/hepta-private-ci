"""Predeclared read-only price curves for sealed static actual outputs."""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path

MASKS=[''.join(x) for x in itertools.product('01',repeat=4)]
PRICES=[Fraction(0),Fraction(1,16),Fraction(1,8),Fraction(1,4),Fraction(1,2),Fraction(1),Fraction(2)]

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def dec(f):
    return Decimal(f.numerator)/Decimal(f.denominator)

def value(rows,price):
    terms=[(-4*(dec(r['_quality'])-price*dec(r['_cost']))).exp() for r in rows]
    return -(sum(terms)/Decimal(len(terms))).ln()/4

def mean_cost(rows):
    return sum((r['_cost'] for r in rows),Fraction())/len(rows)

def crossing(rows,copy):
    separation=min(r['_cost'] for r in rows)-max(r['_cost'] for r in copy)
    out={'strict_cost_separation':str(separation)}
    if separation<=0:
        return dict(out,status='monotonicity_condition_not_met')
    def difference(price):
        return value(rows,price)-value(copy,price)
    lo,hi=Decimal(0),Decimal(16)
    dlo,dhi=difference(lo),difference(hi)
    out.update(difference_at_zero=str(dlo),difference_at_16=str(dhi))
    if dlo<=0:
        return dict(out,status='copy_weakly_better_for_all_nonnegative_prices')
    if dhi>0:
        return dict(out,status='crossing_not_bracketed_in_fixed_interval')
    for _ in range(80):
        middle=(lo+hi)/2
        if difference(middle)>0:
            lo=middle
        else:
            hi=middle
    return dict(out,status='unique_empirical_crossing_bracketed',lower=str(lo),upper=str(hi),
                difference_lower=str(difference(lo)),difference_upper=str(difference(hi)),bisection_steps=80)

def calculate(data):
    groups={s:{m:[] for m in MASKS} for s in ('train','eval')}
    seen=set()
    for original in data['records']:
        r=dict(original)
        key=(r['split'],r['context'],r['mask'])
        if key in seen or key[0] not in groups or key[2] not in MASKS:
            raise ValueError('Duplicate or invalid key')
        seen.add(key)
        def exact_pair(value):
            if type(value) is not list or len(value)!=2 or any(type(x) is not int for x in value) or value[1]<=0:
                raise ValueError('Exact integer numerator/positive denominator pair required')
            return Fraction(value[0],value[1])
        q=[exact_pair(x) for x in r['qualities_fraction']]
        if len(q)!=4 or any(not 0<=x<=1 for x in q):
            raise ValueError('Four exact actual modality scores in [0,1] required')
        joint=exact_pair(r['joint_quality_fraction'])
        if joint!=sum(q,Fraction())/8+min(q)/2:
            raise ValueError('Exact joint quality differs')
        n,d=r['fee_fraction']
        if type(n) is not int or type(d) is not int or n<0 or d<=0:
            raise ValueError('Nonnegative exact fee required')
        if len(r['valid_modalities'])!=4 or any(type(x) is not bool for x in r['valid_modalities']) or type(r['text_nonempty']) is not bool:
            raise ValueError('Actual validity flags required')
        r['_quality'],r['_cost']=joint,Fraction(n,d)
        groups[r['split']][r['mask']].append(r)
    for split,plans in groups.items():
        expected=set(range(8,16)) if split=='train' else set(range(8))
        for rows in plans.values():
            if len(rows)!=8 or {r['context'] for r in rows}!=expected:
                raise ValueError('All eight fixed contexts and sixteen plans required')
    if len(seen)!=256:
        raise ValueError('Exactly 256 records required')
    output={'schema':'hepta.natural.static.price-sensitivity.v2','eta':4,'decimal_precision':100,
            'lambda_one_main_selection':data['primary_selected_mask'],'source_receipts':data['source_receipts'],
            'model_calls':0,'new_targets_read':False,'new_holdout':False,'curves':{},'selections':{},'crossings':{}}
    for price in PRICES:
        label=str(price)
        output['curves'][label]={}
        scores={}
        for split,plans in groups.items():
            output['curves'][label][split]={}
            for mask,rows in plans.items():
                score=value(rows,dec(price))
                eligible=all(all(r['valid_modalities']) and r['text_nonempty'] for r in rows)
                output['curves'][label][split][mask]={'ce':str(score),'mean_fee':str(mean_cost(rows)),'eligible':eligible}
                if split=='train' and eligible:
                    scores[mask]=score
        if not scores:
            raise ValueError('No eligible train plan')
        maximum=max(scores.values())
        near=[m for m,v in scores.items() if maximum-v<=Decimal('1e-8')]
        selected=min(near,key=lambda m:(mean_cost(groups['train'][m]),m))
        output['selections'][label]={'train_selected_mask':selected,'near_maximum_masks':near,
                'train_ce':str(scores[selected]),'eval_ce_same_plan':output['curves'][label]['eval'][selected]['ce']}
    for split,plans in groups.items():
        output['crossings'][split]={m:crossing(rows,plans['0000']) for m,rows in plans.items() if m!='0000'}
    output['lambda_one_selection_matches_main']=output['selections']['1']['train_selected_mask']==data['primary_selected_mask']
    return output

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    with localcontext() as ctx:
        ctx.prec=100
        result=calculate(json.loads(args.input.read_text()))
    result['input_sha256']=digest(args.input)
    result['source_sha256']=digest(__file__)
    result['protocol_sha256']=digest(Path(__file__).with_name('PROTOCOL_ZH.md'))
    (args.output/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'records':256,'prices':len(PRICES),'model_calls':0,
                      'lambda_one_selection_matches_main':result['lambda_one_selection_matches_main']}))

if __name__=='__main__':
    main()
