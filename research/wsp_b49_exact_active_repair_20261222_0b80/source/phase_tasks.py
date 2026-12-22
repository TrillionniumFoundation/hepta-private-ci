"""Two explicitly released phases; neither constructs a new teacher nor runs QP."""
from bounded_io import need
from body_geometry import exact_beta,check
from saved_inputs import bind,load_compact


def repair(ctx):
    from exact_active_repair import repair as one_exact_repair
    from exact_serialization import serialize_once
    reader,writer,work,budget=(ctx[key] for key in ('reader','writer','work','budget'))
    binding=bind(ctx['index'],reader,ctx['protocol'])
    system,axes,parent,hraw,qraw=load_compact(ctx['index'],reader,work,budget,with_system=True)
    parent_beta=exact_beta(parent,work)
    ctx['ledger']['exact_projection_calls_started']=1
    result=one_exact_repair(system,parent_beta,binding['active_indices'],work,budget)
    ctx['ledger']['exact_projection_calls_returned']=1
    files={'exact_repair':writer.json('EXACT_ACTIVE_REPAIR.private.json',result)}
    common=dict(complete=True,phase='repair',files=files,binding=binding,worlds=177,support_rows=1236,
        original_inequalities=1977,original_active_rows=23,original_strict_margin='1/1099511627776',
        QP_calls=0,new_BFS=0,new_DP=0,new_PMF=0,new_head=0,exact_projection_calls=1,
        original_bounds_changed=False,teacher_changed=False,original_candidate_failure_retained=True,
        ideal_family_excluded=False,actual_F64_family_excluded=False)
    if not result['one_serialization_eligible']:
        return dict(**common,producer_eligible=False,serialization_calls=0,
            rejection='FIXED_EXACT_REPAIR_GUARDED_ROWS_OR_ORIGINAL_SPHERE',
            exact_guarded_rows_pass=result['exact_rows']['all_guarded_rows_pass'],
            exact_original_sphere_pass=result['exact_original_sphere_pass'])
    ctx['ledger']['serialization_calls_started']=1
    candidate,serialized=serialize_once(parent,result,system,work,budget,ctx['ledger'])
    ctx['ledger']['serialization_calls_returned']=1
    files.update(candidate=writer.save('CANDIDATE_BODY196.f64le',candidate),
                 serialization=writer.json('SERIALIZATION_AND_ORIGINAL_ROWS.private.json',serialized))
    writer.sync_directory();budget()
    return dict(**common,producer_eligible=serialized['producer_eligible'],serialization_calls=1,
        rejection=None if serialized['producer_eligible'] else 'ONE_RN_ORIGINAL_WORD_ACCEPTANCE',
        exact_guarded_rows_pass=True,exact_original_sphere_pass=True,
        serialized_original_rows_pass=serialized['original_rows']['all_original_rows_pass'],
        protected147_exact=serialized['protected147_exact'],
        serialized_original_sphere_pass=serialized['original_sphere_pass'])


def actual(ctx):
    from actual_producer import check_once
    reader,writer,work,budget=(ctx[key] for key in ('reader','writer','work','budget'))
    prior=ctx['previous']['repair']
    need(prior['complete'] is True and prior['producer_eligible'] is True and
         prior['exact_guarded_rows_pass'] is True and prior['serialized_original_rows_pass'] is True and
         prior['protected147_exact'] is True and prior['serialized_original_sphere_pass'] is True,
         'all exact and serialized gates before any actual head')
    binding=bind(ctx['index'],reader,ctx['protocol'])
    _system,axes,parent,hraw,qraw=load_compact(ctx['index'],reader,work,budget,with_system=False)
    ref=prior['files']['candidate'];reader.scope.reads.add(ref['path']);candidate=reader.read(ref)
    geometry=check(parent,candidate,work)
    need(geometry['actual_word_gate'], 'independent original sphere and147 word protection')
    result=check_once(ctx['source_bytes']['joint_deploy.original.py'],parent,candidate,hraw,qraw,
                      axes,writer,budget,ctx['ledger'],geometry)
    result.update(original_failed_candidate_retained=True,new_candidate_generation='single exact saved-active repair',
                  repair_seal=ctx['release_seals']['repair'],prior_binding=binding,
                  acceptance_requires_exact_inner_rows_and_actual_words=True)
    return result
