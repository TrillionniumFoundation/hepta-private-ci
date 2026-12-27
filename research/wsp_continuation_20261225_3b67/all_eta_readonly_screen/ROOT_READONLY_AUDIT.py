"""Independently check retained eta bounds; no solver or policy evaluation."""
from fractions import Fraction as F
from pathlib import Path
from collections import Counter
import hashlib,json,math,struct,time,zipfile

ROOT=Path('/workspace/scratch/3b67c274e91c')
BASE=Path('/tmp/hepta-wsp-3b67-two-law-q1-download/unpacked')
HERE=Path(__file__).parent


def pin(p):
    b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}


def full(row):
    n,d=int(row['numerator_hex'],16),int(row['denominator_hex'],16)
    assert d>0 and math.gcd(n,d)==1 and not (n==0 and row['negative'])
    return F(-n if row['negative'] else n,d)


def reference(ref,dictionary):
    row=dictionary[ref['sha256']];q=full(row)
    n,d=abs(q.numerator),q.denominator
    a=n.to_bytes(max(1,(n.bit_length()+7)//8),'big');b=d.to_bytes(max(1,(d.bit_length()+7)//8),'big')
    raw=struct.pack('>BII',int(q<0),len(a),len(b))+a+b
    assert hashlib.sha256(raw).hexdigest()==ref['sha256']
    scaled=q*2**64
    assert ref['Q64']==[scaled.numerator//scaled.denominator,-((-scaled.numerator)//scaled.denominator)]
    return q


def main():
    start,cpu=time.perf_counter(),time.process_time()
    screen=json.loads((HERE/'RESULT.json').read_bytes())
    assert pin(HERE/'RESULT.json')=={'bytes':2176306,'sha256':'8ffcce3c4aa4568c394e237c01e41e49e437dc3f31ab1200c0ce1c4dce9b9ad6'}
    paths={'eta_results':ROOT/'ndu_constrained_lp/results/ETA_RESULTS.json',
           'q1_result':BASE/'results_q1/RESULT.json','q1_fractions':BASE/'results_q1/FRACTIONS.private.json',
           'support_archive':BASE/'input/SUPPORT_INPUT.private.zip','constrained_source':BASE/'reference/legacy_probability.py'}
    for k,p in paths.items():assert pin(p)==screen['input_pins'][k]
    original=json.loads(paths['eta_results'].read_bytes());q1=json.loads(paths['q1_result'].read_bytes())
    dictionary=json.loads(paths['q1_fractions'].read_bytes())['fractions']
    b=reference(q1['baselines'][0]['root_SUBMIT0']['J'],dictionary)
    cap=reference(q1['baselines'][0]['E6_budgets']['CVaR'],dictionary)
    cap1=reference(q1['baselines'][1]['E6_budgets']['CVaR'],dictionary)
    assert b==full(screen['primary_baseline_J']) and cap==full(screen['primary_risk_cap']) and cap1==full(screen['secondary_risk_cap'])
    with zipfile.ZipFile(paths['support_archive']) as z:
        objects={}
        for name,expected in screen['support_member_pins'].items():
            raw=z.read(name);assert {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}==expected
            objects[name]=json.loads(raw)
    layout=objects['CLOSURE_LAYOUT.private.json'];family=objects['POLICIES.private.json'];old=objects['PREVIOUS_RESULT.private.json']
    etas=sorted({F(r['fee'])+k for r in layout['nodes'] for k in [-1,0,1]})
    assert len(etas)==len(original['rows'])==len(screen['rows'])==len(old['eta_records'])==276
    assert old['completed'] and old['global_eta_unconstrained_optimality_verified'] and family['completed']
    count,origins,unresolved=Counter(),Counter(),Counter();retained=[]
    for i,(eta,row,new,prior,older) in enumerate(zip(etas,original['rows'],screen['rows'],family['eta_policies'],old['eta_records'])):
        assert i==row['ordinal']==new['ordinal']==prior['ordinal']==older['ordinal']
        assert eta==F(row['eta'])==F(new['eta'])==F(prior['eta'])==F(older['eta'])
        assert prior['score']==older['score'] and new['upstream_family_score']==prior['score']
        upper=F(row['rigorous_upper']['Q64'][1],2**64)
        inherited=F(prior['score']['Q48'][1],2**48)
        assert row['inherited_unconstrained_upper']['Q64']==[int(inherited*2**64)]*2
        if row['rigorous_upper']==row['inherited_unconstrained_upper']:
            origin='retained_unconstrained_Bellman_Q48_upper';assert upper==inherited
        else:
            origin='retained_exact_repaired_constrained_dual_upper'
            assert row['rigorous_upper']==row['rigorous_repaired_dual_upper'] and row['status']==0 and upper<=inherited
        assert new['upper_origin']==origin and new['original_upper']==row['rigorous_upper']
        assert full(new['upper_ceiling_minus_exact_primary_baseline'])==upper-b
        assert full(new['eta_minus_risk_cap'])==eta-cap
        assert row['excluded_from_global_upper_by_exact_eta_bound']==(eta>cap)
        if eta>cap:kind='excluded_eta_above_risk_cap'
        elif upper<=b:kind='excluded_no_strict_primary_gain'
        else:kind='retained_primary_eta';retained.append(i)
        assert kind==new['classification'] and new['original_numerical_status_used_as_proof'] is False
        if row['status']!=0:
            assert origin=='retained_unconstrained_Bellman_Q48_upper'
            if eta<=cap:assert row['numerical_infeasible_is_not_a_proof']
            unresolved[kind]+=1
        count[kind]+=1;origins[origin]+=1
    secondary=[{'ordinal':i,'eta':str(e)} for i,e in enumerate(etas) if e<=cap1]
    assert dict(count)==screen['classifications'] and dict(origins)==screen['upper_origins']
    assert retained==screen['retained_primary_ordinals']==[184] and etas[184]==1
    assert secondary==screen['secondary_eta_grid_after_exact_risk_bound'] and len(secondary)==192
    result={'schema':'hepta-root-independent-saved-eta-screen-audit-v1','passed':True,
            'screen':pin(HERE/'RESULT.json'),'source':pin(Path(__file__)),
            'original_input_pins':screen['input_pins'],'classifications':dict(count),'origins':dict(origins),
            'numerically_unresolved_by_classification':dict(unresolved),
            'only_retained_primary_eta':'1','retained_primary_ordinal':184,'secondary_remaining':192,
            'scope':'Necessary screen for positive shared true-CVaR gain using inherited verified primary bounds; original Bellman and repaired-dual proofs are reused, not recomputed.',
            'new_LPs':0,'new_DPs':0,'new_PMFS':0,'new_models':0,
            'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-start}
    p=HERE/'ROOT_READONLY_AUDIT_RESULT.json';assert not p.exists()
    p.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print(json.dumps({'passed':True,'result':pin(p),'CPU_seconds':result['CPU_seconds']}))


if __name__=='__main__':main()
