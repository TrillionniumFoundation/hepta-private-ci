"""New independent read-only recovery peer; not the lost 82926ad4 receipt.

No optimizer, model forward, rounded dot-circuit execution or DP solve is run.
Stored values are checked as solutions of every local equation on the pinned
acyclic graph. Stored candidate score words are reused from the producer's
pinned source49 receipt; robust INNER implications are rederived independently.
"""
from __future__ import annotations
import copy
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import struct
import time
import zipfile

ROOT = Path(__file__).resolve().parent
OWNER = Path('/tmp/wsp-20a6-neuron/recovery_v1')


def sha(b): return hashlib.sha256(b).hexdigest()
def raw(path): return Path(path).read_bytes()
def fraction(x): return F(int(x['numerator_hex'],16), int(x['denominator_hex'],16))
def fraction_json(x): return {'numerator_hex':format(x.numerator,'x'), 'denominator_hex':format(x.denominator,'x')}
def number(w):
    x=struct.unpack('<d',struct.pack('<Q',w))[0]
    assert math.isfinite(x)
    return x
def word(x): return struct.unpack('<Q',struct.pack('<d',float(x)))[0]
def scalar(x):
    assert type(x) in (int,float) and math.isfinite(x)
    return F.from_float(float(x))
def dot(a,b): return sum((x*y for x,y in zip(a,b) if x and y),F())
def packed(x): return struct.pack('<d',float(x))
def typed(x):
    if type(x) is float: return ['f64',f'{word(x):016x}']
    if type(x) is list: return ['list',[typed(v) for v in x]]
    if type(x) is dict: return ['dict',[[k,typed(v)] for k,v in sorted(x.items())]]
    assert x is None or type(x) in (int,str,bool)
    return [type(x).__name__,x]
def protect(model):
    t=copy.deepcopy(model)
    for i in range(3): t['network']['w2'][i]=None;t['network']['b2'][i]=None
    return typed(t)
def head(model):
    n=model['network'];assert len(n['w2'])==len(n['b2'])==4
    assert all(len(row)==48 for row in n['w2'])
    return [float(v) for j in range(4) for v in n['w2'][j]+[n['b2'][j]]]


