"""Independent fixed-cache arithmetic check; no candidate rounding import.
Uses host RN32 after a proved-exact binary64 intermediate, not new inference.
"""
import argparse, hashlib, json, struct, time
from fractions import Fraction as F
from pathlib import Path
def sha(raw): return hashlib.sha256(raw).hexdigest()
def dec(w): return struct.unpack('<f', struct.pack('<I', w))[0]
def enc(x): return struct.unpack('<I', struct.pack('<f', x))[0]
def word(k): return (~k)&0xffffffff if k<0x80000000 else k^0x80000000
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--inputs',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    a=parser.parse_args(); started=time.process_time()
    ids=json.loads((a.inputs/'SELECTED_INPUT_IDENTITIES.json').read_bytes())
    eraw=(a.inputs/'B_ONLY_FEASIBILITY_RESULT.json').read_bytes(); e=json.loads(eraw)
    checked={}
    for n,r in ids.items():
        raw=(a.inputs/(n+'.private')).read_bytes()
        assert len(raw)==r['bytes'] and sha(raw)==r['sha256']
        checked[n]={'bytes':len(raw),'sha256':sha(raw)}
    def words(n):
        raw=(a.inputs/(n+'.private')).read_bytes()
        return struct.unpack('<'+'I'*(len(raw)//4),raw)
    b,t,base,y,p=map(words,['B','T','BASE','LOGITS','B_PRODUCT'])
    assert len(b)==2 and len(t)==72 and len(base)==len(y)==len(p)==144
    assert all(dec(x)>0 for x in t) and all(dec(x)!=0 for x in y)
    steps=0
    def evaluate(i,j,bw):
        nonlocal steps
        tv,bv,av=dec(t[i]),dec(bw),dec(base[2*i+j])
        x=tv*bv; assert F(x)==F(tv)*F(bv)
        pw=enc(x); pv=dec(pw)
        x=av+pv; assert F(x)==F(av)+F(pv)
        steps+=2
        return pw,enc(x)
    for i in range(72):
        for j in range(2): assert evaluate(i,j,b[j])==(p[2*i+j],y[2*i+j])
    intervals=[]; boundaries=0
    # For positive t, separate rounded multiply/add are monotone. Matching
    # endpoints and strict adjacent inequalities pin each nonzero preimage.
    for j in range(2):
        cs=e['price_constraints'][j]
        assert [r['price_row'] for r in cs]==list(range(32))
        for r in cs:
            i,lo,hi=r['price_row'],r['lower_key'],r['upper_key']; target=y[2*i+j]
            assert evaluate(i,j,word(lo))[1]==evaluate(i,j,word(hi))[1]==target
            assert dec(evaluate(i,j,word(lo-1))[1])<dec(target)<dec(evaluate(i,j,word(hi+1))[1])
            boundaries+=1
        lo=max(r['lower_key'] for r in cs); hi=min(r['upper_key'] for r in cs)
        claim=e['intervals'][j]
        assert (lo,hi)==(claim['lower_key'],claim['upper_key']) and hi-lo+1==20
        assert f'{word(lo):08x}'==claim['lower']['word_hex']
        assert f'{word(hi):08x}'==claim['upper']['word_hex']
        intervals.append((lo,hi))
    outputs=[]
    for j,(lo,hi) in enumerate(intervals):
        out=[]
        for k in range(lo,hi+1):
            ys=[evaluate(i,j,word(k))[1] for i in range(72)]
            assert ys[:32]==list(y[j:64:2]); out.append(ys)
        outputs.append(out)
    margins=[None]*40; pairs=0
    for x0 in outputs[0]:
        for x1 in outputs[1]:
            pairs+=1
            for i in range(32,72):
                gap=F(dec(x0[i]))-F(dec(x1[i])); assert gap>0
                if margins[i-32] is None or gap<margins[i-32]: margins[i-32]=gap
    constants=sum(len({r[i] for r in outputs[0]})==len({r[i] for r in outputs[1]})==1 for i in range(32,72))
    assert pairs==e['feasible_pair_count']==400
    assert constants==e['act_rows_all_logits_byte_constant']==38
    assert str(min(margins))==e['minimum_act_margin']=='10329225/4096'
    for i,r in enumerate(e['act_bounds']):
        assert r['act_row']==i+32 and str(margins[i])==r['minimum_class0_minus_class1']
    result={'schema':'ACT2_B_ONLY_INDEPENDENT_ARITHMETIC_AUDIT_V1','PASS':True,
        'source_sha256':sha(Path(__file__).read_bytes()),'audited_result_sha256':sha(eraw),
        'input_identities':checked,'method':'host RN32 after exact binary64 product/sum, each checked with Fraction; candidate implementation not imported',
        'baseline_products_and_logits_checked':144,'independent_price_intervals_checked':boundaries,
        'coordinate_word_counts':[20,20],'feasible_pairs_exhaustively_checked':pairs,
        'fixed_cache_argmax_checks':pairs*40,'all_feasible_actions_class0':True,
        'exact_minimum_margin':str(min(margins)),'act_rows_with_constant_output_words':constants,
        'rounded_arithmetic_steps':steps,'new_HIA_calls':0,'new_full_model_forwards':0,
        'new_fit_or_quality_runs':0,'CPU_seconds':time.process_time()-started,
        'scope':'Existing T/BASE and PRICE32 ACT2 byte guard. No new market, NDU or price-forecast evidence.'}
    a.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['PASS','feasible_pairs_exhaustively_checked','exact_minimum_margin','CPU_seconds']}))
if __name__=='__main__': main()
