"""Derive the one T-candidate native experiment from the retained joint driver.

This script only writes source. It performs no model calls, DP or selection.
"""
import ast
import difflib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    before = (HERE / 'prior_joint_native_once.py').read_text()
    source = before

    def replace(old, new, count=1):
        nonlocal source
        assert source.count(old) == count, old[:100]
        source = source.replace(old, new)

    replace('import independent_ndu as ndu\nimport joint_ndu',
            'import independent_all_cost as allcost\nimport independent_finite_primitives as finite\nimport joint_ndu')
    replace("COMPILED = Path('/home/qian-qi/.local/state/wsp-train64-joint-target-map-20261205-v2')",
            "COMPILED = Path('/home/qian-qi/.local/state/wsp-terminal-preserving-compiler-20261205-v1')")
    replace("CANDIDATE_SHA = '1baf14262fae5adb2bfdbfe4e8dca6332492b644612ac4f97cf29fd1b6ed1ead'",
            "CANDIDATE_SHA = 'b30172388ef98765eb05e4859b71cb851086a91ded18acaacc225280c1f8f921'")
    replace("NDU_BINARY = Path('/home/qian-qi/work/wsp-fit53-reference-ndu-20261205-v3/target/release/fit53-fixed-reference-ndu-reader')",
            "NDU_BINARY = Path('/home/qian-qi/work/wsp-fit53-reference-all-cost-20261205-v2/execution-v2/qualified/fit53-fixed-reference-all-cost-reader')")
    replace("NDU_BINARY_SHA = '30f2a4bc91f68b8d819489cd92bbb3014f84fd864849e5e9dbdb7cf81028729b'",
            "NDU_BINARY_SHA = '538e8e0c0bfdc49dc43c18a390a3b7b478616006d2baf3248725843c718297ea'")
    replace("NDU_IMPLEMENTATION = '6fcf62b29e6d1e45a95af1aa83b261af86c12f76e78d83b472de6e06e14d6a6d'",
            "NDU_IMPLEMENTATION = 'ac06fce76ce312dbd470ad5b27c85018862479819ad975f55251794ba5b489fa'")
    replace("'hepta.train64.joint-safe-native-qualification.v1'", "'hepta.train64.terminal-preserving-native-qualification.v1'")
    replace("compilation['new_optimizer_calls']==24", "compilation['candidate_optimizer_calls']==19 and compilation['certificate_optimizer_calls']==5")
    replace("and len(compilation['targets'])==25 and", "and len(compilation['targets'])==25 and")
    replace("'complete_exact_target_map'", "'complete_exact_terminal_target_map'")
    replace("        selection=json.loads(read(compilation['selection']['path']))",
            """        check(compilation['target_status_counts']=={'EXACT_FIXED_TARGET_INFEASIBLE':5,
              'EXACT_PROPOSAL_REQUIRES_NATIVE':14,'EXCLUDED_NON_SUBMIT_TARGET':6},'complete_25_target_outcomes')
        selection=json.loads(read(compilation['selection']['path']))""")
    replace("selection['selected'] and selected['exact_gate']['pass'] and", "selection['selected'] and selected['exact_gate']['pass'] and\n              compilation['selected_target_index']==2 and selected['exact_gate']['changed_words']==61 and")
    replace("        target_seal=json.loads(read(PRIMARY/'output/SAFE_SET_AND_TARGET_SEAL.json'))\n        check(len(target_seal['safe_actions'])==64,'all_original_joint_masks')",
            """        target_seal=json.loads(read(compilation['construction_seal']['path']))
        check(len(target_seal['safe_actions'])==64,'all_frozen_terminal_masks')
        check(target_seal['safe_action_digest']==compilation['safe_action_digest'],'mask_digest_identity')
        mask_digest=hashlib.sha256(b'hepta.terminal-preserving.action-mask.v1\\0');global_state=0;original_closure_count=0
        allcost_build=json.loads(read(plan['all_cost_qualification']['build_receipt']['path']))
        check(allcost_build['status']=='PASS' and allcost_build['reader_identity']['implementation_sha256']==NDU_IMPLEMENTATION,
              'qualified_all_cost_reader_build')
        check(allcost_build['compiled_source_manifest_sha256']==plan['all_cost_qualification']['compiled_source_manifest']['sha256'],
              'all_cost_compiled_source_manifest')
        check(all(allcost_build['binary'][k]==plan['all_cost_qualification']['binary'][k] for k in ('bytes','sha256')),
              'all_cost_execution_copy_same_binary')""")
    replace("        expected_variable=31795+len(target_constraints['action_comparisons'])\n        expected_fixed=38210+len(target_constraints['constant_comparisons'])",
            """        expected_variable=compilation['common_action_constraints']+len(target_constraints['action_comparisons'])
        expected_fixed=compilation['constant_preservation_constraints']+len(target_constraints['constant_comparisons'])
        check(expected_variable==34878 and expected_fixed==38214,'frozen_full_comparison_counts')
        check(target['ordinal']==43 and target['action']==5 and target['state']==19506,'frozen_target_identity')""")
    replace("'hepta.joint-renewal.fit53-fixed-reference-cost-only-ndu-guard.v1'",
            "'hepta.joint-renewal.fit53-fixed-reference-all-cost-ndu-guard.v1'")
    replace("            old_raw=gzip.decompress(read(old_call['response']['path']));",
            """            pair_queries=0
            old_request_raw=gzip.decompress(read(old_call['request']['path']))
            check(sha(old_request_raw)==old_call['request_sha256'],'retained_feature_request')
            old_request=json.loads(old_request_raw)
            check(old_request['original_json'].encode()==source_raw and old_request['candidate_json'].encode()==source_raw and
                  old_request['environment_reference_json'].encode()==reference_raw and old_request['worlds']==pair,
                  'original_feature_request_models_reference_schedules')
            old_raw=gzip.decompress(read(old_call['response']['path']));""")
    replace("            old_response=json.loads(old_raw);check(len(old_response['worlds'])==2 and old_call['ordinals']==call['ordinals'],'retained_pair_order')",
            """            old_response=json.loads(old_raw);check(len(old_response['worlds'])==2 and old_call['ordinals']==call['ordinals'],'retained_pair_order')
            check(old_response['request_sha256']==old_call['request_sha256'] and
                  old_response['source_identity']['implementation_sha256']==old_request['expected_implementation_sha256']==
                  '052673d78d67935a838974e5716b99763188de4f244746ad9a9d17fa4d2ebeb1','qualified_original_feature_source')""")
    replace("                saved=json.loads(gzip.decompress(read(target_seal['safe_actions'][ordinal]['path'])))",
            """                mask_pin=target_seal['safe_actions'][ordinal]
                mask_raw=gzip.decompress(read(mask_pin['path']))
                check(len(mask_raw)==mask_pin['uncompressed_bytes'] and sha(mask_raw)==mask_pin['uncompressed_sha256'],
                      'uncompressed_mask_identity')
                saved=json.loads(mask_raw)""")
    old = """                ndu_rebuilt=joint_ndu.extract(world,ndu_quality,old_world,deadline)
                for key in ('native_states','augmented_states','original_ndu_root_value','advantage_table_sha256','counts'):
                    check(ndu_rebuilt[key]==saved['ndu_coverage'][key],'independently_rebuilt_original_ndu_'+key)
                ndu_independent=ndu_rebuilt['prior_exact_native_readback']
                check(ndu_independent['native_states']==len(rows),'complete_ndu_native_states')
                nodes=algebra.graph(old_rows);before=baseline_dp(nodes);actions=[];failures=[]"""
    new = """                check(ndu_quality['public_sha256']==world['public_sha256'],'all_cost_public_identity')
                ndu_independent,_=allcost.evaluate(world,ndu_quality,deadline,remaining=131072-pair_queries)
                pair_queries+=ndu_independent['evaluation_queries']
                check(ndu_independent['native_states']==len(rows),'complete_all_cost_native_states')
                parsed_rows,endpoints,edges,_=allcost.parse_graph(world,ndu_quality,deadline)
                cost_domain=joint_ndu.closure(parsed_rows,edges,deadline)
                original_closure_count+=len(cost_domain)
                ndu_before=joint_ndu.baseline_values(parsed_rows,endpoints,edges,cost_domain,deadline)
                check(ndu_before[0,0]==finite.exact_band(ndu_quality['root_baseline_value']),
                      'independent_original_NDU_C0_root')
                nodes=algebra.graph(old_rows);before=baseline_dp(nodes);actions=[];failures=[]"""
    replace(old,new)
    replace("for field in ('native_state_index','state','legal','baseline_action','baseline_scores_f64_le_hex','reference_endpoint_f64_le_hex','branches'):",
            "for field in ('native_state_index','state_key_hex','state_sha256','state','legal','baseline_action','baseline_scores_f64_le_hex','reference_endpoint_f64_le_hex','branches'):")
    replace("                    advantages=advantages_at(node,index,before)",
            "                    check(record['global_state_index']==global_state,'complete_global_state_identity')\n                    global_state+=1\n                    advantages=advantages_at(node,index,before)")
    start = source.index("                    check(record['advantages']==")
    end = source.index("                    score=algebra.binary", start)
    source = source[:start]+"""                    check(set(record['actions'])=={str(a) for a in range(6) if node['legal'][a]},
                          'complete_frozen_action_menu')
                    safe_actions=[]
                    for action in range(6):
                        if not node['legal'][action]:continue
                        ndu_c0=joint_ndu.advantage(parsed_rows,endpoints,edges,ndu_before,index,0,action)
                        rec=record['actions'][str(action)]
                        check(rec['linear']==list(map(str,advantages[action])) and rec['ndu_c0']==list(map(str,ndu_c0)),
                              'independently_rebuilt_linear_and_NDU_C0_advantages')
                        reasons=[]
                        if action!=node['baseline']:
                            if action not in (4,5):reasons.append('NEW_NON_SUBMIT_ACTION_EXCLUDED')
                            if advantages[action][0]<0:reasons.append('LINEAR_LOWER_NEGATIVE')
                            if ndu_c0[0]<0:reasons.append('NDU_C0_LOWER_NEGATIVE')
                        admitted=not reasons
                        check(rec['admitted']==admitted and rec['exclusion_reasons']==reasons,'terminal_mask_exclusion_reasons')
                        if admitted:safe_actions.append(action)
                    check(record['safe_actions']==safe_actions and node['baseline'] in safe_actions,
                          'independently_rebuilt_terminal_safe_set')
                    check(all(a==node['baseline'] or a in (4,5) for a in safe_actions),'terminal_only_new_actions')
                    check(record['fixed_terminal_winner']==node['terminal'],'immutable_terminal_winner')
                    mask_digest.update((json.dumps(record,sort_keys=True,separators=(',',':'))+'\\n').encode())
"""+source[end:]
    replace("'outside_certified_joint_safe_set'", "'outside_certified_terminal_safe_set'")
    replace("                    if ordinal==target['ordinal'] and index==0:\n                        comparisons.extend",
            "                    if ordinal==target['ordinal'] and index==0:\n                        check(record['global_state_index']==target['state'],'target_global_state')\n                        comparisons.extend")
    start = source.index("            ndu_pair=report['worlds'][-2:]")
    end = source.index("            print(json.dumps({'completed_worlds'", start)
    source = source[:start]+"""            ndu_pair=report['worlds'][-2:]
            pair_mean=tuple(sum(Q(w['ndu_independent']['root_gain_exact'][j]) for w in ndu_pair)/2 for j in (0,1))
            pair_all=all(w['ndu_independent']['all_comparison_knots']['all_nonnegative'] for w in ndu_pair)
            pair_quality=ndu_response['quality']
            check(finite.exact_band(pair_quality['uniform_cohort_mean_cost_only_ndu_gain'])==pair_mean and
                  finite.exact_band(pair_quality['uniform_cohort_mean_net_gain'])==pair_mean,'independent_all_cost_pair_means')
            check(pair_quality['all_native_states_all_nonnegative_costs_proved']==pair_all and
                  pair_quality['accepted']==pair_quality['full_requested_cohort_qualified']==(pair_all and pair_mean[0]>0),
                  'all_cost_pair_acceptance_not_used_for_selection')
            check(pair_quality['states_enumerated']==sum(w['states'] for w in ndu_pair) and
                  pair_quality['evaluation_queries_checked']==pair_queries and
                  pair_quality['comparison_knots_checked']==sum(w['ndu_independent']['comparison_knots'] for w in ndu_pair),
                  'all_cost_pair_domain_counts')
            check(pair_quality['declared_edit_cost']==pair_quality['minimum_net_gain']==0 and
                  pair_quality['max_total_evaluation_queries']==131072 and pair_quality['max_world_evaluation_queries']==65536,
                  'unchanged_all_cost_objective_and_limits')
            check(pair_quality['objective']['discount_raw']==finite.S and
                  pair_quality['objective']['terminal_realized_raw']==[-finite.S,0,finite.S] and
                  pair_quality['strict_gain_at_every_cost_claimed'] is False and
                  pair_quality['old_finite_closure_profile_changed'] is False,'all_cost_profile_scope')
            verdict=('ALL_COST_NDU_NOT_QUALIFIED' if not pair_all else
                     'FIXED_COHORT_ALL_COST_NDU_GAIN_QUALIFIED' if pair_mean[0]>0 else 'NO_STRICT_ALL_COST_ROOT_GAIN')
            check(pair_quality['verdict']==verdict,'all_cost_pair_verdict')
"""+source[end:]
    replace("        check(variable_comparisons==expected_variable==selected['exact_gate']['constraints'] and fixed_comparisons==expected_fixed,'all_compiler_comparisons_replayed')",
            """        check(variable_comparisons==expected_variable==selected['exact_gate']['constraints'] and fixed_comparisons==expected_fixed,
              'all_compiler_comparisons_replayed')
        check(global_state==29215 and original_closure_count==199931,'complete_original_terminal_mask_basis')
        check(mask_digest.hexdigest()==target_seal['safe_action_digest'],'complete_reconstructed_terminal_mask_digest')""")
    start = source.index("        ndu_augmented=sum(")
    end = source.index("        ndu_guarantee=", start)
    source = source[:start]+"""        ndu_queries=sum(w['ndu_independent']['evaluation_queries'] for w in report['worlds'])
        ndu_knots=sum(w['ndu_independent']['comparison_knots'] for w in report['worlds'])
        ndu_negative=sum(w['ndu_independent']['all_comparison_knots']['strict_negative'] for w in report['worlds'])
        ndu_unresolved=sum(w['ndu_independent']['all_comparison_knots']['unresolved'] for w in report['worlds'])
        ndu_zero_negative=sum(w['ndu_independent']['zero_cost_states']['strict_negative'] for w in report['worlds'])
        ndu_zero_unresolved=sum(w['ndu_independent']['zero_cost_states']['unresolved'] for w in report['worlds'])
        ndu_all=all(w['ndu_native_quality']['all_comparison_knots']['all_nonnegative'] for w in report['worlds'])
"""+source[end:]
    replace('joint_finite_TRAIN_reference_qualified', 'joint_all_cost_TRAIN_reference_qualified',3)
    replace('ndu_augmented_states=ndu_augmented,ndu_negative_states=ndu_negative,ndu_unresolved_states=ndu_unresolved,',
            'ndu_evaluation_queries=ndu_queries,ndu_comparison_knots=ndu_knots,\n            ndu_negative_knots=ndu_negative,ndu_unresolved_knots=ndu_unresolved,')
    replace('            full_runtime_owner_qualified=False,candidate_selection_changed=False)',
            '            full_runtime_owner_qualified=False,candidate_selection_changed=False,\n            original_C0_mask_closure_count=original_closure_count,all_nonnegative_real_costs_certified=ndu_qualified,\n            changed_actions_terminal_only=total_membership_failures==0,edit_cost_included=False)')
    replace("        receipt=save(out/'RESULT.json',report)",
            "        receipt=save(out/'RESULT.json',report)\n        check(sum(p.stat().st_size for p in out.iterdir() if p.is_file())<=OUTPUT_CAP,'final_evidence_budget')")
    replace("        signal.setitimer(signal.ITIMER_REAL,0)",
            "        signal.setitimer(signal.ITIMER_REAL,0)")
    replace("        report.update(finished_utc=datetime.now(timezone.utc).isoformat()",
            """        if report['status']!='COMPARISON_COMPLETED':
            report.update(native_quality_qualified=False,joint_all_cost_TRAIN_reference_qualified=False,
                          all_nonnegative_real_costs_certified=False)
        report.update(finished_utc=datetime.now(timezone.utc).isoformat()""")
    # Parent CPU, individual child CPU, and wall limits retain distinct domains.
    replace("    check(shutil.disk_usage(HERE).free>=512*1024**2,'initial_free_headroom')",
            """    check(shutil.disk_usage(HERE).free>=512*1024**2,'initial_free_headroom')
    available=int(next(r.split()[1] for r in Path('/proc/meminfo').read_text().splitlines() if r.startswith('MemAvailable:')))*1024
    check(available>=4*1024**3,'initial_memory_headroom')""")
    ast.parse(source)
    with (HERE/'native_once.py').open('x') as stream:stream.write(source)
    diff=''.join(difflib.unified_diff(before.splitlines(True),source.splitlines(True),
                                    fromfile='prior_joint_native_once.py',tofile='native_once.py'))
    with (HERE/'NATIVE_DERIVATION.patch').open('x') as stream:stream.write(diff)
    print('derived',len(source.encode()),'patch',len(diff.encode()))


if __name__=='__main__':main()