def main():
    cpu0,wall0=time.process_time(),time.monotonic()
    plan=json.loads((ROOT/'PROTOCOL.json').read_text())
    assert sha(raw(__file__))==plan['source_sha256']
    for pin in plan['inputs']:
        b=raw(pin['path']);assert len(b)==pin['bytes'] and sha(b)==pin['sha256'],pin['path']
    p=json.loads(raw(OWNER/'RECOVERY_PROTOCOL.json'))
    result=json.loads(raw(OWNER/'actual_v1/RESULT.json'))
    cs=json.loads(raw(OWNER/'actual_v1/CONSTRAINTS_PRIVATE.json'))
    prop=json.loads(raw(OWNER/'actual_v1/SOLVER_PROPOSAL_PRIVATE.json'))
    values=json.loads(raw(OWNER/'actual_v1/VALUES_PRIVATE.json'))['worlds']
    export=json.loads(raw(p['export_protocol']['path']))
    prior=json.loads(raw(p['selected_policy']['path']))
    records={x['member']:x for x in export['files']}
    op=Path(p['original_dir'])
    with zipfile.ZipFile(op/'08_COMPLETE_MODELS.zip') as z: base_raw=z.read('ORIGINAL_KEEP.MODEL.json')
    assert sha(base_raw)=='cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b'
    restored=raw(OWNER/'restored_original/CANDIDATE_PRIVATE.MODEL.json')
    fresh=raw(OWNER/'actual_v1/CANDIDATE_PRIVATE.MODEL.json')
    assert restored==fresh+b'\n'
    assert len(restored)==384622 and sha(restored)=='0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e'
    base,cand=json.loads(base_raw),json.loads(restored)
    assert protect(base)==protect(cand)
    q0all,qall=head(base),head(cand)
    assert [word(x) for x in q0all[147:]]==[word(x) for x in qall[147:]]
    q0,q=[scalar(x) for x in q0all[:147]],[scalar(x) for x in qall[:147]]
    delta=[a-b for a,b in zip(q,q0)]
    radius=dot(q0,q0)/4; norm=dot(delta,delta)
    assert norm<=radius<1 and max(map(abs,q0))<2
    assert len(prop['x'])==147 and all(math.isfinite(x) for x in prop['x'])
    assert all(word(a+b)==word(c) for a,b,c in zip(q0all,prop['x'],qall))
    assert norm==fraction(result['exact_edit_squared'])
    assert radius==fraction(result['exact_radius_squared'])==fraction(cs['radius_squared'])
    rows=[([fraction(a) for a in r['a']],fraction(r['inner']),fraction(r['outer'])) for r in cs['rows']]
    assert len(rows)==3099 and all(len(a)==147 for a,_,_ in rows)
    slacks=[dot(a,delta)-b for a,b,_ in rows]
    assert min(slacks)>=0 and min(slacks)==fraction(result['minimum_inner_slack'])
    margin,guard=F(1,2**30),F(1,2**36)
    assert fraction(cs['margin'])==margin and fraction(cs['solver_guard'])==guard
    Araw=b''.join(packed(a) for row,_,_ in rows for a in row)
    def up(x):
        d=float(x)
        return math.nextafter(d,math.inf) if scalar(d)<x else d
    Braw=b''.join(packed(up(b+guard)) for _,b,_ in rows)
    assert Araw==raw(OWNER/'actual_v1/A.f64le')
    assert Braw==raw(OWNER/'actual_v1/B_SOLVER.f64le')
    assert sha(Araw)=='d9fea7bdead8b3d1ecca2c194f1a323ba3a3b21e89e6fa7d2f7e18d7065b73e5'
    assert sha(Braw)=='64e2b9cb0ccabfc3a684f68a1f88f99c8bd566eb16e3f50b5ad8d4f6722f2da2'
    # All A coefficients are exactly representable, not silently relaxed by cast.
    assert all(scalar(float(a))==a for row,_,_ in rows for a in row)

    work={'exact_inner_rows':3099,'comparison_memberships':0,'stored_policy_equations':0,
          'floor_action_equations':0,'gross_cost_local_equations':0,'stored_argmax_checks':0,
          'states':0,'new_solver_calls':0,'new_RN_dot_rows':0,'new_neural_forwards':0,
          'new_DP_solves':0,'new_worlds':0}
    inflation=(1+F(1,2**53))**11; eta=F(1,2**1074)
    scaled_gain=fraction(p['branch']['seed_root_gain'])
    tau=F(1,10000)/scaled_gain
    assert 0<tau<=1
    offset=0;membership_index=0;seen={};summaries=[]
    assert len(values)==16 and len(p['archive_order'])==16
    for name,v in zip(p['archive_order'],values):
        world_id=name[3:-4]
        assert v['id']==world_id
        zraw=raw(op/name);rec=records['original/'+name]
        assert len(zraw)==rec['bytes']==v['archive']['bytes']
        assert sha(zraw)==rec['sha256']==v['archive']['sha256']
        with zipfile.ZipFile(io.BytesIO(zraw)) as z:
            g=json.loads(z.read('GRAPH.json'));bind=json.loads(z.read('BINDINGS.json'))
            arrays={n:z.read(n) for n in ('ORIGINAL_H.f64le','ORIGINAL_KEEP_scores.f64le','ORIGINAL_KEEP_actions.i64le')}
        n=len(g['states'])
        for k,b in arrays.items(): assert sha(b)==bind['arrays'][k]['sha256']
        assert n==prior['world_state_counts'][len(summaries)]
        assert len(arrays['ORIGINAL_H.f64le'])==n*392
        assert len(arrays['ORIGINAL_KEEP_scores.f64le'])==n*48
        assert sorted(g['order'])==list(range(n))
        rank={s:i for i,s in enumerate(g['order'])}
        edges=[[[(scalar(prob),int(child),scalar(fee)) for prob,child,fee in act] for act in row] for row in g['edges']]
        terminals=[[scalar(x) for x in row] for row in g['terminal']]
        for s,row in enumerate(edges):
            for a in row:
                for prob,child,fee in a: assert prob>=0 and fee>=0 and rank[child]>rank[s]
        keep=list(struct.unpack('<'+'q'*n,arrays['ORIGINAL_KEEP_actions.i64le']))
        assert keep==v['keep_actions']==prior['keep_actions'][offset:offset+n]
        vf={k:[fraction(x) for x in v[k]] for k in ('keep_values','candidate_values','keep_gross','keep_fees','candidate_gross','candidate_fees','z','floor')}
        assert all(len(a)==n for a in vf.values())
        assert vf['keep_values']==[fraction(x) for x in prior['keep_values'][offset:offset+n]]
        expected_witness=keep.copy()
        if world_id=='IID_003': expected_witness[302]=1
        assert v['witness']==expected_witness
        assert all(x>=0 for x in vf['z'])
        if world_id!='IID_003': assert all(x==0 for x in vf['z'])
        else: assert vf['z'][g['initial']]==F(1,10000)
        seed=[a+b/tau for a,b in zip(vf['keep_values'],vf['z'])]
        assert vf['floor']==[a+b for a,b in zip(vf['keep_values'],vf['z'])]
        def action_value(s,a,vs):
            if a in (0,4,5): return terminals[s][a]
            return sum((prob*(vs[c]-fee) for prob,c,fee in edges[s][a-1]),F())
        for s in range(n):
            legal=[a for a,b in enumerate(g['masks'][s]) if b]
            sw=list(struct.unpack_from('<6Q',arrays['ORIGINAL_KEEP_scores.f64le'],s*48))
            sf=[scalar(number(x)) for x in sw]
            assert max(legal,key=lambda a:(sf[a],-a))==keep[s]
            work['stored_argmax_checks']+=1
            assert action_value(s,expected_witness[s],seed)==seed[s]
            for kind,policy in (('keep',keep),('candidate',v['candidate_actions'])):
                a=policy[s];assert a in legal
                vs,gs,cs_=vf[kind+'_values'],vf[kind+'_gross'],vf[kind+'_fees']
                assert vs[s]==action_value(s,a,vs)
                if a in (0,4,5):
                    assert gs[s]==terminals[s][a] and cs_[s]==0
                else:
                    assert gs[s]==sum((pr*gs[c] for pr,c,fee in edges[s][a-1]),F())
                    assert cs_[s]==sum((pr*(fee+cs_[c]) for pr,c,fee in edges[s][a-1]),F())
                assert vs[s]==gs[s]-cs_[s]
                work['stored_policy_equations']+=1;work['gross_cost_local_equations']+=2
            fixed=max([a for a in (0,4,5) if a in legal],key=lambda a:(sf[a],-a))
            cover=sorted([fixed]+[a for a in (1,2,3) if a in legal])
            assert cover==v['fixed_b_covers'][s]
            safe=[a for a in cover if action_value(s,a,vf['floor'])>=vf['floor'][s]]
            work['floor_action_equations']+=len(cover)
            assert safe==v['safe_actions'][s] and expected_witness[s] in safe
            assert vf['candidate_values'][s]>=vf['floor'][s]
            after=sf.copy()
            assert len(v['candidate_q_words'][s])==3
            for a in range(3): after[a+1]=scalar(number(int(v['candidate_q_words'][s][a],16)))
            actual=max(legal,key=lambda a:(after[a],-a))
            assert actual==v['candidate_actions'][s] and actual in safe
            work['stored_argmax_checks']+=1
            h=[scalar(number(x)) for x in struct.unpack_from('<49Q',arrays['ORIGINAL_H.f64le'],s*392)]
            assert h[-1]==1 and max(map(abs,h))<=1
            # R0<1 and |q0|<2 imply all candidate |q|<3; every source49
            # partial sum stays below148, precluding overflow in the bound.
            def form(a):
                coefficients=[F()]*147
                if a in (1,2,3):
                    j=(a-1)*49;coefficients[j:j+49]=h
                    anchor=q0[j:j+49]
                    mu=dot(h,anchor)
                    err=(inflation-1)*sum((abs(x)*(abs(y)+1) for x,y in zip(h,anchor)),F())+49*eta*inflation
                    return coefficients,mu,err
                return coefficients,sf[a],F()
            bad_actions=[a for a in cover if a not in safe]
            if bad_actions:
                wa,wm,we=form(expected_witness[s])
                for bad in bad_actions:
                    ba,bm,be=form(bad)
                    coeff=tuple(x-y for x,y in zip(wa,ba))
                    inner=bm-wm+we+be+margin;outer=bm-wm-we-be
                    key=(coeff,inner)
                    if key not in seen: seen[key]=len(seen)
                    index=seen[key]
                    membership={'world':world_id,'state':s,'witness':expected_witness[s],'unsafe':bad,'row':index}
                    assert membership==cs['memberships'][membership_index]
                    assert tuple(rows[index][0])==coeff and rows[index][1:]==(inner,outer)
                    membership_index+=1;work['comparison_memberships']+=1
            if s%128==0:
                assert time.process_time()-cpu0<plan['cpu_ceiling_seconds']
        gains=[a-b for a,b in zip(vf['candidate_values'],vf['keep_values'])]
        summary={'id':world_id,'states':n,'positive_states':sum(x>0 for x in gains),
                 'negative_states':sum(x<0 for x in gains),
                 'action_flips':sum(a!=b for a,b in zip(keep,v['candidate_actions'])),
                 'root_gain':fraction_json(gains[g['initial']])}
        expected=result['worlds'][len(summaries)]
        assert summary['positive_states']==expected['positive_states']
        assert summary['negative_states']==expected['negative_states']
        assert summary['action_flips']==expected['action_changes']
        assert gains[g['initial']]==fraction(expected['root_gain'])
        summaries.append(summary);offset+=n;work['states']+=n
    assert offset==8688 and len(seen)==3099 and membership_index==len(cs['memberships'])==3573
    # A valid independent dual lower bound on the exact INNER polyhedron.
    lambdas=[scalar(v) for v in prop['multipliers']]
    assert len(lambdas)==len(rows) and all(v>=0 for v in lambdas)
    at_lambda=[F()]*147; linear=F()
    for (a,b,_),lam in zip(rows,lambdas):
        if not lam: continue
        linear+=b*lam
        for j,v in enumerate(a):
            if v: at_lambda[j]+=v*lam
    dual=linear-dot(at_lambda,at_lambda)/2;primal=norm/2;gap=primal-dual
    assert gap>=0
    assert time.process_time()-cpu0<plan['cpu_ceiling_seconds']
    for pin in plan['inputs']: assert sha(raw(pin['path']))==pin['sha256']
    result_peer={'schema':'hepta.new.independent.recovery.peer.v1','status':'PASS',
       'scope':'New read-only peer; original candidate byte identity recovered, original source and old peer bytes not recovered',
       'source_sha256':sha(raw(__file__)),'protocol_sha256':sha(raw(ROOT/'PROTOCOL.json')),
       'original_candidate_sha256':sha(restored),'only_wrapper_difference':'one trailing LF, no parameter change',
       'protected_typed_tree_and_B49_unchanged':True,'changed_Q_words':sum(word(a)!=word(b) for a,b in zip(q0all[:147],qall[:147])),
       'radius_squared':fraction_json(radius),'edit_squared':fraction_json(norm),'norm_squared_over_R0_squared':float(norm/radius),
       'minimum_exact_inner_slack':fraction_json(min(slacks)),'minimum_exact_inner_slack_f64':float(min(slacks)),
       'A_raw_sha256':sha(Araw),'b_solver_raw_sha256':sha(Braw),'same_original_FISTA_problem_bytes':True,
       'work':work,'worlds':summaries,'negative_states':sum(s['negative_states'] for s in summaries),
       'positive_states':sum(s['positive_states'] for s in summaries),'action_flips':sum(s['action_flips'] for s in summaries),
       'positive_roots':sum(fraction(s['root_gain'])>0 for s in summaries),
       'weak_duality':{'primal':fraction_json(primal),'dual':fraction_json(dual),'gap':fraction_json(gap),
                       'primal_f64':float(primal),'dual_f64':float(dual),'gap_f64':float(gap),'relative_gap_f64':float(gap/primal)},
       'source_review':{'recovery_source_uses_one_SLSQP_with_analytic_jacobians':True,'no_neural_backprop_claim_only':True,
          'float_error_depth':11,'floating_multiplications_per_readout':49,'floating_additions_per_readout':49,
          'subnormal_term_per_readout':'49 * eta * (1+u)^11','no_overflow_enclosure':'|q0|<2, R0<1, |H|<=1 => |q|<3; partial sums below148',
          'all_state_policy_floor_implication':'Acyclic backward induction from action_value(floor)>=floor and nonnegative edge masses.',
          'normalization':'No probability renormalization; original additive sum p*(child-fee).'},
       'limits':['Candidate source49 RN arithmetic is reused from pinned new producer receipt, not independently re-executed here.',
                 'Fixed B terminal score words were byte preserved; B arithmetic is not recomputed here.',
                 'All16 worlds are adapted development data; no fresh generalization claim.',
                 'Near minimum norm pertains to this fixed witness INNER branch, not global NDU/policy optimality.',
                 'These new proof file bytes do not restore the lost old independent peer identity.'],
       'cost':{'cpu_seconds':time.process_time()-cpu0,'wall_seconds':time.monotonic()-wall0,
               'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    target=ROOT/'RESULT.json'
    with target.open('x') as f: json.dump(result_peer,f,ensure_ascii=False,indent=2);f.write('\n')
    print(json.dumps({'status':'PASS','sha256':sha(raw(target)),'cost':result_peer['cost'],
        'states':work['states'],'constraints':3099,'positive_states':result_peer['positive_states'],
        'negative_states':result_peer['negative_states'],'dual_gap':float(gap)}))


if __name__=='__main__': main()
