#!/usr/bin/env python3
"""Read-only portable verifier for the fixed T6 static-math evidence.

Only --output is written. The verified original AD helper is normally imported;
its historical path constants are neither changed nor used to find input data.
Every global proof leaf is evaluated again; the adaptive search is not rerun.
Standard-library Python 3.10+ on POSIX is required for bounded execution.
"""
import argparse
from collections import Counter
from decimal import Decimal as D
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import signal
import sys
import time

sys.dont_write_bytecode=True
SEEDS=(275001,275005,275024)
S=1<<32
B=3865470566
BOUND=F(B,S)
TAU=F(1,10**12)
EXPECTED={
    'source_lock':'79094f62bc11e67bf3a850e6b1320bdd0a0e8508c6d87253caf3100fb2894010',
    'helper':'5370e2060e6a1b40457537d53f4cc748d38bee56f0240a15a65883a4daa1187f',
    'local':'b6da0ba4255858ee4bb416382714c520a867ecdb2e01f26c729ca7e543f8cef3',
    'global':'7a48c4aa8ca35b8b916c9c90b8f60b26ba19a06882d5a7dd7580c751a2f0fc6c',
}
LIMITS={'interval_or_point_evaluations':1200,'saved_world_evaluations':14400,
        'cpu_seconds':180,'wall_seconds':300,
        'internal_cpu_stop_seconds':170,'internal_wall_stop_seconds':280}
START_CPU=time.process_time()
START_WALL=time.monotonic()
COUNTS=Counter()


class Rejected(Exception):
    def __init__(self,code,message):
        super().__init__(message)
        self.code=code


def check(condition,code,message):
    COUNTS['assertions']+=1
    if not condition:raise Rejected(code,message)


def sha_bytes(data):return hashlib.sha256(data).hexdigest()
def sha_file(path):return sha_bytes(Path(path).read_bytes())


def elapsed():
    return time.process_time()-START_CPU,time.monotonic()-START_WALL


def check_time():
    cpu,wall=elapsed()
    check(cpu<LIMITS['internal_cpu_stop_seconds'] and wall<LIMITS['internal_wall_stop_seconds'],
          'budget','Internal time reserve reached; no additional mathematical evaluation allowed')


def reject_nonfinite_constant(value):
    raise Rejected('json','Nonfinite JSON constant: '+value)


def read_document(path):
    path=Path(path).resolve()
    stored=path.read_bytes()
    compressed=path.suffix.lower()=='.gz'
    if compressed:
        with gzip.open(path,'rb') as handle:decoded=handle.read(16*1024**2+1)
    else:decoded=stored
    check(len(decoded)<=16*1024**2,'input_size','Decoded JSON exceeds fixed 16 MiB input limit')
    result=json.loads(decoded,parse_constant=reject_nonfinite_constant)
    return result,{'path':str(path),'compressed':compressed,'stored_bytes':len(stored),
                   'decoded_bytes':len(decoded),'stored_sha256':sha_bytes(stored),
                   'decoded_sha256':sha_bytes(decoded)}


def parsed_interval(values,where):
    check(isinstance(values,list) and len(values)==2,'interval_format',where+' must have two endpoints')
    lo,hi=(D(value) for value in values)
    check(lo.is_finite() and hi.is_finite() and lo<=hi,'interval_format',where+' is not a finite ordered interval')
    return lo,hi


def encoded(values):return [str(value) for value in values]


def encloses(saved,fresh,where):
    a,b=parsed_interval(saved,where)
    check(a<=fresh[0]<=fresh[1]<=b,'numeric_enclosure',where+' does not enclose recomputed interval')
    COUNTS['recomputed_enclosures_checked']+=1


def historical_identity(mapping,filename):
    # Historical absolute path strings are provenance labels, never opened.
    found=[value for key,value in mapping.items() if Path(key).name==filename]
    check(len(found)==1,'input_binding','Expected one recorded identity for '+filename)
    return found[0]


def exact_cover(leaves,left,right,where):
    check(bool(leaves),'coverage',where+' has no leaves')
    cursor=left
    for row in sorted(leaves,key=lambda x:F(x['left'])):
        a,b=F(row['left']),F(row['right'])
        check(a==cursor and b>a,'coverage',where+' has a gap, overlap, or reversed leaf')
        cursor=b
    check(cursor==right,'coverage',where+' does not reach its exact right boundary')


