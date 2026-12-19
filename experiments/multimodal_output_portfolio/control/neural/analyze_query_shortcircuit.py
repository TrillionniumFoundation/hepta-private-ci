#!/usr/bin/env python3
"""Read-only fixed-trace query suppression; saved budget is never reused."""
import argparse, ctypes, hashlib, json, statistics
from pathlib import Path
ORIGINAL_SHA='4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138'
CAUSAL_SHA='6aadc70c3c6897becf270b8e3a881a2167c4b990dd652a0b2374743851c7f479'
KAPPA=.01/18336

def can_refine_after_query(remaining,reserved_emit,query_cost,min_action_cost):
    values=(remaining,reserved_emit,query_cost,min_action_cost)
    if any(type(v) is not int or not 0<=v<=2**64-1 for v in values): raise ValueError('u64 required')
    if remaining<reserved_emit: return 0
    after_emit=remaining-reserved_emit
    if after_emit<query_cost: return 0
    return int(after_emit-query_cost>=min_action_cost)
def verified_json(path,expected):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected: raise ValueError('input SHA mismatch')
    r=json.loads(raw)
    if not r['complete'] or len(r['runs'])!=6: raise ValueError('complete six-run result required')
    return r
def stats(v):
    return dict(values=v,mean=statistics.mean(v),sd=statistics.stdev(v) if len(v)>1 else 0,
        positive=sum(x>1e-12 for x in v),negative=sum(x< -1e-12 for x in v),zero=sum(abs(x)<=1e-12 for x in v))

def analyze(original,causal,native=None):
    out=dict(schema='query-shortcircuit-trace-counterfactual-v1',kappa=KAPPA,
        input_sha256=dict(original=ORIGINAL_SHA,causal=CAUSAL_SHA),runs=[],paired_groups=[],rows=[],guard_calls=[],
        scope='Fixed-trace conditional accounting, not a new runner or bitwise GPU reproduction. Saved budget is never reused; guarded requests terminate. No measured speedup or global metacontrol claim.')
    checks=dict(requests=0,original_cost_mismatches=0,guard_calls=0,native_calls=0,native_mismatches=0,skipped_queries=0,forced_stop_violations=0,counterfactual_budget_violations=0)
    for experiment,data,methods in [('original',original,('feedback',)),('causal_refit',causal,('old_feedback','privileged_two_stage','causal_two_stage'))]:
        for run in data['runs']:
            B,base,A,C=(run[k] for k in ('budget','base_mac','action_macs','critic_mac'))
            assert (B,base,A,C)==(18336,10368,[2352,2352,2448,4176],1632)
            for split in ('test','ood'):
                fixed=run['evaluation'][split]['fixed']
                for method in methods:
                    entry=run['evaluation'][split][method]; local=[]
                    for i,tr in enumerate(entry['trace']):
                        used=base; saved=0
                        for depth,action in enumerate(tr):
                            left=B-used; args=(left,0,C,min(A)); guard=can_refine_after_query(*args)
                            checks['guard_calls']+=1; native_value=None
                            if native is not None:
                                native_value=int(native(*args)); checks['native_calls']+=1; checks['native_mismatches']+=native_value!=guard
                            out['guard_calls'].append(dict(experiment=experiment,seed=run['seed'],mode=run['mode'],split=split,method=method,example_index=i,depth=2-depth,arguments=list(args),expected=guard,native=native_value))
                            if left<C:
                                assert action==-1 and all(a==-1 for a in tr[depth:]); break
                            used+=C
                            if not guard:
                                bad=action!=-1 or any(a!=-1 for a in tr[depth:]); checks['forced_stop_violations']+=bad
                                if bad: raise ValueError('guard would delete an executed action')
                                saved+=C; checks['skipped_queries']+=1
                            if action<0:
                                assert all(a==-1 for a in tr[depth:]); break
                            if used+A[action]>B: raise ValueError('original trace illegal')
                            used+=A[action]
                        checks['requests']+=1; checks['original_cost_mismatches']+=used!=entry['per_example_macs'][i]
                        counter=used-saved; checks['counterfactual_budget_violations']+=counter>B
                        u=entry['per_example_utility'][i]; net=u-KAPPA*used; new_net=u-KAPPA*counter
                        fixed_net=fixed['per_example_utility'][i]-KAPPA*fixed['per_example_macs'][i]
                        row=dict(experiment=experiment,seed=run['seed'],mode=run['mode'],split=split,method=method,example_index=i,trace=tr,utility=u,original_macs=used,counterfactual_macs=counter,saved_query_macs=saved,original_net=net,counterfactual_net=new_net,conditional_net_gain=KAPPA*saved,original_gap_vs_fixed=net-fixed_net,counterfactual_gap_vs_fixed=new_net-fixed_net)
                        out['rows'].append(row); local.append(row)
                    fields=('original_macs','counterfactual_macs','original_net','counterfactual_net','conditional_net_gain','original_gap_vs_fixed','counterfactual_gap_vs_fixed')
                    summary={k:statistics.mean(r[k] for r in local) for k in fields}
                    out['runs'].append(dict(experiment=experiment,seed=run['seed'],mode=run['mode'],split=split,method=method,requests=len(local),skipped_queries=sum(r['saved_query_macs']//C for r in local),**summary))
    keys=sorted({(r['experiment'],r['mode'],r['split'],r['method']) for r in out['runs']})
    for experiment,mode,split,method in keys:
        rr=sorted([r for r in out['runs'] if (r['experiment'],r['mode'],r['split'],r['method'])==(experiment,mode,split,method)],key=lambda r:r['seed'])
        assert [r['seed'] for r in rr]==[11,23,37]
        out['paired_groups'].append(dict(experiment=experiment,mode=mode,split=split,method=method,seeds=[r['seed'] for r in rr],skipped_queries=[r['skipped_queries'] for r in rr],conditional_net_gain=stats([r['conditional_net_gain'] for r in rr]),original_gap_vs_fixed=stats([r['original_gap_vs_fixed'] for r in rr]),counterfactual_gap_vs_fixed=stats([r['counterfactual_gap_vs_fixed'] for r in rr]),all_seeds_still_weaker_than_fixed=all(r['counterfactual_gap_vs_fixed']<0 for r in rr)))
    out['checks']=checks
    if any(checks[k] for k in ('original_cost_mismatches','native_mismatches','forced_stop_violations','counterfactual_budget_violations')): raise ValueError('replay verification failed')
    return out

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original',type=Path,required=True); parser.add_argument('--causal',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True); parser.add_argument('--library',type=Path); parser.add_argument('--native-sha')
    args=parser.parse_args(); native=None; native_meta=dict(checked=False)
    if bool(args.library)!=bool(args.native_sha): parser.error('--library and --native-sha must be supplied together')
    if args.library:
        digest=hashlib.sha256(args.library.read_bytes()).hexdigest()
        if digest!=args.native_sha: raise ValueError('native SHA mismatch')
        library=ctypes.CDLL(str(args.library.resolve())); native=library.can_refine_after_query
        native.argtypes=[ctypes.c_uint64]*4; native.restype=ctypes.c_uint64
        native_meta=dict(checked=True,sha256=digest,symbol='can_refine_after_query',abi='4xu64->u64')
    result=analyze(verified_json(args.original,ORIGINAL_SHA),verified_json(args.causal,CAUSAL_SHA),native)
    result['native']=native_meta; args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(checks=result['checks'],native=native_meta),indent=2))
