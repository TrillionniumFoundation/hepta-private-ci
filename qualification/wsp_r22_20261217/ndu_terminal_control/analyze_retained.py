"""All-record analysis of the original CB85 experiment; no new evaluation."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
from finite_risk import qualify

ROOT=Path(__file__).resolve().parent


def need(ok,message):
    if not ok:raise ValueError(message)


def sha(value):
    return hashlib.sha256(value).hexdigest()


def rational(value):
    need(type(value) is str and 0<len(value)<=8192,'bounded original exact fraction')
    q=F(value);need(str(q)==value,'canonical fraction');return q


def analyze(original):
    protocol_raw=(ROOT/'PROTOCOL.json').read_bytes();protocol=json.loads(protocol_raw)
    body=(original/'RESULTS.json').read_bytes();aggregate=(original/'ROOT_AGGREGATION.json').read_bytes()
    need(sha(body)==protocol['original_results_sha256'],'original result SHA')
    need(sha(aggregate)==protocol['original_aggregation_sha256'],'original aggregation SHA')
    result,retained=json.loads(body),json.loads(aggregate)
    need(result['status']=='COMPLETE_FIXED_CB85_BELIEF_T6_FOUR_MODE_EVALUATION'
         and result['all_roots_reconstructed_without_DP'] is True
         and result['all_modes_kept_no_selection'] is True,'complete original experiment')
    modes=protocol['modes'];keys={(f'{kind}_{i:02d}',law) for kind in ('iid','ood')
                               for i in range(16) for law in protocol['laws']}
    index={mode:{} for mode in modes}
    need(len(result['records'])==256,'all original records')
    for row in result['records']:
        mode,key=row['mode'],(row['world'],row['law'])
        need(mode in index and key in keys and key not in index[mode],'unique original root')
        index[mode][key]=row['result']
    need(all(set(x)==keys for x in index.values()),'all64 roots per fixed mode')
    need(index['INPUT_ONLY']==index['WEIGHTS_ONLY']==index['PROJECTED_BELIEF'],
         'three projected root result objects are aliases')
    outputs={}
    for mode,records in index.items():
        groups={f'{kind}/{law}':[] for kind in ('iid','ood') for law in protocol['laws']}
        bad_cvar=[];bad_loss=[];bad_es0=[];negative=[];positive=[]
        for (world,law),record in sorted(records.items()):
            delta=rational(record['delta_primary_exact'])
            need(rational(record['candidate_root_exact'])-rational(record['baseline_root_exact'])==delta,
                 'exact original root difference')
            groups[f'{world[:3]}/{law}'].append(delta)
            item={'world':world,'law':law}
            if delta<0:negative.append(item)
            if delta>0:positive.append(item)
            if rational(record['risk_delta']['lower_CVaR_5_percent'])<0:bad_cvar.append(item)
            if rational(record['risk_delta']['negative_probability'])>0:bad_loss.append(item)
            if rational(record['risk_delta']['expected_shortfall_at_zero'])>0:bad_es0.append(item)
        means={k:sum(v,F())/16 for k,v in groups.items()}
        need(all(len(v)==16 for v in groups.values()),'all16 worlds per group')
        expected=retained['modes'][mode]
        need({k:str(v) for k,v in means.items()}==expected['group_mean_delta_exact'],
             'independent exact group sums match original aggregation')
        mean=sum(means.values(),F())/4
        need(str(mean)==expected['mean_delta_exact'],'independent mean matches')
        counts={'negative_root_count':len(negative),'positive_root_count':len(positive),
                'CVaR_decrease_roots':len(bad_cvar),'loss_probability_increase_roots':len(bad_loss),
                'ES0_increase_roots':len(bad_es0)}
        need(all(expected[k]==v for k,v in counts.items()),'all original sign counts')
        outputs[mode]={'group_delta_exact':{k:str(v) for k,v in means.items()},
                       'group_delta_display':{k:float(v) for k,v in means.items()},
                       'overall_delta_exact':str(mean),'counts':counts,
                       'strictly_negative_groups':[k for k,v in means.items() if v<0],
                       'CVaR_obstructing_roots':bad_cvar,'loss_obstructing_roots':bad_loss,
                       'ES0_obstructing_roots_report_only':bad_es0,
                       'uniform_mixture_feasible_under_nonregression':
                           'lambda=0 only' if any(v<0 for v in means.values()) or bad_cvar or bad_loss else 'not excluded by these necessary conditions'}
    primary=outputs['PROJECTED_BELIEF']
    need(len(primary['strictly_negative_groups'])==2 and len(primary['CVaR_obstructing_roots'])==6
         and len(primary['loss_obstructing_roots'])==9,'retain known historical obstruction dimensions')
    return {'schema':'hepta.wsp.ndu-terminal-control.retained-result.v1',
      'protocol_sha256':sha(protocol_raw),'source_sha256':sha(Path(__file__).read_bytes()),
      'risk_source_sha256':sha((ROOT/'finite_risk.py').read_bytes()),
      'original_results_sha256':sha(body),'original_aggregation_sha256':sha(aggregate),
      'records_checked':256,'mode_count':4,'unique_projected_outcome_families':1,
      'modes':outputs,'conclusion':'Every positive uniform randomized mixture violates each of three independent original gate families; lambda=0 has no strict primary improvement.',
      'parameter_or_logit_interpolation_excluded':False,
      'state_dependent_or_new_readout_edits_excluded':False,
      'qualification':qualify(),'new_forward':0,'new_DP':0,'new_training':0,
      'new_worlds':0,'new_candidate_checkpoint':False,'production_writes':0}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('original',type=Path);p.add_argument('output',type=Path)
    args=p.parse_args();need(not args.output.exists(),'create-only output')
    result=analyze(args.original)
    with args.output.open('x') as stream:
        json.dump(result,stream,sort_keys=True,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps({'sha256':sha(args.output.read_bytes()),'records':result['records_checked'],
                      'qualification_checks':result['qualification']['checks'],
                      'conclusion':result['conclusion']}))