def preflight(args,local,global_result,inputs):
    repo=args.repo.resolve()
    source=repo/'research/cell_system_review_20261227/t6'
    lock_path=source/'SOURCE_LOCK.json'
    check(sha_file(lock_path)==EXPECTED['source_lock'],'source_lock','Pinned T6 source lock mismatch')
    lock=json.loads(lock_path.read_text())
    check(len(lock['files'])==24,'source_lock','Expected all 24 frozen T6 source entries')
    source_hashes={}
    for name,expected in lock['files'].items():
        path=(source/name).resolve()
        check(path.is_relative_to(repo),'source_lock','Source-lock path leaves the supplied repository')
        check(path.is_file(),'source_lock','Missing frozen file: '+name)
        check(path.stat().st_size==lock['file_bytes'][name],'source_lock','Frozen source size mismatch: '+name)
        actual=sha_file(path)
        check(actual==expected,'source_lock','Frozen source hash mismatch: '+name)
        source_hashes[str(path)]=actual
    helper=args.ad_helper.resolve()
    check(sha_file(helper)==EXPECTED['helper'],'helper_hash','Original independent AD module identity mismatch')
    check(local['checker_sha256']==EXPECTED['helper'],'input_binding','Local result references another AD module')
    check(local['source_lock_sha256']==EXPECTED['source_lock'],'input_binding','Local result references another T6 lock')
    check(local['status']=='passed' and global_result['status']=='proved','result_status','Expected completed original static results')
    lid=local['source_identity'];gid=global_result['source_identities']
    for name in ['SOURCE_LOCK.json','REGRESSION_INPUTS.json']:
        actual=sha_file(source/name)
        check(historical_identity(lid,name)==actual and historical_identity(gid,name)==actual,
              'input_binding','Recorded input hash mismatch: '+name)
    check(historical_identity(lid,'PROTOCOL.json')==sha_file(source/'PROTOCOL.json'),
          'input_binding','Recorded protocol identity differs from the supplied repository')
    check(historical_identity(gid,'hepta-cell-222d-t6-stationarity-review.py')==EXPECTED['helper'],
          'input_binding','Global result references another original AD module')
    check(historical_identity(gid,'hepta-cell-222d-t6-stationarity-review.json')==inputs['local']['decoded_sha256'],
          'input_binding','Global result is not bound to the supplied decoded local result')
    protocol=json.loads((source/'PROTOCOL.json').read_text())
    check(protocol['horizon']==10 and protocol['parameter_bound_q32']==B and protocol['training_worlds']==12,
          'protocol','Frozen finite-model constants differ')
    regression=json.loads((source/'REGRESSION_INPUTS.json').read_text())
    old=local['old_endpoint_diagnostics'];results=global_result['results']
    check([x['seed'] for x in old]==list(SEEDS) and [x['seed'] for x in results]==list(SEEDS),
          'families','Exactly the three saved old families are required')
    nodes=global_result['all_interval_evaluations']
    check(len(nodes)==2175,'structure','Original global node count differs')
    check([x['id'] for x in nodes]==list(range(2175)),'structure','Global node IDs are incomplete or reordered')
    node_map={x['id']:x for x in nodes}
    for row in nodes:
        check(row['seed'] in SEEDS,'structure','Unexpected family in saved node')
        check(-BOUND<=F(row['left'])<F(row['right'])<=BOUND,'structure','Saved node leaves exact feasible domain')
        for key in ['utility','first_derivative','second_derivative']:parsed_interval(row[key],f"node {row['id']} {key}")
    leaf_count=0
    for prior,result in zip(old,results):
        seed=prior['seed'];leaves=result['hessian_leaves']
        check(result['saved_q32']==prior['q32'] and isinstance(prior['q32'],int) and -B<prior['q32']<B,
              'endpoint','Saved old endpoint binding differs')
        check(F(prior['parameter'])==F(prior['q32'],S),'endpoint','Saved scalar is not the Q32 endpoint')
        check(result['global_strict_concavity_proved'] and result['unique_global_continuous_maximum_proved'],
              'result_status','Missing original continuous global conclusion')
        check(result['proof_route']=='strict_concavity_and_local_root','result_status','Unsupported proof route')
        check(not result['hessian_unresolved'] and not result['derivative_unresolved']
              and not result['positive_curvature_witnesses'] and not result['opposite_derivative_witnesses'],
              'structure','Original proof contains unresolved regions or contrary witnesses')
        for leaf in leaves:
            check(leaf['seed']==seed and leaf==node_map.get(leaf['id']),'structure','Global leaf and saved node differ')
            check(parsed_interval(leaf['second_derivative'],'leaf Hessian')[1]<0,
                  'negative_curvature','A claimed final proof leaf does not have strictly negative Hessian upper bound')
        exact_cover(leaves,-BOUND,BOUND,'global family '+str(seed))
        expected_hull=[str(min(D(x['second_derivative'][0]) for x in leaves)),
                       str(max(D(x['second_derivative'][1]) for x in leaves))]
        check(result['global_second_derivative_hull']==expected_hull,'structure','Saved global Hessian hull differs from its leaves')
        leaf_count+=len(leaves)
        local_proof=prior['local_certificate'];local_cover=prior['local_cover']
        a,b=map(F,local_proof['domain']);t=F(prior['q32'],S)
        check([str(a),str(b)]==result['local_root_domain'] and a==t-F(1,32) and b==t+F(1,32),
              'local_root','Original local root domain differs')
        check(len(local_cover)==16,'local_root','Original local curvature cover must have sixteen cells')
        exact_cover(local_cover,a,b,'local family '+str(seed))
        check(all(parsed_interval(x['second_derivative'],'local Hessian')[1]<0 for x in local_cover),
              'negative_curvature','A local Hessian upper bound is not strictly negative')
        check(parsed_interval(local_proof['left_derivative'],'left derivative')[0]>0
              and parsed_interval(local_proof['right_derivative'],'right derivative')[1]<0,
              'local_root','Original local derivative bracket does not have strict signs')
        refine=prior['derived_interval_refinement']
        check(result['global_continuous_maximum_gap']==refine['local_maximum_utility_gap'],
              'gap','Global gap does not match the bound to the same local root')
        check(F(refine['local_maximum_utility_gap'][1])<TAU,'gap','Saved global gap is not below the exact floor')
        check(len(regression['worlds'][str(seed)])==12,'families','Expected twelve saved worlds per family')
    check(leaf_count==1089,'structure','Expected 1089 final leaves')
    check(global_result['evaluation_cost']['interval_evaluations']==2175
          and global_result['evaluation_cost']['saved_world_evaluations']==26100,
          'original_cost','Original search accounting differs')
    # Structural tests above reject damaged proof claims before numerical work.
    # These byte pins additionally preserve the identity of the original record.
    check(inputs['local']['decoded_sha256']==EXPECTED['local'],'result_identity','Original decoded local-result identity mismatch')
    check(inputs['global']['decoded_sha256']==EXPECTED['global'],'result_identity','Original decoded global-result identity mismatch')
    return {'source':source,'source_hashes':source_hashes,'lock_path':lock_path,
            'regression':regression,'old':old,'results':results,'leaf_count':leaf_count}


