"""Full pinned Actor and all 128 old TRAIN PMFs for two frozen Belief edits.

Rejected proposals remain rejected. This routine measures their complete
behavior without selecting another epoch, changing a weight, or reading test
worlds. Every arm computes its own full predictions; original-baseline states
are checked for every arm, and newly reached states are actually evaluated.
"""
import argparse
from collections import Counter,defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import sys
import time
import zipfile

import numpy as np

sys.dont_write_bytecode=True


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def need(ok,reason):
    if not ok:raise ValueError(reason)


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    value=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def wire(value):
    return {k:{'exact':str(v),'display':float(v)} for k,v in value.items()}


def save(path,value,compressed=False):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    if compressed:raw=gzip.compress(raw,mtime=0)
    with path.open('xb') as file:file.write(raw)
    return pin(raw)


def prediction(y):
    values={k:([float(v) for v in y[k]] if isinstance(y[k],list) else float(y[k]))
            for k in ('q','belief','mass','bank','logit')}
    need(all(np.isfinite(v) for k,x in values.items() for v in (x if isinstance(x,list) else [x])), 'FINITE_PREDICTION')
    return values


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','parent','comparison','structural_pmf','train_root','source_root','shared_tools','out'):
        parser.add_argument('--'+name.replace('_','-'),type=Path,required=True)
    parser.add_argument('--comparison-sha256',required=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    start,cpu=time.monotonic(),time.process_time()
    comparison_raw=(args.comparison/'RESULT.public.json').read_bytes()
    need(hashlib.sha256(comparison_raw).hexdigest()==args.comparison_sha256,'FROZEN_COMPARISON_RESULT')
    comparison=json.loads(comparison_raw)
    definition_raw=(args.comparison/'OBJECTIVE_DEFINITION.private.json').read_bytes()
    need(pin(definition_raw)==comparison['objective_definition'],'OBJECTIVE_DEFINITION_PIN')
    definition=json.loads(definition_raw)
    desired=dict(zip(definition['ordered_feature_refs'],definition['desired_actions']))
    targets=set(definition['target_feature_refs'])
    sys.path.insert(0,str(args.shared_tools))
    verify=module('belief49_complete_distribution',args.shared_tools/'verify_actor_and_pmf.py')
    bank,_,archive_pin=verify.m.load(args.archive)
    with zipfile.ZipFile(io.BytesIO(args.archive.read_bytes())) as z:
        names=[n for n in z.namelist() if n.endswith('reference/ORIGINAL_INPUT_INDEX.private.json')]
        need(len(names)==1,'ORIGINAL_INDEX')
        index=json.loads(z.read(names[0]))
    parent_raw=args.parent.read_bytes()
    need(pin(parent_raw)==comparison['input_pins']['parent'],'PARENT_PIN')
    parent=json.loads(gzip.decompress(parent_raw))
    old=parent['network']['w2'][3]+[parent['network']['b2'][3]]
    artifacts={'E6':parent}
    artifact_pins={'E6':pin(parent_raw)}
    endpoint_budgets={}
    for name,record in comparison['methods'].items():
        raw=(args.comparison/record['candidate_file']).read_bytes()
        need(pin(raw)==record['candidate_checkpoint'],'FROZEN_ENDPOINT_'+name)
        decoded=gzip.decompress(raw)
        need(hashlib.sha256(decoded).hexdigest()==record['candidate_canonical_json_sha256'],'CANONICAL_ENDPOINT_'+name)
        candidate=json.loads(decoded)
        need(set(candidate)==set(parent),'CHECKPOINT_KEYS')
        for key in parent:
            if key!='network':need(candidate[key]==parent[key],'UNCHANGED_CHECKPOINT_'+key)
        need(set(candidate['network'])==set(parent['network']),'NETWORK_KEYS')
        for key in parent['network']:
            if key not in ('w2','b2'):need(candidate['network'][key]==parent['network'][key],'UNCHANGED_NETWORK_'+key)
        need(candidate['network']['w2'][:3]==parent['network']['w2'][:3] and candidate['network']['b2'][:3]==parent['network']['b2'][:3], 'CONTINUATION_FIXED')
        new=candidate['network']['w2'][3]+[candidate['network']['b2'][3]]
        need(len(old)==len(new)==49,'ONLY49')
        norm2=sum(((F(float(a))-F(float(b)))**2 for a,b in zip(new,old)),F())
        need(str(norm2)==record['stored_delta_norm_squared_exact'],'EXACT_STORED_NORM_REPLAY')
        artifacts[name]=candidate
        artifact_pins[name]=pin(raw)
        endpoint_budgets[name]={'stored_L2_squared_exact':str(norm2),'within_L2_one':norm2<=1,
                                'proposal_post_gate_passed':record['post_gate_passed']}
    raw=args.structural_pmf.read_bytes()
    need(pin(raw)=={'bytes':34792,'sha256':'9dda64323e2fb0e6cbd40555aa15c52e777dc84e581c0ea153939ab2d43a4b04'},'OLD_STRUCTURAL_PMF_PIN')
    structural={row['world']:row for row in json.loads(gzip.decompress(raw))}
    loader_path=args.source_root/'actor_loader.py'
    graph_path=args.source_root/'reference/source_graph.py'
    need(pin(loader_path.read_bytes())=={'bytes':5197,'sha256':'cf63b42e25752d5d23bd11b76bb8edae6704aa0999a99d161c05918c04bc35bc'},'ACTOR_LOADER_PIN')
    need(pin(graph_path.read_bytes())=={'bytes':9924,'sha256':'029b68cf4d50e3ed54f8d3512c74eb23d124eeba90a643e1f8ecc9dbcb2fbde3'},'GRAPH_PARSER_PIN')
    loader=module('belief49_full_actor_loader',loader_path)
    source_raw={k:(args.source_root/'reference'/k).read_bytes() for k in loader.PINS}
    counts=Counter()
    Policy,legal,argmax,source_receipt=loader.load(np,source_raw,counts)
    graphmod=module('belief49_full_graph',graph_path)
    actors={name:Policy(obj) for name,obj in artifacts.items()}
    method_names=list(actors)
    pooled={name:defaultdict(F) for name in method_names}
    failures={name:{'target':[],'protection':[]} for name in method_names if name!='E6'}
    changes={name:[] for name in method_names if name!='E6'}
    saved_pmfs=[]
    saved_predictions=[]
    input_pins={}
    timings={name:{'Actor_CPU_seconds':0.,'Actor_wall_seconds':0.,'PMF_CPU_seconds':0.,'PMF_wall_seconds':0.} for name in method_names}
    byworld=defaultdict(list)
    for key in sorted(bank):byworld[key.split(':')[0]].append((int(key.split(':')[2]),key))
    protocol={
        'schema':'hepta.wsp.belief49-full-Actor-TRAIN-protocol.v1','source':pin(Path(__file__).read_bytes()),
        'frozen_comparison':pin(comparison_raw),'checkpoint_pins':artifact_pins,'source_receipt':source_receipt,
        'worlds':128,'worlds_source':'the same pinned historical TRAIN worlds only','arms':method_names,
        'full_actor_contract':'all original parent-reached states evaluated once for every arm; each arm additionally evaluates every newly reached state once',
        'cache_scope':'actual complete predictions of same arm and same state only; no synthetic logits or cross-arm prediction reuse',
        'counterfactual_output_gate':'q[0:4], mass and bank compared byte-for-byte with actual parent whenever both available',
        'all_PMFs':'exact rational law normalization and complete future fee/call propagation',
        'rejected_proposals_remain_rejected':True,'model_selection':False,'heldout_reads':0,'new_worlds':0,
        'complete_Actor_call_cap':40000,
    }
    protocol_pin=save(args.out/'PROTOCOL.public.json',protocol)
    for number in range(128):
        world=f'{number:04d}'
        wp,npz=args.train_root/'worlds'/f'{world}.json.gz',args.train_root/'worlds'/f'{world}.npz'
        wr,nr=wp.read_bytes(),npz.read_bytes()
        for path,data,suffix in ((wp,wr,f'phases/train/worlds/{world}.json.gz'),(npz,nr,f'phases/train/worlds/{world}.npz')):
            need(pin(data)==index['train_members'][suffix],'TRAIN_WORLD_PIN')
            input_pins[str(path)]=pin(data)
        obj=graphmod.strict_json(gzip.decompress(wr))
        actions=graphmod.read_actions(nr,len(obj['states']),counts)
        graph=graphmod.parse_world(obj,actions,counts)
        cache={name:{} for name in method_names}

        def call(name,i):
            if i in cache[name]:return cache[name][i]
            state,mask=obj['states'][i],obj['masks'][i]
            need(list(legal(obj['public'],state))==mask,'LEGAL_MASK')
            begin_cpu,begin_wall=time.process_time(),time.monotonic()
            y=prediction(actors[name].predict(obj['public'],state))
            timings[name]['Actor_CPU_seconds']+=time.process_time()-begin_cpu
            timings[name]['Actor_wall_seconds']+=time.monotonic()-begin_wall
            counts['complete_Actor_calls']+=1
            counts[name+'_Actor_calls']+=1
            need(counts['complete_Actor_calls']<=protocol['complete_Actor_call_cap'],'FULL_ACTOR_CAP')
            action=argmax(y,mask)
            need(mask[action],'ACTUAL_ACTION_LEGAL')
            cache[name][i]=(y,action)
            saved_predictions.append({'world':world,'state':i,'arm':name,'prediction':y,'action':action})
            return y,action

        for i,key in byworld[world]:
            yp,ap=call('E6',i)
            need(ap==actions[i]==bank[key]['original'],'ORIGINAL_ACTION_REPLAY')
            need(tuple(F(float(v)) for v in yp['q'])==bank[key]['scores'],'ORIGINAL_SCORES_REPLAY')
            for name in method_names[1:]:
                yc,ac=call(name,i)
                for field in ('mass','bank'):
                    need(struct.pack('<'+'d'*len(yp[field]),*yp[field])==struct.pack('<'+'d'*len(yc[field]),*yc[field]),'PROTECTED_PHYSICAL_WORDS')
                need(struct.pack('<4d',*yp['q'][:4])==struct.pack('<4d',*yc['q'][:4]),'PROTECTED_CONTINUATION_WORDS')
                counts['protected_full_prediction_checks']+=1
                if ac!=ap:changes[name].append({'feature_ref':key,'parent':ap,'candidate':ac,'desired':desired[key]})
                if ac!=desired[key]:failures[name]['target' if key in targets else 'protection'].append(key)
        world_results={}
        for name in method_names:
            begin_cpu,begin_wall=time.process_time(),time.monotonic()
            levels=[defaultdict(F) for _ in range(graph['n'])]
            levels[0][F()]=F(1)
            pmf=defaultdict(F)
            reached=set()
            for i,fees in enumerate(levels):
                if not sum(fees.values(),F()):continue
                y,action=call(name,i)
                reached.add(i)
                for fee,mass in fees.items():
                    if not mass:continue
                    tick=graph['ticks'][i]
                    if action==0:pmf[-fee,tick+1]+=mass
                    elif action in (4,5):
                        p=graph['posterior'][i]
                        correct=p if action==5 else 1-p
                        pmf[1-fee,tick+1]+=mass*correct
                        pmf[-1-fee,tick+1]+=mass*(1-correct)
                    else:
                        for probability,child,cost in graph['edges'][i][action]:
                            if probability:levels[child][fee+cost]+=mass*probability
                    counts['positive_state_fee_visits']+=1
            pmf={key:mass for key,mass in pmf.items() if mass}
            need(sum(pmf.values(),F())==1,'COMPLETE_PMF_MASS')
            if name=='E6':
                expected={(F(x['reward']),x['calls']):F(x['mass']) for x in structural[world]['arms']['E6']['pmf']}
                need(pmf==expected,'EXACT_BASELINE_PMF_REPLAY')
                need(reached=={i for i,_ in byworld[world]},'BASELINE_SUPPORT_REPLAY')
            counts['complete_world_PMFs']+=1
            counts[name+'_PMFs']+=1
            for key,mass in pmf.items():pooled[name][key]+=mass/128
            world_results[name]={'pmf':verify.encode(pmf),'reached_states':len(reached),
                                 'newly_reached_outside_parent':len(reached-{i for i,_ in byworld[world]})}
            timings[name]['PMF_CPU_seconds']+=time.process_time()-begin_cpu
            timings[name]['PMF_wall_seconds']+=time.monotonic()-begin_wall
        saved_pmfs.append({'world':world,'arms':world_results})
    for path,identity in input_pins.items():need(pin(Path(path).read_bytes())==identity,'TRAIN_INPUT_UNCHANGED')
    metrics={name:verify.metrics(pmf) for name,pmf in pooled.items()}
    results={}
    for name in method_names:
        value=metrics[name]
        base=metrics['E6']
        improvement={'mean':value['mean']-base['mean'],'risk_reduction':base['risk']-value['risk'],
                     'calls_reduction':base['calls']-value['calls'],'J':value['J']-base['J']}
        results[name]={'metrics':wire(value),'improvement_vs_E6':wire(improvement)}
        if name!='E6':
            results[name].update(endpoint_budget=endpoint_budgets[name],target_action_failures=len(failures[name]['target']),
                                 protection_action_failures=len(failures[name]['protection']),original_support_action_changes=len(changes[name]))
            need(len(failures[name]['target'])==comparison['methods'][name]['target_action_failures'],'CACHED_VS_ACTUAL_TARGET_ACTIONS')
            need(len(failures[name]['protection'])==comparison['methods'][name]['protected_action_failures'],'CACHED_VS_ACTUAL_PROTECTION_ACTIONS')
    raw_pins={
        'TRAIN_PMFS.private.json.gz':save(args.out/'TRAIN_PMFS.private.json.gz',saved_pmfs,True),
        'FULL_PREDICTIONS.private.json.gz':save(args.out/'FULL_PREDICTIONS.private.json.gz',saved_predictions,True),
        'ACTION_CHANGES.private.json':save(args.out/'ACTION_CHANGES.private.json',{'changes':changes,'failures':failures}),
        'INPUT_IDENTITIES.private.json':save(args.out/'INPUT_IDENTITIES.private.json',input_pins),
    }
    result={'schema':'hepta.wsp.belief49-full-Actor-TRAIN-result.v1','completed':True,'protocol':protocol_pin,
            'frozen_comparison':pin(comparison_raw),'source':pin(Path(__file__).read_bytes()),'checkpoint_pins':artifact_pins,
            'counts':dict(counts),'arms':results,'timings':timings,
            'timing_scope':'Actor times are subsets of total; PMF timing includes any newly reached full Actor calls; never add overlapping components',
            'all128_baseline_PMFS_exactly_replayed':True,'cached_vs_complete_Actor_gate_counts_equal':True,
            'original_support_protected_physical_words_equal':True,'raw_evidence':raw_pins,
            'rejected_endpoints_unchanged':True,'heldout_reads':0,'new_worlds':0,'new_training_steps':0,
            'production_adoption':False,'quality_scope':'historical TRAIN model-law diagnostic only; failed proposal gates are not overridden',
            'internal_CPU_seconds':time.process_time()-cpu,'internal_wall_seconds':time.monotonic()-start}
    result_pin=save(args.out/'RESULT.public.json',result)
    print(json.dumps({'completed':True,'result':result_pin,'counts':dict(counts),
                      'improvements':{name:{k:v['display'] for k,v in value['improvement_vs_E6'].items()} for name,value in results.items()},
                      'CPU_seconds':result['internal_CPU_seconds']},sort_keys=True),flush=True)


if __name__=='__main__':main()
