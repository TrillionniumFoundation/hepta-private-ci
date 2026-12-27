"""Verify existing masked-A rank claims by exact integer minors, not modular rank.
No torch/native/model calls, candidate construction, labels or quality scoring.
"""
import ast,hashlib,json,math,struct,time
from fractions import Fraction as F
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
INPUT=ROOT/'pocket4_head_structure'

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def determinant(matrix):
    a=[list(row) for row in matrix];n=len(a);sign=1;previous=1
    assert all(len(row)==n for row in a)
    for k in range(n-1):
        pivot=next((i for i in range(k,n) if a[i][k]),None)
        if pivot is None:return 0
        if pivot!=k:a[k],a[pivot]=a[pivot],a[k];sign=-sign
        value=a[k][k]
        for i in range(k+1,n):
            for j in range(k+1,n):
                q,r=divmod(value*a[i][j]-a[i][k]*a[k][j],previous)
                assert r==0
                a[i][j]=q
            a[i][k]=0
        previous=value
    return sign*a[-1][-1]

def main():
    cpu=time.process_time()
    original=json.loads((ROOT/'neuron_audit/pocket48_analysis/ORIGINAL_QUALITY_PROTOCOL.json').read_bytes())['input_files']
    data={}
    for name in ('features','model_source','A','B'):
        raw=(INPUT/(name+'.private')).read_bytes()
        assert pin(raw)=={k:original[name][k] for k in ('bytes','sha256')}
        data[name]=raw
    claim_raw=(INPUT/'A_MASKED_RANK_RESULT.json').read_bytes();claim=json.loads(claim_raw)
    assert claim['PASS'] and claim['inputs']['features']==pin(data['features'])
    tree=ast.parse(data['model_source'])
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='MaskedActionLinear')
    forward=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='forward')
    expected=ast.parse('self.base(x)+F.linear(F.linear(x.index_select(-1,self.col_index),self.A),self.B)',mode='eval').body
    assert len(forward.body)==1 and ast.dump(forward.body[0].value)==ast.dump(expected)
    col=next(n for n in ast.walk(cls) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
        and n.func.attr=='register_buffer' and isinstance(n.args[0],ast.Constant) and n.args[0].value=='col_index')
    assert ast.dump(col.args[1])==ast.dump(ast.parse('torch.arange(64,device=base.weight.device)',mode='eval').body)
    assert len(data['B'])==8 and all(math.isfinite(x) and x!=0 for x in struct.unpack('<2f',data['B']))
    assert len(data['A'])==256 and all(math.isfinite(x) for x in struct.unpack('<64f',data['A']))
    assert len(data['features'])==72*256*4
    values=struct.unpack('<18432f',data['features']);assert all(math.isfinite(x) for x in values)
    rows=[[F(values[256*i+j]) for j in range(64)] for i in range(72)]
    active=[j for j in range(64) if any(row[j] for row in rows)]
    inactive=[j for j in range(64) if j not in active]
    assert active==claim['nonzero_columns'] and inactive==claim['all_72_zero_columns'] and len(active)==36
    scales=[max(row[j].denominator for row in rows) for j in range(64)]
    assert all(s&(s-1)==0 for s in scales)
    integers=[[int(row[j]*scales[j]) for j in range(64)] for row in rows]
    assert all((rows[i][j]*scales[j]).denominator==1 for i in range(72) for j in range(64))
    witnesses={}
    for kind,n in [('price',32),('combined',36)]:
        pivots=claim[kind+'_pivots'];ri=[r for r,c in pivots];ci=[c for r,c in pivots]
        assert len(ri)==len(set(ri))==len(ci)==len(set(ci))==n
        assert all(0<=r<(32 if kind=='price' else 72) for r in ri) and all(c in active for c in ci)
        minor=[[integers[i][j] for j in ci] for i in ri]
        value=determinant(minor);assert value!=0
        witnesses[kind]={'order':n,'rows':ri,'columns':ci,'column_scales':[str(scales[j]) for j in ci],
            'scaled_integer_determinant':str(value),'nonzero':True}
    assert claim['price_exact_real_rank']==32 and claim['combined_exact_real_rank']==36
    assert claim['real_PRICE_T_preserving_A_nullity']==32
    assert claim['real_all72_T_preserving_A_nullity']==28
    assert claim['real_ACT_response_rank_on_PRICE_kernel']==4
    out={'schema':'MASKED_A_INDEPENDENT_EXACT_INTEGER_MINOR_AUDIT_V1','PASS':True,
        'inputs':{n:pin(raw) for n,raw in data.items()},'audited_claim':pin(claim_raw),
        'audit_source':pin(Path(__file__).read_bytes()),'method':'Fraction-free integer determinants of two fixed witnesses; no modular-rank routine imported',
        'witnesses':witnesses,'price_rank':32,'all72_rank':36,'all72_zero_columns':inactive,
        'PRICE_real_kernel_dimension':32,'all72_real_kernel_dimension':28,
        'ACT_response_dimension_inside_PRICE_real_kernel':4,
        'forward_and_col_index_AST_verified':True,'fixed_B_nonzero':True,
        'proof':'Nonzero exact minors prove lower bounds; row count32 and nonzero-column count36 match upper bounds. The restricted-kernel rank follows by rank-nullity.',
        'scope':'Exact real dot products on captured72 rows. No F32 byte-feasibility, trust-radius, label fit, future-feature or quality claim.',
        'new_native_calls':0,'new_model_forwards':0,'new_worlds':0,'new_fit_or_quality_runs':0,
        'CPU_seconds':time.process_time()-cpu}
    with (HERE/'A_RANK_INDEPENDENT_AUDIT.json').open('x') as f:json.dump(out,f,indent=2);f.write('\n')
    print(json.dumps({k:out[k] for k in ['PASS','price_rank','all72_rank','ACT_response_dimension_inside_PRICE_real_kernel','CPU_seconds']}))

if __name__=='__main__':main()
