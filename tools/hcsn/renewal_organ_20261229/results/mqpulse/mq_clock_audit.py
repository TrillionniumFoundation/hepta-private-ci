"""Offline verification. Only standard-library arithmetic, no model or array library."""
from pathlib import Path
from fractions import Fraction as F
import sys,json
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import mq_clock_cert as q
import mq_clock_precision as p
from mq_clock_cert import require

def receipt(short):return json.loads((root/('mq_clock_'+short+'.json')).read_bytes())

def audit():
    proof=json.loads(json.dumps(q.main()))
    require(proof==receipt('cert'),'wave certificate')
    precisions=p.main()
    require(precisions==receipt('precision'),'precision certificate')
    require(proof['binary32']['total_bound']<.054896 and proof['real']['total_bound']<9.62e-10,'wave')
    replay=receipt('replay')
    counters={'integer_checks':0,'witnesses':0,'different_reductions':0}
    for w,L in q.SPECS:
        x=replay['results'][str(w)]
        require(x['table_verified'] and x['table_disagreements']==x['compact_disagreements']==0,'trace')
        require(x['count']==280,'synthetic sets')
        row=precisions['precision'][str(w)]
        alpha=p.reciprocal_scale(L)
        weights=list(map(F,row['weights']))
        require(len(weights)==41 and all(p.quantize(v,9)==v for v in weights),'quantized')
        require(row['corrected_9bit_bound']<.414 and row['minimum_8bit_span']>row['necessary_span_cap'],'threshold')
        require(row['uncorrected_9bit_bound']>.5,'uncentered bound')
        # Rebuild the 9-bit table extremizers in 40 independent bit coordinates.
        # The recorded table orders off first, then clocks 0 through 3.
        reference,*pulse=map(F,x['response_classes'])
        require(len(pulse)==4,'four taps')
        bias=alpha*reference*sum(weights)
        slopes=[alpha*(pulse[j//10]-reference)*weights[j]-q.COST[j%10] for j in range(40)]
        records=x['bounds']
        nine=records['direct_9bit']
        require(bias+sum(min(v,0) for v in slopes)==F(nine['min_exact']),'low')
        require(bias+sum(max(v,0) for v in slopes)==F(nine['max_exact']),'high')
        require(records['fp32']['with_dot']<.007343,'compact bound')
        for tag,b in records.items():
            if tag!='bf16_weight':
                require(b['with_dot']<.5 and not any(b['rounding_errors'].values()),'rounding')
                counters['integer_checks']+=x['count']*len(b['rounding_errors'])
            else:require(all(v>0 for v in b['rounding_errors'].values()),'8-bit example')
            for z in b['witnesses']:
                ideal=sum(c for m in z['mask'] for k,c in enumerate(q.COST) if (m>>k)&1)
                require(ideal==z['score'],'witness')
                counters['witnesses']+=1
                if tag!='bf16_weight':
                    require(all(round(v)==ideal for v in z['values'].values()),'witness score')
        counters['different_reductions']+=records['fp32']['left_right_different']
    return dict(masks=2**40,original=proof['binary32']['total_bound'],
                minimum_significand=9,statistics=counters)
if __name__=='__main__':print(json.dumps(audit(),sort_keys=True,separators=(',',':')))
