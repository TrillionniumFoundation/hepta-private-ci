def run(meter, retained_input, baseline_admission, build_binding, output, source_sha):
    meter.phase='retained_input';meter.case='original_N2_words'
    fixture=meter.call('restore_compact_input',lambda b,o:load(b,o,lambda row:meter.snapshot('original_input_read',row)),retained_input,str(output))
    words=meter.call('fixed_readout_words',fixed_readout_words)
    fee=owned(np.array(EXTRA_INITIAL_FEE,dtype='<f8'))
    adapter=old_adapter.HcsnWeightedAdapter(q,driver)
    meter.phase='isolated_readout_native_ndu'
    with Patch(meter,adapter) as patch:
        bind(patch)
        walsh_owner=fixture['owner']
        owner=meter.call('extend_original_owner',parameters.extend_owner,walsh_owner,words['potentials'],words['interior_mix'])
        fixture=dict(fixture,owner=owner,walsh_owner=walsh_owner)
        with NativeWalshReadoutScope(meter,patch,build_binding,before_compute=meter.store.gate) as native:
            meter.case='fresh_base'
            base=core.forward(owner,fixture['embedding'],fixture['packets'],fixture['kernel'],source_manifest_sha256=source_sha,qualification_initial_fee=fee)
            coefficients=meter.call('fixed_continuous_extension',make_extension,base)
            obj=objective.evaluate_independent_inputs(base,fixture['gross'],fixture['moments'],native.adapter,retain_c0=meter.c0_retainer(),native_profile=True)
            bars=native.recursive_cotangents(base,obj)
            bars=meter.call('attach_continuous_leaf_bars',attach_leaf_bars,bars,coefficients)
            gradient,upstream,reverse=adjoint.proposal_pullback(base,bars['head_bars'],bars['actor_logit_bars'],bars['signal_probability_bars'],bars['state_bars'])
            flat=meter.call('flatten_twenty_two_block_gradient',parameters.flatten_gradient,gradient)
            selected=meter.call('isolated_readout_directions',isolated.directions,flat)
            exact=meter.call('new_saved_word_native_reference',references,obj,tuple(meter.native_rows))
            check(meter,'fresh_base_native_reference',exact)
            if meter.first_bar is None or meter.bridge_bar is None:raise ValueError('Both actual aggregate initial and input-bridge bars required')
            chain=meter.call('single_root_chain',once_chain_check,upstream,meter.first_bar,meter.bridge_bar)
            check(meter,'single_root_chain',chain)
            reverse_ok=(reverse['complete_edge_reverse_sweeps']==20 and reverse['initial_reverse_sweeps']==1 and reverse['input_bridge_reverse_sweeps']==1 and reverse['legacy_initial_reverse_sweeps']==0 and reverse['learned_readout_reverse_examples']==42 and reverse['learned_readout_parameter_blocks']==2)
            check(meter,'complete_physical_reverse_counts',{'passed':reverse_ok,'actual':reverse})
            cost=meter.call('declared_root_cost_check',fee_check,obj,base,bars)
            check(meter,'declared_dynamic_fee_once',cost)
            trials=[];frozen_checks=[]
            for name in isolated.BLOCKS:
                direction=selected[name]
                for h in isolated.STEPS:
                    values=[]
                    for sign in (1,-1):
                        meter.case=name+('_h' if h==isolated.STEPS[0] else '_half')+('_plus' if sign==1 else '_minus')
                        trial_owner=meter.call('shifted_readout_owner',isolated.shifted,fixture,direction,name,sign*h)
                        tree=core.forward(trial_owner,fixture['embedding'],fixture['packets'],fixture['kernel'],source_manifest_sha256=source_sha,qualification_initial_fee=fee)
                        frozen=meter.call('frozen_graph_words',isolated.frozen_graph,base,tree,name)
                        check(meter,'frozen_graph_'+meter.case,frozen);frozen_checks.append(frozen)
                        gross=meter.call('continuous_leaf_extension',extension,tree,base,fixture,coefficients)
                        trial=objective.evaluate_independent_inputs(tree,gross,fixture['moments'],native.adapter,retain_c0=meter.c0_retainer(),native_profile=True)
                        row={'case':meter.case,'block':name,'h':h,'sign':sign,'tree_identity':tree.identity,'objective_identity':trial.identity,'recursive_ndu':float(trial.recursive_ndu),'external_ce_fixed_M_diagnostic':float(trial.external_ce),'gross':gross,'moments':fixture['moments'],'extra_initial_fee':EXTRA_INITIAL_FEE}
                        meter.keep('isolated_scalar',row);values.append(row)
                        del trial,tree,trial_owner
                    fd=meter.call('isolated_full_NDU_central_difference',isolated.finite_difference,values[0]['recursive_ndu'],values[1]['recursive_ndu'],direction['analytic'],h,name)
                    trials.append(fd);check(meter,'isolated_fd_'+str(len(trials)),fd)
            scope={'source_manifest_sha256':source_sha,'native_binding':native.adapter.native_binding,
                'original_owner':fixture['original_owner'].identity,'walsh_owner':walsh_owner.identity,
                'expanded_owner':owner.identity,'original_inputs':fixture['provenance'],
                'original_array_words':fixture['original_words'],'base_tree':base.identity,
                'base_objective':obj.identity,'base_recursive_ndu':float(obj.recursive_ndu),
                'base_external_ce_fixed_M_diagnostic':float(obj.external_ce),
                'parameter_names':parameters.NAMES,'parameter_words':829263,'readout_words':3144,
                'walsh_initial_words':792,'original_parameter_words':825327,
                'initial_mode':owner.initial_weights.mode,'physical_reverse_counts':reverse,
                'embedding_bar_shape':upstream['embedding'].shape,'missing_bar_shape':upstream['missing'].shape,
                'isolated_blocks':isolated.BLOCKS,'fixed_other_blocks':20,
                'directions_use_current_base_gradient_for_numeric_resolution_only':True,
                'fresh_physical_trees':9,'fresh_native_objectives':9,
                'cached_native_handles_used':False,'external_CE_gradient_qualified':False,
                'cost_calibrated':False,'saved_G_is_new_hard_quality':False,
                'hard_codec_gradient_claimed':False,'training_or_adoption':False,'authority':'DENY_ALL'}
    counts=count_summary(meter);check(meter,'complete_fixed_work_matrix',counts)
    result={'schema':SCHEMA,'passed':True,'scope':scope,'exact_reference':exact,
        'single_chain':chain,'root_cost':cost,
        'isolated_directions':{name:{key:(value.tolist() if key=='direction' else value)
            for key,value in row.items()} for name,row in selected.items()},
        'frozen_graph_checks':tuple(frozen_checks),'full_NDU_fd':tuple(trials),
        'complete_counts':counts,'old_baseline_recomputed':False,
        'remaining_scope':'Two separately resolved readout directions on retained N2 and the original frozen continuous head extension. Not a full-coordinate basis, derivative of IEEE rounding, new hard score, policy update, or calibrated tariff.'}
    meter.keep('complete_result_return_before_assert',result)
    return result
