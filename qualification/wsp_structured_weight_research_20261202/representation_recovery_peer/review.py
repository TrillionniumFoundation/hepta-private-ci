"""Static-source peer plus predeclared local-equation/group samples; no oracle solve."""
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import struct
import time
import zipfile

ROOT=Path(__file__).resolve().parent
SRC=Path('/tmp/wsp-20a6-private-ci/qualification/wsp_structured_weight_research_20261202/representation_audit')
ACT=Path('/tmp/wsp-20a6-root-recovery/representation_v2/actual')

def sha(b):return hashlib.sha256(b).hexdigest()
def frac(v):return F(int(v['numerator']),int(v['denominator']))
def pin(p):
    b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}

start_cpu,start_wall=time.process_time(),time.monotonic()
plan=json.loads((ROOT/'PROTOCOL.json').read_text())
assert sha(Path(__file__).read_bytes())==plan['source_sha256']
for v in plan['input_pins']:assert pin(Path(v['path']))==v
p=json.loads((SRC/'PROTOCOL_FROZEN.json').read_text())
r=json.loads((ACT/'RESULT.json').read_text())
o=json.loads((ACT/'ORACLE.private.json').read_text())
input_root=Path(p['input_root']);mf=json.loads((input_root/'EXPORT_PROTOCOL.json').read_text())
rec={v['member']:v for v in mf['files']}
groups={k:{} for k in ('h_full','h_fixed_fixed','x_full','x_fixed_fixed')}
equations=0;stored_rows=0;sample_locations=[]
for wi,world in enumerate(o):
    name=f"original/{wi+9:02}_{world['world']}.zip"
    b=(input_root/name).read_bytes()
    assert sha(b)==rec[name]['sha256'] and len(b)==rec[name]['bytes']
    with zipfile.ZipFile(input_root/name) as z:
        g=json.loads(z.read('GRAPH.json'));h=z.read('ORIGINAL_H.f64le');x=z.read('X.f64le');s=z.read('ORIGINAL_KEEP_scores.f64le')
    n=len(g['states']);full=[frac(v) for v in world['full']];fixed=[frac(v) for v in world['fixed_B']]
    assert len(full)==len(fixed)==n
    selected=sorted({0,n//2,n-1})
    for state in selected:
        legal=[a for a,v in enumerate(g['masks'][state]) if v]
        scores=struct.unpack_from('<6d',s,state*48)
        terminal_best=max((0,4,5),key=lambda a:(scores[a],-a))
        for mode,vector,domain,key in [('full',full,legal,'full_argmax'),('fixed',fixed,[a for a in legal if a in (1,2,3)]+[terminal_best],'fixed_B_argmax')]:
            values={}
            for a in domain:
                values[a]=F(g['terminal'][state][a]) if a in (0,4,5) else sum((F(pr)*(vector[child]-F(fee)) for pr,child,fee in g['edges'][state][a-1]),F())
            assert vector[state]==max(values.values())
            assert set(world[key][state])=={a for a,v in values.items() if v==vector[state]}
            equations+=1
        assert full[state]>=fixed[state]
        sample_locations.append([world['world'],state])
    for state in range(n):
        sw=s[state*48:(state+1)*48];scores=struct.unpack('<6d',sw)
        terminals=tuple(sorted((0,4,5),key=lambda a:(-scores[a],a)))
        fixed_words=b''.join(sw[a*8:(a+1)*8] for a in (0,4,5))
        masks=tuple(g['masks'][state])
        for k,raw,profile in [('h_full',h[state*392:(state+1)*392],'full'),('h_fixed_fixed',h[state*392:(state+1)*392]+fixed_words,'fixed_B'),('x_full',x[state*680:(state+1)*680],'full'),('x_fixed_fixed',x[state*680:(state+1)*680]+fixed_words,'fixed_B')]:
            groups[k].setdefault(raw,[]).append((masks,set(world[profile+'_argmax'][state]),terminals))
        stored_rows+=1
sample_groups=[]
for k,mapping in groups.items():
    repeated={key:v for key,v in mapping.items() if len(v)>1}
    expected=r['audits'][k]
    assert len(mapping)==expected['groups'] and len(repeated)==expected['repeated_groups']
    assert sum(len(v) for v in repeated.values())==expected['states_in_repeated_groups']
    keys=sorted(repeated)
    chosen=list(dict.fromkeys([keys[0],keys[-1],min(keys,key=lambda a:(-len(repeated[a]),a))]))
    for raw in chosen:
        rows=repeated[raw];by_mask={}
        for mask,allowed,terminals in rows:by_mask.setdefault(mask,[]).append(allowed)
        assert all(set.intersection(*a) for a in by_mask.values())
        found=False;checked=0
        for perm in itertools.permutations(range(6)):
            if '_fixed' in k and tuple(a for a in perm if a in (0,4,5))!=rows[0][2]:continue
            checked+=1
            if all(next(a for a in perm if mask[a]) in allowed for mask,allowed,_ in rows):found=True;break
        assert found
        sample_groups.append({'profile':k,'representation_sha256':sha(raw),'rows':len(rows),'orders_checked':checked,'compatible':True})
out={'schema':'hepta.representation.recovery.static-peer.v1','status':'PASS_WITH_SCOPE_LIMITS',
 'source_reviewed':pin(SRC/'audit.py'),'result_reviewed':pin(ACT/'RESULT.json'),
 'no_full_oracle_reexecution':True,'new_models':0,'new_worlds':0,'source_static_review':{
 'DAG_oracle':'Reverse topological Bellman maxima are exact over the supplied finite graph; nonnegative edge masses preserve monotonicity. No probability normalization is introduced.',
 'nested_domains':'The fixed-B continuation domain plus the best fixed terminal contains KEEP choices and is included in full legal actions; full>=fixed>=KEEP follows by induction.',
 'same_mask_test':'Identical raw representation and mask must select one common action; empty intersection of exact optimal-action sets would be an obstruction to simultaneous statewise optimum.',
 'score_order_test':'Any shared deterministic score vector with first-index ties induces a total priority order. Testing720 orders, or120 orders respecting the fixed terminal order, is a necessary relaxation.',
 'early_exit':'Stopping order search on the first compatible order is sound for an existence diagnostic.',
 'negative_result_scope':'Zero conflict establishes compatibility of these finite relaxation tests only.'},
 'selected_state_rule':'Perworld fixed indices0,floor(n/2),n-1; chosen before execution',
 'sampled_states':sample_locations,'local_oracle_equations_checked':equations,
 'all_input_rows_regrouped_without_model_execution':stored_rows,
 'sampled_group_rule':'Perprofile first bytekey,last bytekey,and largest repeatedgroup (ties bytekey)',
 'sampled_groups':sample_groups,'all_four_group_counts_match':True,
 'limitations':['Raw byte equality can miss numerically equivalent representations such as signed zeros.','Arbitrary perrepresentation score orders need not be realizable by one affine head, the original norm ball, or coupled Call/Put outputs.','Fixed-terminal order relaxation ignores quantitative score spacings and can include infeasible intermediate ranks.','A statewise oracle relaxation is not a proof of Markov sufficiency, simultaneous root-optimality, fresh quality, or financial return.','Only96 local oracle equations and the predetermined repeatedgroups were independently numerically checked here; the reviewed producer source covers allstates.'],
 'cost':{'cpu_seconds':time.process_time()-start_cpu,'wall_seconds':time.monotonic()-start_wall}}
(ROOT/'RESULT.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'status':out['status'],'source_sha256':plan['source_sha256'],'result_sha256':sha((ROOT/'RESULT.json').read_bytes()),'local_equations':equations,'cost':out['cost']}))
