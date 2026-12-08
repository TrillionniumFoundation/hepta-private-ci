"""Independent read-only audit of original GN/BCD JSON at one immutable Git commit."""
from pathlib import Path
from functools import lru_cache
import hashlib
import json
import math
import re
import subprocess
import sys
import time

BASE = 'qualification/hcsn_continuation_20261207/clock_sensitivity/observability/block_prediction_v1/'
EVIDENCE = BASE+'gn_bcd_evidence_v1/'
RUN = 'functional_K20_GN_BCD_TRAIN_v1/'
ARCHIVE = 'functional_K20_GN_BCD_TRAIN_complete_v1/'
SOURCE = 'cac92e1c7db727f80934fe5a2bda2404bbc24b49'

def main(repository, commit, output):
    began = time.perf_counter()
    commit = subprocess.check_output(['git','rev-parse',commit], cwd=repository, text=True).strip()
    @lru_cache(None)
    def raw(path):
        return subprocess.check_output(['git','show',commit+':'+path], cwd=repository)
    def sha(data):
        return hashlib.sha256(data).hexdigest()
    def doc(path):
        return json.loads(raw(path))
    def close(left,right):
        assert math.isclose(left,right,rel_tol=2e-14,abs_tol=1e-18),(left,right)
    index_bytes = raw(EVIDENCE+ARCHIVE+'INDEX.json')
    assert sha(index_bytes)=='2ffb149c17d2ab1dfc53e204968816056b4b0fb16c158e3504067b51c2f59803'
    index=json.loads(index_bytes)
    indexed={member['name']:member for member in index['members']}
    assert len(indexed)==len(index['members'])==396
    verified=0; verified_bytes=0; remote_npz=[]
    for name,item in indexed.items():
        assert not name.startswith('/') and '..' not in Path(name).parts
        if name.endswith('/ARRAYS.npz'):
            remote_npz.append(name)
            continue
        data=raw(EVIDENCE+name)
        assert len(data)==item['size'] and sha(data)==item['sha256'],name
        verified+=1; verified_bytes+=len(data)
    assert verified==308 and len(remote_npz)==88 and verified_bytes==10034060
    result=doc(EVIDENCE+RUN+'results/RESULTS.json')
    collection=doc(BASE+'GN_BCD_COLLECTION.json')
    assert result['source_commit']==collection['numeric_source_commit']==SOURCE
    assert result['source_manifest_sha256']==collection['source_manifest_sha256']=='ea85ec59bd76f516579b490155748fcf886c634291f94b9028d2b0dbe05d6eef'
    assert len(result['rows'])==8 and len(collection['all_sixteen_endpoints'])==16
    endpoints={(x['seed'],x['model'],x['method']):x for x in collection['all_sixteen_endpoints']}
    assert len(endpoints)==16
    counts={key:0 for key in ['completed_solves','attempted_A','attempted_B','attempted_rank_svd','attempted_qr','direction_cholesky_calls','direction_triangle_calls']}
    gradients=0; checkpoints=0; descriptors=0; described_bytes=0; summaries=[]
    descriptor_types={'float64':0,'int32':0}
    for row in result['rows']:
        prefix=RUN+'results/'+str(row['seed'])+'__'+row['model']+'/'
        sequences=[['initial','GN/direction','GN/trial01','GN/final'],
                   ['initial','BCD/cycle01_B','BCD/cycle01_A','BCD/cycle02_B','BCD/cycle02_A','BCD/cycle03_B','BCD/cycle03_A','BCD/final']]
        seen=set()
        for sequence in sequences:
            previous=None
            for step in sequence:
                folder=prefix+step+'/'
                manifest_bytes=raw(EVIDENCE+folder+'MANIFEST.json')
                manifest=json.loads(manifest_bytes)
                intent=doc(EVIDENCE+folder+'INTENT.json')
                assert intent['source_commit']==SOURCE
                if previous is None:
                    assert intent['new_start_fit'] is False and re.fullmatch('[0-9a-f]{64}',intent['original_K20_manifest_sha256'])
                else:
                    assert intent['previous_checkpoint_sha256']==previous
                previous=sha(manifest_bytes)
                if step in seen: continue
                seen.add(step);checkpoints+=1
                assert set(manifest['members'])=={'INTENT.json','RECORD.json','ARRAYS.npz'}
                for member,record in manifest['members'].items():
                    external=indexed[folder+member]
                    assert record['sha256']==external['sha256'] and record['bytes']==external['size']
                assert manifest['intent_sha256']==manifest['members']['INTENT.json']['sha256']
                record=doc(EVIDENCE+folder+'RECORD.json')
                unique=set()
                for item in record['array_index']:
                    assert item['key'] not in unique;unique.add(item['key'])
                    assert item['dtype'] in descriptor_types
                    descriptor_types[item['dtype']]+=1
                    assert all(isinstance(d,int) and d>=0 for d in item['shape'])
                    assert math.prod(item['shape'])*{'float64':8,'int32':4}[item['dtype']]==item['bytes']
                    assert re.fullmatch('[0-9a-f]{64}',item['raw_sha256'])
                    descriptors+=1;described_bytes+=item['bytes']
        for method,original in row['methods'].items():
            item=endpoints[row['seed'],row['model'],method]
            for field in ['initial','final','direction','reference_comparisons','K20_J_ratio','K20_risk_family_ratio','final_checkpoint']:
                assert item[field]==original.get(field),(row['seed'],row['model'],method,field)
            assert item['final_gradient']==original['final_gradient']['diagnostic']
            assert len(item['events'])==len(original['events'])
            for derived,event in zip(item['events'],original['events']):
                for field in ['cycle','alpha','accepted','status','before_J','solver','qr','checkpoint','armijo_rhs','warm_objective']:
                    assert derived[field]==event.get(field),(method,field)
                assert derived['block']==('GN_A_refit' if method=='GN' else event['block'])
                assert derived['after']==event['selected_objective' if method=='GN' else 'accepted_objective']
                assert derived['cost_including_seal']==event['cost_delta_including_seal']
                # This descriptive ratio uses 1 - after/before. Subtracting
                # first is algebraically equal but has different FP rounding.
                close(derived['relative_J_drop'],1-derived['after']['J']/event['before_J'])
            assert original['final']['J']<original['initial']['J']
            for observed in [original['initial'],original['final']]:
                close(observed['J'],sum(observed[key] for key in ['data','mesh','ridge']))
            close(item['K20_J_ratio'],item['final']['J']/item['initial']['J'])
            assert all(event['accepted'] for event in original['events'])
            assert len(original['events'])==(1 if method=='GN' else 6)
            assert original['final_gradient']['cache_reused'] is False
            gradients+=original['gradient_cost']['gradient_points']
            for key in counts:counts[key]+=original['cost_including_all_checkpoints'][key]
            close(item['branch_wall_seconds'],original['seconds_including_all_checkpoints'])
            allocation=collection['allocation']
            gn_cache=collection['GN_only_cache_read_wall_seconds']/8 if method=='GN' else 0
            incremental=item['branch_wall_seconds']+gn_cache+(allocation['shared_inner_seconds']+allocation['outer_extra_covered_seconds'])/16
            close(item['allocated_incremental_outer_covered_wall_seconds'],incremental)
            curv=allocation['curvature_listed_timed_seconds']/8 if method=='GN' else 0
            inclusive=incremental+curv+(allocation['QR_listed_timed_seconds']+allocation['new_common_sidecar_seconds'])/16
            close(item['conditional_inclusive_all_listed_timed_components_seconds'],inclusive)
            summaries.append({'seed':row['seed'],'model':row['model'],'method':method,'J_ratio':item['K20_J_ratio'],
                'family_ratios':item['K20_risk_family_ratio'],'mesh_ratio':item['final']['mesh']/item['initial']['mesh'],
                'incremental_covered_seconds':incremental,'inclusive_listed_seconds':inclusive})
    assert checkpoints==88 and descriptors==3872 and described_bytes==26145312 and gradients==16
    assert descriptor_types=={'float64':3816,'int32':56}
    expected={'completed_solves':56,'attempted_A':32,'attempted_B':24,'attempted_rank_svd':32,'attempted_qr':32,'direction_cholesky_calls':8,'direction_triangle_calls':16}
    assert counts==expected
    for key in ['new_future_arrays_read','new_teacher_calls','new_encoder_or_kernel_steps','new_scientific_cohorts']:
        assert result[key]==0
    assert result['retention']=='NOT_ASSESSED' and result['authority']=='UNANCHORED' and result['adoption']=='HOLD'
    assert result['original_unknown_execution_and_cost']=='UNKNOWN' and result['old_clock_unknown']==1
    groups={}
    for method in ['GN','BCD']:
        rows=[r for r in summaries if r['method']==method and r['model'].endswith('__hcsn')]
        groups[method]={'h_members':len(rows),'both_family_train_nonincreasing':sum(all(v<=1 for v in r['family_ratios']) for r in rows),
            'all_family_and_mesh_train_nonincreasing':sum(all(v<=1 for v in r['family_ratios']) and r['mesh_ratio']<=1 for r in rows),
            'incremental_covered_seconds':sum(r['incremental_covered_seconds'] for r in rows),
            'inclusive_listed_seconds':sum(r['inclusive_listed_seconds'] for r in rows)}
    assert groups['GN']['both_family_train_nonincreasing']==3 and groups['BCD']['both_family_train_nonincreasing']==4
    assert groups['GN']['incremental_covered_seconds']<groups['BCD']['incremental_covered_seconds']
    assert groups['GN']['inclusive_listed_seconds']>groups['BCD']['inclusive_listed_seconds']
    report={'schema':'hepta.root-independent-original-GN-BCD-JSON-audit.v1','status':'PASS_WITH_ORIGINAL_NEGATIVE_RESULTS_RETAINED',
        'git_source_commit':commit,'original_numeric_source':SOURCE,'original_index_sha256':sha(index_bytes),
        'exact_index_members_verified':verified,'exact_index_member_bytes':verified_bytes,
        'complete_checkpoint_metadata_chains':8,'checkpoint_manifests':checkpoints,'array_descriptors_verified':descriptors,
        'array_described_bytes':described_bytes,'array_descriptor_types':descriptor_types,'remote_only_npz_files':len(remote_npz),'raw_npz_readback_claimed':False,
        'all_original_endpoint_count':len(summaries),'original_operations':counts,'original_new_gradients':gradients,
        'independent_cost_formula_rechecks':16,'original_endpoint_summaries':summaries,'h_group_summaries':groups,
        'new_fits_or_objective_evaluations_or_array_decodes':0,'new_future_or_teacher_accesses':0,
        'new_adoption':False,'retention':'NOT_ASSESSED','original_unknowns_preserved':True,
        'analysis_seconds_before_encoding':time.perf_counter()-began}
    with Path(output).open('x') as stream:json.dump(report,stream,indent=2,sort_keys=True);stream.write('\n')
    print(json.dumps({k:v for k,v in report.items() if k!='original_endpoint_summaries'},indent=2))

if __name__=='__main__':
    main(*sys.argv[1:])
