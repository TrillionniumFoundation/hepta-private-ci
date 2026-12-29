"""Validate the derived inequalities and upward rounding with Python's standard library."""
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'research/hcsn_learn_weight_bound_20261229'
PRIOR=ROOT/'research/hcsn_learn_weight_hia_20261229'
Q=1<<48
S=1<<62


def check(b,reason):
    if not b:raise ValueError(reason)


def ratio(x):
    value=F(x['numerator'],x['denominator'])
    y=x['upper']
    check(value>=0 and math.isfinite(y) and F(y)>=value>F(math.nextafter(y,-math.inf)),'upper rounding')
    return value


def validate(report):
    check(report['mass']==Q and report['grid']==S and not report['includes_network_dynamics'] and
          not report['includes_accumulation'] and not report['scores_new_data'],'scope')
    check(report['source']==sha256((PRIOR/'RESULT.json').read_bytes()).hexdigest(),'reference')
    for name,pin in report['inherited'].items():
        path=ROOT/'tools/hcsn/learn_weight_hia_20261229'/name
        check(sha256(path.read_bytes()).hexdigest()==pin,'source')
    projections=json.loads((PRIOR/'SEED_CHECK.json').read_bytes())['sizes']
    output={}
    dims={'0.1B':1024,'0.5B':2048,'1B':2560}
    check(set(report['cases'])==set(dims),'widths')
    for k,n in dims.items():
        item=report['cases'][k]
        check(item['projection']==projections[k]['projection'] and item['width']==n,'shape')
        z={key:ratio(value) for key,value in item['bound'].items()}
        u=z['max_base_coordinate']
        d=z['max_state_coordinate']
        a=u+F(1,2*S)
        b=d*(F(1,4)+F(8,Q))+F(1,2*S)
        check(max(u,d,a,b)<F(1,2) and a==z['base_component_bound'] and b==z['state_component_bound']
              and a+b==z['palette_max'],'input bounds')
        term=z['base_coordinate_error']+z['state_coordinate_error']/4+d*F(8,Q)+F(1,S)
        rounding=(a+b)/(1<<24)
        weight=term+rounding
        check(z['quantization']==term and z['binary32']==rounding and
              z['weight']==z['per_hidden_l1']==weight and z['per_hidden_linf']==n*weight,'weight')
        diff=F(36,Q)+F(24,1<<80)
        check(z['real_simplex_extra']==diff*(u+z['base_coordinate_error']),'simplex')
        factor=z['projection_multiplier']
        squared=F(n*n,2)*(1+z['normalized_gram_infinity'])
        radius=F(1,1<<report['root_precision'])
        check((factor-radius)**2<=squared<=factor**2,'multiplier')
        intrinsic=z['active_gram_infinity']/2+z['cross_gram_infinity']/4
        total=intrinsic+factor*weight
        check(z['intrinsic_projection']==intrinsic and z['all_input_directions']==total
              and z['original_simplex_all_inputs']==total+diff/2,'projection')
        output[k]={key:item['bound'][key]['upper'] for key in
                   ['quantization','weight','per_hidden_linf','all_input_directions','original_simplex_all_inputs']}
    return output


if __name__=='__main__':
    raw=(OUT/'RESULT.json').read_bytes()
    content=validate(json.loads(raw))
    s=json.loads((OUT/'STRESS.json').read_bytes())
    check(s['certificate']==sha256(raw).hexdigest() and s['rows']==3*s['rows_per_width']==756,'stress link')
    for key,item in s['cases'].items():
        for obs,threshold in [('q62_error','quantization'),('weight_error','weight'),('input_l1','all_input_directions')]:
            check(item[obs]<=content[key][threshold],'stress test')
    print(json.dumps(dict(bounds=content,verified_numeric_inequalities=True,recomputed_tables=False),
                     sort_keys=True,indent=2,allow_nan=False))