def load_verified_helper(path):
    check(sha_file(path)==EXPECTED['helper'],'helper_hash','AD module changed before import')
    spec=importlib.util.spec_from_file_location('retained_t6_independent_ad',path)
    check(spec is not None and spec.loader is not None,'helper_import','Cannot load the supplied AD module')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    check(module.S==S and module.B==B and module.LO.prec==80 and module.HI.prec==80,
          'helper_contract','Original AD arithmetic contract differs')
    return module


class StaticModel:
    def __init__(self,ad):
        self.ad=ad
        self.registry=ad.KnownPolynomial()
        self.cache={}
        self.world_evaluations=0

    def register(self,seed,worlds):self.registry.register('portable',seed,worlds)

    def evaluate(self,seed,left,right=None):
        a=self.ad;left=F(left);right=left if right is None else F(right)
        check(-BOUND<=left<=right<=BOUND,'evaluation_domain','Verification interval leaves the fixed model domain')
        key=(seed,left,right)
        if key in self.cache:
            COUNTS['evaluation_cache_hits']+=1
            return self.cache[key]
        check_time()
        check(len(self.cache)<LIMITS['interval_or_point_evaluations'],'budget','Static evaluation count exhausted')
        interval=(a.rational(left)[0],a.rational(right)[1])
        probabilities=[(a.divide(a.sub(a.ONE,interval),2),a.point('-0.5'),a.ZERO),
                       (a.divide(a.add(a.ONE,interval),2),a.point('0.5'),a.ZERO)]
        values_by_world=[]
        for world in self.registry.worlds[('portable',seed)]:
            rewards=[];branches=[]
            for state in range(2):
                reward=(a.ZERO,a.ZERO,a.ZERO);branch=[]
                for action in range(2):
                    reward=a.dadd(reward,a.dmul(probabilities[action],world['r'][state][action]))
                    for next_state in range(2):
                        branch.append((next_state,a.dmul(probabilities[action],world['p'][state][action][next_state])))
                rewards.append(reward);branches.append(branch)
            values=world['terminal']
            for _ in range(10):
                following=[]
                for state in range(2):
                    z=(a.ZERO,a.ZERO,a.ZERO)
                    for next_state,weight in branches[state]:z=a.dadd(z,a.dmul(weight,values[next_state]))
                    following.append(a.dadd(rewards[state],a.dadd(a.dmul(world['beta'],z),a.dmul(world['gamma'],a.dmul(z,z)))))
                values=following
            result=(a.ZERO,a.ZERO,a.ZERO)
            for state in range(2):result=a.dadd(result,a.dmul(world['initial'][state],values[state]))
            values_by_world.append(result)
        result=tuple(a.divide(a.total(row[j] for row in values_by_world),len(values_by_world)) for j in range(3))
        check(all(x.is_finite() for pair in result for x in pair),'nonfinite','Recomputed enclosure contains a nonfinite endpoint')
        self.cache[key]=result
        self.world_evaluations+=len(values_by_world)
        check(self.world_evaluations<=LIMITS['saved_world_evaluations'],'budget','Saved-world evaluation count exhausted')
        if len(self.cache)%128==0:
            cpu,wall=elapsed()
            print(json.dumps({'progress_evaluations':len(self.cache),'cpu_seconds':cpu,'wall_seconds':wall}),flush=True)
        return result


