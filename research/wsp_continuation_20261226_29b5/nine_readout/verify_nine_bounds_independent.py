"""Independent exact moment-to-bound audit; 64-term exponential bound for nine arms."""
import argparse, hashlib, json, time
from decimal import Decimal, localcontext, ROUND_CEILING
from fractions import Fraction as F
from pathlib import Path

def need(ok, code):
    if not ok: raise ValueError(code)
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def sqrt_upper(value):
    need(value>=0,'NONNEGATIVE_VARIANCE');scale=1<<80
    if not value:return F()
    with localcontext() as context:
        context.prec=90;x=(Decimal(value.numerator)/Decimal(value.denominator)).sqrt()*scale
        word=int(x.to_integral_value(rounding=ROUND_CEILING))
    while F(word,scale)**2<value:word+=1
    while word and F(word-1,scale)**2>=value:word-=1
    need(F(word-1,scale)**2<value<=F(word,scale)**2,'UNIQUE_UPPER_ENDPOINT')
    return F(word,scale)
def run(root,assets):
    wall,cpu=time.perf_counter(),time.process_time()
    names={'moments':root/'MOMENTS.private.json','report':root/'PAIRED_STATISTICS.json',
        'grids':assets/'design_source/SOURCE_GRIDS.public.json','support':assets/'design_source/SUPPORT_RESULT.public.json'}
    raw={k:p.read_bytes() for k,p in names.items()};data={k:json.loads(v) for k,v in raw.items()}
    report=data['report'];binding=report['binding'];groups=binding['groups']
    alpha=F(binding['confidence_failure_alpha']);log=F(binding['log_upper']);family=binding['family_size']
    penalty=F(binding['grid_penalty']);etas={(e['cohort'],e['law'],e['candidate']):F(e['eta']) for e in binding['etas']}
    grids={c:tuple(map(F,data['grids'][c]['thresholds'])) for c in ('iid','ood','pooled')}
    upper={c:F(data['support']['domains'][c]['loss_upper']) for c in ('iid','ood')};upper['pooled']=max(upper.values())
    need(sum(len(groups)*(len(v)+2) for v in grids.values())==family,'FAMILY_COVERAGE')
    term=total=F(1)
    for k in range(1,65):term*=log/k;total+=term
    need(total>2*family/alpha,'LOG_UPPER')
    need(report['interval_coordinates']==family and report['pairs']==binding['expected_pairs'],'REPORT_COUNTS')
    summaries={(s['cohort'],s['law'],s['candidate'],s['parent']):s for s in report['summaries']}
    need(len(summaries)==3*len(groups),'UNIQUE_REPORTS');checked=0;output=[]
    for cohort,thresholds in grids.items():
        record=data['moments'][cohort];n=record['count'];scale=record['scale'];block=len(thresholds)+2
        need(n==binding['expected_pairs'] and n>=2 and scale>0 and scale&(scale-1)==0,'MOMENT_HEADER')
        for name in ('lower_sum','upper_sum','square_low','square_high'):need(len(record[name])==block*len(groups),'MOMENT_VECTOR_LENGTH')
        for gi,(law,child,parent) in enumerate(groups):
            eta=etas[cohort,law,child];U=upper[cohort]
            widths=[20*(max(U-eta,0)+max(U-t,0)) for t in thresholds]+[2*(U+1),F(12)];bounds=[]
            for j,width in enumerate(widths):
                i=gi*block+j;lo,hi=record['lower_sum'][i],record['upper_sum'][i]
                sqlo,sqhi=record['square_low'][i],record['square_high'][i]
                need(lo<=hi and 0<=sqlo<1<<64 and sqhi>=0,'MOMENT_WORDS')
                sq=(sqhi<<64)+sqlo;minimum=0 if lo<=0<=hi else min(lo*lo,hi*hi)
                mean=F(lo,n*scale);variance=F(n*sq-minimum,n*(n-1)*scale*scale)
                need(variance>=0,'VARIANCE_ENCLOSURE')
                bounds.append(mean-sqrt_upper(2*variance*log/n)-7*width*log/(3*(n-1)));checked+=1
            bottleneck=min(range(block-2),key=lambda i:bounds[i]);risk=bounds[bottleneck]-penalty
            lower={'mean':bounds[-2],'calls':bounds[-1],'risk':risk};lower['J']=lower['mean']+lower['risk']/4+lower['calls']/100
            s=summaries[cohort,law,child,parent]
            need(all(v==F(s['lower_bounds'][k]) for k,v in lower.items()),'EXACT_BOUND_REPLAY')
            need(thresholds[bottleneck]==F(s['risk_bottleneck_grid_eta']),'RISK_BOTTLENECK')
            passes=lower['mean']>=0 and lower['risk']>=0 and lower['calls']>=0 and lower['J']>0
            need(passes==s['finite_sample_inequalities_pass'],'GATE_REPLAY')
            output.append({'cohort':cohort,'law':law,'candidate':child,'parent':parent,'passes':passes,'lower_bound_display':{k:float(v) for k,v in lower.items()}})
    need(checked==family,'COORDINATE_COUNT');need(all(p.read_bytes()==raw[k] for k,p in names.items()),'INPUTS_UNCHANGED')
    return {'schema':'hepta.wsp.independent-paired-bounds-review.v1','passed':True,'input_identities':{k:pin(v) for k,v in raw.items()},
        'coordinates_recomputed':checked,'summary_bounds_verified':len(output)*4,'sample_pairs':binding['expected_pairs'],
        'familywise_alpha':str(alpha),'new_model_forwards':0,'new_PMF_computations':0,'full_world_execution_replayed':False,
        'original_moment_accumulation_independently_rebuilt':False,'summaries':output,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-wall}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('root','assets','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();r=run(a.root,a.assets);a.output.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print(json.dumps(r))
