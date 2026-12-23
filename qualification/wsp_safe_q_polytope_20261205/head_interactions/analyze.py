"""Independent exact aggregation only; no producer import or model call."""
from fractions import Fraction as F
from pathlib import Path
from itertools import permutations
import hashlib
import json
import os
import resource
import time
import traceback

HERE = Path(__file__).resolve().parent
NAMES = {0:'empty', 1:'wait_only', 2:'read_only', 4:'repair_only',
         3:'without_repair', 5:'without_read', 6:'without_wait', 7:'full'}
PLAYERS = {1:'WAIT', 2:'READ', 4:'REPAIR'}

def rawjson(x):
    return (json.dumps(x, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()

def sha(b):
    return hashlib.sha256(b).hexdigest()

def add(dst, src, multiplier=F(1)):
    for k,v in src.items():
        dst[k] = dst.get(k,F()) + multiplier*v
        if dst[k] == 0:
            del dst[k]
    return dst

def dividend(mask):
    out = {}
    for t in range(8):
        if t and t & mask == t:
            out[t] = F((-1)**(mask.bit_count()-t.bit_count()))
    return out

def shapley(player):
    out = {}
    for order in permutations(PLAYERS):
        previous = 0
        for p in order:
            if p == player:
                add(out,{previous|p:F(1)},F(1,6))
                if previous:
                    add(out,{previous:F(1)},F(-1,6))
                break
            previous |= p
    return out

def band(x):
    a,b = (x['lo'],x['hi']) if isinstance(x,dict) else x
    a,b = F(a),F(b)
    assert a <= b
    return a,b

def evaluate(c,values):
    lo=hi=F()
    for k,v in c.items():
        a,b=values[k]
        lo += v*(a if v>0 else b)
        hi += v*(b if v>0 else a)
    assert lo<=hi
    return lo,hi

def record(b):
    return {'lo':str(b[0]),'hi':str(b[1]),'display_approx':[float(x)for x in b],
            'sign':'positive'if b[0]>0 else'negative'if b[1]<0 else'exact_zero'if b==(F(),F())else'unresolved'}

def main():
    start=time.perf_counter();cpu=time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(10,10))
    planraw=(HERE/'PLAN.json').read_bytes();plan=json.loads(planraw)
    assert not (HERE/'RESULT.json').exists()
    result={'schema':'hepta.frozen-three-head-coalition.v1','status':'RUNNING',
            'plan_sha256':sha(planraw),'new_forward_calls':0,'new_fits':0,'new_draws':0,'blind256_accessed':False}
    originals={}
    try:
        for row in plan['inputs']+plan['sources']:
            b=Path(row['path']).read_bytes()
            assert len(b)==row['bytes'] and sha(b)==row['sha256'],row['path']
            originals[row['path']]=b
        inputs={row['role']:json.loads(originals[row['path']])for row in plan['inputs']}
        full=inputs['full'];heads=inputs['heads'];summary=inputs['summary']
        assert heads['native_calls']==190 and heads['reused_native_calls']==2 and heads['evaluations_reconstructed']==192
        assert heads['inputs_unchanged'] and full['inputs_unchanged'] and full['native_quality_qualified']
        assert full['candidate_sha256']==plan['full_candidate_sha256']
        assert full['original_sha256']==plan['baseline_sha256'] and full['environment_reference_sha256']==plan['environment_sha256']
        assert set(heads['methods'])=={NAMES[x]for x in range(1,7)}
        maps={7:{w['ordinal']:w for w in full['worlds']}}
        for mask in range(1,7):
            maps[mask]={w['ordinal']:w for w in heads['methods'][NAMES[mask]]['worlds']}
        assert all(set(m)==set(range(64)) and len(m)==64 for m in maps.values())
        assert len({w['public_sha256']for w in maps[7].values()})==64
        ds={k:dividend(k)for k in range(1,8)}
        ps={p:shapley(p)for p in PLAYERS}
        assert add({},sum_maps(ds.values()))=={7:F(1)}
        assert sum_maps(ps.values())=={7:F(1)}
        for p in PLAYERS:
            via={}
            for mask in range(1,8):
                if mask&p:
                    add(via,ds[mask],F(1,mask.bit_count()))
            assert via==ps[p]
        coefficients={**{'dividend_'+str(m):c for m,c in ds.items()},
                      **{'shapley_'+PLAYERS[p]:c for p,c in ps.items()}}
        worlds=[];means={k:[F(),F()]for k in range(8)}
        for i in range(64):
            base=maps[7][i];q=base['native_quality'];values={0:(F(),F())}
            for mask in range(1,8):
                w=maps[mask][i];nq=w['native_quality']if mask==7 else w['native']
                assert nq['public_sha256']==q['public_sha256']==base['public_sha256']
                assert nq['environment_graph_sha256']==q['environment_graph_sha256']
                assert nq['environment_reference_sha256']==plan['environment_sha256']
                assert w['states']==base['states']==nq['states_enumerated']
                values[mask]=band(w['independent_root_gain'])
                for j in (0,1):means[mask][j]+=values[mask][j]/64
            worlds.append({'ordinal':i,'public_sha256':base['public_sha256'],'states':base['states'],
                           'coalition_gains':{NAMES[k]:record(v)for k,v in values.items()},
                           'attributions':{n:record(evaluate(c,values))for n,c in coefficients.items()}})
        result.update(status='PASS_EXACT_FIXED_COALITION_AGGREGATION',worlds=worlds,
            coefficient_maps={n:{str(k):str(v)for k,v in c.items()}for n,c in coefficients.items()},
            mean_coalition_gains={NAMES[k]:record(tuple(v))for k,v in means.items()},
            mean_attributions={n:record(evaluate(c,means))for n,c in coefficients.items()},
            attribution_world_sign_counts={n:{s:sum(w['attributions'][n]['sign']==s for w in worlds)
                for s in ['positive','negative','exact_zero','unresolved']}for n in coefficients},
            exact_efficiency_coefficient_identity=True,exact_dividend_coefficient_identity=True,
            preserved_all_state_summary={n:summary['methods'][n]for n in heads['methods']},
            full_all_state_summary={k:full[k]for k in ['native_negative_states','native_unresolved_states','independent_negative_states','independent_unresolved_states','native_all_state_accepted']},
            scope='fixed TRAIN64 linear root game; attribution is not all-state safety, clipped NDU, or generalization')
    except BaseException as e:
        result.update(status='FAIL',error=repr(e),traceback=traceback.format_exc())
    finally:
        result['input_and_source_bytes_unchanged']=all(Path(p).read_bytes()==b for p,b in originals.items())
        if not result['input_and_source_bytes_unchanged']:result['status']='FAIL_INPUT_CHANGED'
        result['wall_seconds']=time.perf_counter()-start;result['cpu_seconds']=time.process_time()-cpu
        b=rawjson(result);assert len(b)<=2*1024**2
        with (HERE/'RESULT.json').open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
        print(json.dumps({'status':result['status'],'sha256':sha(b),'bytes':len(b),'wall_seconds':result['wall_seconds'],
            'mean_attributions':result.get('mean_attributions'),'error':result.get('error')},sort_keys=True))
    return 0 if result['status'].startswith('PASS')else 1

def sum_maps(maps):
    result={}
    for m in maps:add(result,m)
    return result

if __name__=='__main__':
    raise SystemExit(main())
