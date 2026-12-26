"""Exact real-rank diagnostic of captured ACT2 inputs; no new neural run."""
from pathlib import Path
from fractions import Fraction
import ast,hashlib,json,math,struct,time
P=Path(__file__).resolve().parent
PRIME=65521
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def modular_rank(matrix,columns):
    a=[row[:] for row in matrix];indexes=list(range(len(a)));rank=0;pivots=[]
    for column in range(columns):
        pivot=next((k for k in range(rank,len(a)) if a[k][column]),None)
        if pivot is None:continue
        a[rank],a[pivot]=a[pivot],a[rank];indexes[rank],indexes[pivot]=indexes[pivot],indexes[rank]
        inverse=pow(a[rank][column],-1,PRIME);a[rank]=[(v*inverse)%PRIME for v in a[rank]]
        for k in range(rank+1,len(a)):
            scale=a[k][column]
            if scale:a[k]=[(u-scale*v)%PRIME for u,v in zip(a[k],a[rank])]
        pivots.append([indexes[rank],column]);rank+=1
        if rank==len(a):break
    return rank,pivots
def main():
    start=time.process_time();identities=json.loads((P/'INPUT_IDENTITIES.private.json').read_bytes());inputs={}
    for name in ('features','model_source'):
        raw=(P/(name+'.private')).read_bytes();expected=identities[name]
        assert pin(raw)=={k:expected[k] for k in ('bytes','sha256')};inputs[name]=pin(raw)
    tree=ast.parse((P/'model_source.private').read_bytes())
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='MaskedActionLinear')
    bindings=[n for n in ast.walk(cls) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
              and n.func.attr=='register_buffer' and len(n.args)>=2 and isinstance(n.args[0],ast.Constant)
              and n.args[0].value=='col_index']
    assert len(bindings)==1;value=bindings[0].args[1]
    assert isinstance(value,ast.Call) and isinstance(value.func,ast.Attribute)
    assert value.func.attr=='arange' and len(value.args)==1 and ast.literal_eval(value.args[0])==64
    raw=(P/'features.private').read_bytes();assert len(raw)==72*256*4
    values=struct.unpack('<18432f',raw);assert all(math.isfinite(v) for v in values)
    rows=[values[i*256:i*256+64] for i in range(72)]
    nonzero=[j for j in range(64) if any(row[j]!=0 for row in rows)];zeros=[j for j in range(64) if j not in nonzero]
    assert all(PRIME%d for d in range(2,math.isqrt(PRIME)+1));modular=[]
    for row in rows:
        fractions=list(map(Fraction,row));assert all(v.denominator&(v.denominator-1)==0 for v in fractions)
        modular.append([v.numerator*pow(v.denominator,-1,PRIME)%PRIME for v in fractions])
    price,price_pivots=modular_rank(modular[:32],64);combined,all_pivots=modular_rank(modular,64)
    assert price==32 and combined==len(nonzero)==36
    result={'schema':'ACT2_MASKED_A_EXACT_REAL_RANK_V1','PASS':True,'inputs':inputs,
        'analysis_source':pin(Path(__file__).read_bytes()),'original_rows':72,'original_feature_width':256,
        'masked_A_columns':64,'nonzero_columns':nonzero,'all_72_zero_columns':zeros,
        'prime_verified_by_complete_trial_division':PRIME,'price_modular_rank':price,
        'combined_modular_rank':combined,'price_pivots':price_pivots,'combined_pivots':all_pivots,
        'price_exact_real_rank':price,'combined_exact_real_rank':combined,
        'real_PRICE_T_preserving_A_nullity':64-price,'real_all72_T_preserving_A_nullity':64-combined,
        'real_ACT_response_rank_on_PRICE_kernel':combined-price,
        'proof':'Dyadic inputs have denominators invertible modulo the checked odd prime. Modular minors prove lower bounds;32 PRICE rows and36 nonzero columns give matching upper bounds. ACT restricted to ker PRICE has rank(stacked)-rank(PRICE).',
        'scope':'Captured first64 features, exact real dot products and fixed B. Not a binary32 byte-preservation guarantee, feasible parameter-budget claim, candidate, label fit or quality gain.',
        'new_HIA_calls':0,'new_model_forward_calls':0,'new_parameter_fit_calls':0,'new_quality_runs':0,
        'CPU_seconds':time.process_time()-start}
    (P/'A_MASKED_RANK_RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['PASS','price_exact_real_rank','combined_exact_real_rank','real_ACT_response_rank_on_PRICE_kernel','CPU_seconds']}))
if __name__=='__main__':main()
