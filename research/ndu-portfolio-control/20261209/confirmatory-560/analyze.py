"""Invert a finite registered empirical-Bernstein family for paired independent clusters."""
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import hashlib,json,math,sys,tarfile
from pathlib import Path

def read(p):return json.loads(p.read_bytes())
def de(x):
    if isinstance(x,F):return D(x.numerator)/D(x.denominator)
    return D.from_float(x) if isinstance(x,float) else D(x)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def analyze(study,frozen_data,opportunities,output):
    plan=read(study/'PLAN.json');frozen=read(frozen_data);opp=read(opportunities)
    assert len(frozen)==len(opp)==560 and sha(frozen_data)==plan['previous_frozen_predictions_sha256']
    required={i for i,r in enumerate(frozen) if r['choices']['encoder']!=4}
    changed=sum(F(*map(int,opp[i]['prior'])) for i in required)
    assert len(required)==243 and changed==F(1719,4000)
    data={};physical=[0,0,0,0]
    for shard in range(4):
        folder=study/f'shard-{shard}';result=read(folder/'RESULT.json');paths=0
        for i,n,archive in result['groups']:
            g=read(folder/f'group-{i:03d}.json')
            assert i%4==shard and i not in data and i in required and g['index']==i
            w=F(*map(int,g['weight']))
            assert n==len(g['clusters'])==math.ceil(plan['allocation_base']*w/changed)
            assert [r['r'] for r in g['clusters']]==list(range(n))
            assert g['options']==[4,frozen[i]['choices']['encoder']] and g['public_sha256']==opp[i]['public_sha256']
            assert g['archive']==archive
            data[i]=(w,g);paths+=4*n
            physical[0]+=n;physical[1]+=archive['members'];physical[2]+=archive['raw_bytes'];physical[3]+=archive['bytes']
        assert result['paths']==paths and result['media']==4*paths
    assert set(data)==required and physical[0]==3186
    total_mass=sum(F(*map(int,r['prior'])) for r in opp);assert total_mass==1
    risk_sum=raw_sum=credit=D(0);terms={k:[] for k in ['R','inverse_lower','inverse_upper']}
    keys=['R','inverse_lower','inverse_upper']
    for i,(w,g) in sorted(data.items()):
        n=g['allocation'];alpha=de(w/n);opt=g['options'][1];prices=[65,140,155]
        credit+=de(w)*de(prices[opt//3]-140)
        for j,k in enumerate(keys):
            # This symmetric padding covers rounding in the range endpoints used to normalize X.
            lo,hi=map(de,g['ranges'][j]);lo-=D('1e-10');hi+=D('1e-10')
            center=de(g['center_r'] if j==0 else g['center_w']);center=max(lo,min(hi,center))
            values=[de(row[k]) for row in g['clusters']]
            assert min(values)>=lo and max(values)<=hi
            width=hi-lo
            weighted_sum=alpha*sum(values)
            ss=sum(((x-center)/width)**2 for x in values)
            terms[k].append((alpha*width,weighted_sum,ss))
            if k=='R':
                risk_sum+=weighted_sum
                raw_sum+=alpha*sum(de(row['R_sampled']) for row in g['clusters'])
    penalty=(D(20)/D('.05')).ln();reports={}
    for k,items in terms.items():
        cmax=max(row[0] for row in items);observed=sum(r[1] for r in items)
        witnesses=[]
        for frac in ['.25','.5','.75','.9','.97']:
            lam=D(frac)/cmax
            varpen=sum((-((1-lam*c).ln())-lam*c)*ss for c,v,ss in items)
            radius=(penalty+varpen)/lam
            witnesses.append({'lambda':str(lam),'fraction':frac,'variance_penalty':str(varpen),'radius':str(radius)})
        radius=min(D(v['radius']) for v in witnesses)
        reports[k]={'estimate':str(observed),'radius':str(radius),'lambda_witnesses':witnesses,'max_weighted_range':str(cmax)}
    numerical_allowance=D('1e-9')
    def tail(k,sign):
        return de(reports[k]['estimate'])+sign*(de(reports[k]['radius'])+numerical_allowance)
    bounds={'risk_difference':[str(tail('R',-1)),str(tail('R',1))],
            'recursive_inverse_difference':[str(tail('inverse_lower',-1)),str(tail('inverse_upper',1))]}
    result={'registered_population':560,'changed':len(data),'changed_prior':str(changed),'clusters':physical[0],'paired_seed_draws':2*physical[0],
            'actual_paths':4*physical[0],'actual_media':16*physical[0],'raw_members':physical[1],'raw_bytes':physical[2],'compressed_bytes':physical[3],
            'risk_RB_difference':str(risk_sum),'risk_sampled_difference':str(raw_sum),'exact_expectation_credit_difference':str(credit),
            'joint_familywise_95':bounds,'all_registered_wagers':reports,'numeric_reporting_guard':str(numerical_allowance),
            'conditional_claim':'Fixed trained rules and 560 public conditions, independent fresh clusters, paired arms. Risk is prior-weighted conditional squared MMD. W is the population ex-ante inverse value; smaller W means larger U. No inference on new latent configurations or natural data.'}
    with output.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k!='all_registered_wagers'}),flush=True)
if __name__=='__main__':
    with localcontext() as ctx:
        ctx.prec=75
        analyze(*(Path(s) for s in sys.argv[1:]))