def derive_bounds(ad,residual,hessian):
    g0,g1=residual;lower,upper=hessian
    check(0<g0<=g1 and lower<=upper<0,'bound_derivation','Strict residual and negative Hessian are required')
    mu=upper.copy_negate();lipschitz=lower.copy_negate()
    distance=(ad.LO.divide(g0,lipschitz),ad.HI.divide(g1,mu))
    gap=(ad.LO.divide(ad.LO.multiply(g0,g0),ad.HI.multiply(D(2),lipschitz)),
         ad.HI.divide(ad.HI.multiply(g1,g1),ad.LO.multiply(D(2),mu)))
    return mu,lipschitz,distance,gap


def verify_endpoint(ad,model,prior):
    seed=prior['seed'];t=F(prior['q32'],S)
    point=model.evaluate(seed,t)
    for key,fresh in zip(['value','first_derivative','second_derivative_at_endpoint'],point):
        encloses(prior[key],fresh,f'{seed} endpoint {key}')
    check(point[1][0]>0 or point[1][1]<0,'residual','Recomputed old derivative is not strictly nonzero')
    residual=ad.absolute(point[1]);encloses(prior['tied_KKT_residual'],residual,f'{seed} residual')
    proof=prior['local_certificate'];left,right=map(F,proof['domain'])
    local_hessians=[]
    for index,row in enumerate(prior['local_cover']):
        fresh=model.evaluate(seed,F(row['left']),F(row['right']))[2]
        encloses(row['second_derivative'],fresh,f'{seed} local Hessian {index}')
        check(fresh[1]<0,'negative_curvature','Recomputed local curvature is not strictly negative')
        local_hessians.append(fresh)
    local_hull=(min(x[0] for x in local_hessians),max(x[1] for x in local_hessians))
    encloses(proof['second_derivative_hull'],local_hull,f'{seed} local Hessian hull')
    left_g=model.evaluate(seed,left)[1];right_g=model.evaluate(seed,right)[1]
    encloses(proof['left_derivative'],left_g,f'{seed} left root-bracket derivative')
    encloses(proof['right_derivative'],right_g,f'{seed} right root-bracket derivative')
    check(left_g[0]>0 and right_g[1]<0,'local_root','Recomputed derivative bracket does not prove an interior root')
    verified_residual=parsed_interval(prior['tied_KKT_residual'],'saved verified residual')
    verified_local_hessian=parsed_interval(proof['second_derivative_hull'],'saved verified local Hessian')
    mu,lipschitz,distance,gap=derive_bounds(ad,verified_residual,verified_local_hessian)
    check(D(proof['mu_lower'])==mu and D(proof['L_upper'])==lipschitz,'bound_derivation','Original local curvature constants differ')
    encloses(proof['distance_to_unique_local_maximum'],distance,f'{seed} original root distance')
    encloses(proof['local_maximum_utility_gap'],gap,f'{seed} original local gap')
    old_distance=F(proof['distance_to_unique_local_maximum'][1]);scaled=old_distance*S
    radius_q=(scaled.numerator+scaled.denominator-1)//scaled.denominator
    refined=prior['derived_interval_refinement'];radius=F(radius_q,S)
    check(refined['radius_q32']==radius_q,'root_containment','Outward Q32 radius differs from the derived rule')
    check([F(x) for x in refined['domain']]==[t-radius,t+radius] and left<=t-radius<=t+radius<=right,
          'root_containment','Refined interval does not preserve the established local root')
    refined_hessian=model.evaluate(seed,t-radius,t+radius)[2]
    encloses(refined['second_derivative_enclosure'],refined_hessian,f'{seed} refined Hessian')
    check(refined_hessian[1]<0,'negative_curvature','Refined Hessian is not strictly negative')
    mu,lipschitz,distance,gap=derive_bounds(ad,verified_residual,parsed_interval(refined['second_derivative_enclosure'],'verified refined Hessian'))
    check(D(refined['mu_lower'])==mu and D(refined['L_upper'])==lipschitz,'bound_derivation','Refined curvature constants differ')
    encloses(refined['distance_to_same_unique_local_maximum'],distance,f'{seed} refined root distance')
    encloses(refined['local_maximum_utility_gap'],gap,f'{seed} refined global gap')
    check(F(gap[1])<TAU,'gap','Recomputed global gap is not below the exact T6 floor')
    neighbor_records=[]
    check(len(prior['neighbors'])==2,'neighbors','Both one-LSB neighbors are required')
    for direction in [-1,1]:
        matches=[x for x in prior['neighbors'] if x['direction']==direction]
        check(len(matches)==1,'neighbors','Neighbor direction is missing or duplicated')
        saved=matches[0]
        check(saved['target_q32']==prior['q32']+direction and saved['actual_delta_q32']==direction,
              'neighbors','Neighbor Q32 state or actual delta differs')
        gain=ad.sub(model.evaluate(seed,t+F(direction,S))[0],point[0])
        encloses(saved['gain'],gain,f'{seed} one-LSB gain {direction}')
        neighbor_records.append({'direction':direction,'gain':encoded(gain)})
    check(sum(D(x['gain'][0])>0 for x in neighbor_records)==1,'neighbors','Expected one strictly improving one-LSB direction')
    return {'seed':seed,'q32':prior['q32'],'endpoint_value':encoded(point[0]),
            'endpoint_derivative':encoded(point[1]),'tied_KKT_residual':encoded(residual),
            'local_hessian_hull':encoded(local_hull),'local_root_domain':proof['domain'],
            'left_derivative':encoded(left_g),'right_derivative':encoded(right_g),
            'refined_hessian':encoded(refined_hessian),'distance_to_same_root':encoded(distance),
            'global_continuous_maximum_gap':encoded(gap),'one_LSB_neighbors':neighbor_records,
            'exact_stationary_point':False,'one_LSB_local_maximum':False,
            'global_gap_below_exact_floor':True,'unique_Q32_argmax_claimed':False}


