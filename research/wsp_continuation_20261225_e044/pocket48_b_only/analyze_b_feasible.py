"""Read-only exact binary32 feasibility proof over an existing cached head.
No torch, model forward, native call, fitted candidate, or quality evaluator.
"""
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
import hashlib, json, struct, time

P=Path(__file__).resolve().parent
SIGN=1<<31
MAX=0x7f7fffff
KMIN=0x00800000
KMAX=0xff7fffff

@lru_cache(None)
def val(w):
    e=(w>>23)&255; m=w&0x7fffff
    assert e<255
    s=m+(1<<23) if e else m
    power=e-150 if e else -149
    q=F(s*(1<<power)) if power>=0 else F(s,1<<(-power))
    return -q if w&SIGN else q

def rnd(x, zero_sign=0):
    if not x: return zero_sign<<31
    sign=SIGN if x<0 else 0; x=abs(x)
    n,d=x.numerator,x.denominator
    e=n.bit_length()-d.bit_length()
    if (n < d<<e) if e>=0 else (n<<(-e) < d): e-=1
    power=max(e-23,-149)
    a,b=(n,d<<power) if power>=0 else (n<<(-power),d)
    q,r=divmod(a,b)
    if 2*r>b or (2*r==b and q%2): q+=1
    if e < -126: return sign|q
    if q==(1<<24): q>>=1;e+=1
    if e>127: return ('overflow',-1 if sign else 1)
    return sign|((e+127)<<23)|(q-(1<<23))

def mul(a,b): return rnd(val(a)*val(b),(a^b)>>31)
def add(a,b): return rnd(val(a)+val(b),int(a==b==SIGN))
def word(k): return (~k)&0xffffffff if k<SIGN else k^SIGN
def key(w): return (~w)&0xffffffff if w&SIGN else w^SIGN

def output(base,t,b):
    p=mul(t,b)
    return p if isinstance(p,tuple) else add(base,p)

def compare(y,target):
    if isinstance(y,tuple): return y[1]
    return (val(y)>val(target))-(val(y)<val(target))

def first_key(base,t,target,strict):
    lo,hi=KMIN,KMAX+1
    while lo<hi:
        mid=(lo+hi)//2
        c=compare(output(base,t,word(mid)),target)
        if c>0 or (c==0 and not strict): hi=mid
        else: lo=mid+1
    return lo

def words(name):
    raw=(P/(name+'.private')).read_bytes()
    return list(struct.unpack('<'+'I'*(len(raw)//4),raw))

def identity(w):
    return {'word_hex':f'{w:08x}','exact':str(val(w)),
            'float':struct.unpack('<f',struct.pack('<I',w))[0]}

def sha(raw):return hashlib.sha256(raw).hexdigest()

def main():
    started=time.process_time()
    ids=json.loads((P/'SELECTED_INPUT_IDENTITIES.json').read_bytes())
    for name,rec in ids.items():
        raw=(P/(name+'.private')).read_bytes()
        assert len(raw)==rec['bytes'] and sha(raw)==rec['sha256']
    b,t,base,y,prod=map(words,['B','T','BASE','LOGITS','B_PRODUCT'])
    assert len(b)==2 and len(t)==72 and len(base)==len(y)==len(prod)==144
    assert all(val(x)>0 for x in t) and all(val(x)!=0 for x in y)
    rows=json.loads((P/'labels.private').read_bytes())['rows']
    assert [r['index'] for r in rows if r['role']=='PRICE']==list(range(32))
    assert [r['index'] for r in rows if r['role']=='ACT']==list(range(32,72))
    for i in range(72):
        for j in range(2):
            assert mul(t[i],b[j])==prod[2*i+j]
            assert output(base[2*i+j],t[i],b[j])==y[2*i+j]
    constraints=[]; intervals=[]
    for j in range(2):
        cr=[]
        for i in range(32):
            k=2*i+j
            lo=first_key(base[k],t[i],y[k],False)
            hi=first_key(base[k],t[i],y[k],True)-1
            assert lo<=key(b[j])<=hi
            assert output(base[k],t[i],word(lo))==y[k]
            assert output(base[k],t[i],word(hi))==y[k]
            assert compare(output(base[k],t[i],word(lo-1)),y[k])<0
            assert compare(output(base[k],t[i],word(hi+1)),y[k])>0
            cr.append({'price_row':i,'lower_key':lo,'upper_key':hi})
        lo=max(r['lower_key'] for r in cr);hi=min(r['upper_key'] for r in cr)
        intervals.append({'coordinate':j,'original':identity(b[j]),
            'lower':identity(word(lo)),'upper':identity(word(hi)),
            'lower_key':lo,'upper_key':hi,'feasible_word_count':hi-lo+1,
            'lower_active_rows':[r['price_row'] for r in cr if r['lower_key']==lo],
            'upper_active_rows':[r['price_row'] for r in cr if r['upper_key']==hi]})
        constraints.append(cr)
    bounds=[]
    for i in range(32,72):
        low=[];high=[]
        for j in range(2):
            iv=intervals[j]
            low.append(output(base[2*i+j],t[i],word(iv['lower_key'])))
            high.append(output(base[2*i+j],t[i],word(iv['upper_key'])))
        gap=val(low[0])-val(high[1])
        assert gap>0
        bounds.append({'act_row':i,'minimum_class0_minus_class1':str(gap),
            'lower_output_words':[f'{x:08x}' for x in low],
            'upper_output_words':[f'{x:08x}' for x in high],
            'all_logits_byte_constant':low==high,'all_feasible_argmax':0})
    result={'schema':'ACT2_B_ONLY_EXACT_FEASIBILITY_V1',
       'scope':'Existing cached T and BASE only; no model forward or quality evaluator.',
       'formula':'RN32(BASE_ij + RN32(T_i * B_j)); finite B; overflow rejected',
       'inputs':ids,'source_sha256':sha(Path(__file__).read_bytes()),
       'baseline_72_products_and_logits_exact':True,
       'feasible_set':'Cartesian product of the two inclusive binary32 word intervals',
       'intervals':intervals,'price_constraints':constraints,'act_bounds':bounds,
       'feasible_pair_count':intervals[0]['feasible_word_count']*intervals[1]['feasible_word_count'],
       'all_40_actions_identical_for_entire_feasible_set':True,
       'act_rows_all_logits_byte_constant':sum(r['all_logits_byte_constant'] for r in bounds),
       'minimum_act_margin':str(min(F(r['minimum_class0_minus_class1']) for r in bounds)),
       'new_native_calls':0,'new_model_forwards':0,'new_fit_or_quality_runs':0,
       'CPU_seconds':time.process_time()-started}
    (P/'B_ONLY_FEASIBILITY_RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['intervals','feasible_pair_count',
          'act_rows_all_logits_byte_constant','minimum_act_margin','CPU_seconds']},indent=2))

if __name__=='__main__':main()