def install_limits():
    def time_signal(signum,frame):raise Rejected('budget','Operating-system time limit reached')
    signal.signal(signal.SIGALRM,time_signal)
    signal.setitimer(signal.ITIMER_REAL,LIMITS['wall_seconds'])
    signal.signal(signal.SIGXCPU,time_signal)
    _,hard=resource.getrlimit(resource.RLIMIT_CPU)
    requested=LIMITS['cpu_seconds']
    if hard!=resource.RLIM_INFINITY:requested=min(requested,hard)
    resource.setrlimit(resource.RLIMIT_CPU,(max(1,requested-5),requested))


def parse_args():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,required=True,help='Checkout root containing the frozen T6 research source tree')
    parser.add_argument('--local-result',type=Path,required=True,help='Original local static result, .json or .json.gz')
    parser.add_argument('--global-result',type=Path,required=True,help='Original global static result, .json or .json.gz')
    parser.add_argument('--ad-helper',type=Path,required=True,help='Unmodified retained original second-order AD module')
    parser.add_argument('--output',type=Path,required=True,help='New verification JSON path; existing files are never overwritten')
    return parser.parse_args()


def main():
    args=parse_args()
    if args.output.exists():
        print('Refusing to overwrite existing --output',file=sys.stderr)
        return 2
    if not args.output.parent.is_dir():
        print('--output parent directory must already exist',file=sys.stderr)
        return 2
    install_limits()
    result={'schema':'hepta.t6.portable-static-verification.v1','status':'rejected',
            'scope':'Recompute every final global leaf and the saved old endpoint/root/gap bounds; no new search',
            'limits':LIMITS,'new_worlds_generated':0,'training_updates':0,'native_calls':0,
            'adaptive_search_reexecuted':False,'only_requested_output_written':True,
            'verifier_sha256':sha_file(Path(__file__)),'python':sys.version}
    model=None;exit_code=2
    try:
        local,lmeta=read_document(args.local_result)
        global_result,gmeta=read_document(args.global_result)
        result['inputs']={'repo':str(args.repo.resolve()),'local':lmeta,'global':gmeta,
                          'helper':{'path':str(args.ad_helper.resolve()),'sha256':sha_file(args.ad_helper)}}
        context=preflight(args,local,global_result,result['inputs'])
        result['preflight']='passed'
        ad=load_verified_helper(args.ad_helper.resolve())
        model=StaticModel(ad)
        for seed in SEEDS:model.register(seed,context['regression']['worlds'][str(seed)])
        endpoints=[verify_endpoint(ad,model,prior) for prior in context['old']]
        local_evaluations=len(model.cache)
        leaves_out=[];family_out=[]
        for original,endpoint in zip(context['results'],endpoints):
            seed=original['seed'];hessians=[]
            for row in original['hessian_leaves']:
                fresh=model.evaluate(seed,F(row['left']),F(row['right']))
                for key,interval in zip(['utility','first_derivative','second_derivative'],fresh):
                    encloses(row[key],interval,f"{seed} global leaf {row['id']} {key}")
                check(fresh[2][1]<0,'negative_curvature','A recomputed final global leaf is not strictly negative')
                hessians.append(fresh[2])
                leaves_out.append({'seed':seed,'original_node_id':row['id'],'left':row['left'],'right':row['right'],
                                   'recomputed_second_derivative':encoded(fresh[2])})
            hull=(min(x[0] for x in hessians),max(x[1] for x in hessians))
            encloses(original['global_second_derivative_hull'],hull,f'{seed} recomputed global Hessian hull')
            family_out.append(dict(endpoint,global_hessian_hull=encoded(hull),global_leaf_count=len(hessians),
                                   unique_global_continuous_maximum_proved=True,
                                   all_feasible_tied_Q32_improvements_below_exact_floor=True))
        for path,expected in context['source_hashes'].items():
            check(sha_file(path)==expected,'source_changed','A frozen source changed during verification')
        check(sha_file(context['lock_path'])==EXPECTED['source_lock'],'source_changed','T6 source lock changed during verification')
        check(sha_file(args.ad_helper)==EXPECTED['helper'],'source_changed','Original AD helper changed during verification')
        for key,path in [('local',args.local_result),('global',args.global_result)]:
            check(sha_file(path)==result['inputs'][key]['stored_sha256'],'input_changed','An evidence input changed during verification')
        check(len(leaves_out)==1089,'structure','Not every final global leaf was recomputed')
        result.update(status='passed',frozen_source_files_verified=24,source_lock_sha256=EXPECTED['source_lock'],
                      old_endpoints_and_global_conclusions=family_out,recomputed_global_leaves=leaves_out,
                      original_search_nodes=2175,original_search_nodes_recomputed_as_search=0,
                      final_leaf_count_recomputed=1089,endpoint_local_and_neighbor_evaluations=local_evaluations)
        exit_code=0
    except Exception as error:
        result['error']={'code':error.code if isinstance(error,Rejected) else type(error).__name__,'message':str(error)}
    finally:
        cpu,wall=elapsed()
        result['checks']=dict(COUNTS)
        result['evaluation_cost']={'interval_or_point_evaluations':0 if model is None else len(model.cache),
                                   'saved_world_evaluations':0 if model is None else model.world_evaluations}
        result['diagnostic_cost']={'cpu_seconds':cpu,'wall_seconds':wall,
                                   'included_in_original_T6_budget':False,'included_in_prior_static_budgets':False}
        with args.output.open('x') as handle:json.dump(result,handle,indent=2,sort_keys=True,allow_nan=False)
        signal.setitimer(signal.ITIMER_REAL,0)
    print(json.dumps({'status':result['status'],'error':result.get('error'),
                      'evaluation_cost':result['evaluation_cost'],'diagnostic_cost':result['diagnostic_cost'],
                      'output':str(args.output.resolve())}),flush=True)
    return exit_code


if __name__=='__main__':sys.exit(main())
