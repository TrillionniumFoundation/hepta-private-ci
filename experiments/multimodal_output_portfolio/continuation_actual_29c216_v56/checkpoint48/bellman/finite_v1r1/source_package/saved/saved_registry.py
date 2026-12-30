"""Independent fixed case/negative registry and complete mutation provenance."""
from copy import deepcopy
from fractions import Fraction as F
from verify_control import exact

CASES=('equal_stops','all_action_own_children','alias_opposite_reset','shared_reset',
       'unreachable_local_improvement','reset_exact_tie','skew_probability','skew_atom_permutation')
COUNTS=(36,36,4,8,8,4,36,36)
NEGATIVES=(('all_action_own_children','optimal_children_substituted'),
 ('all_action_own_children','unselected_action_omitted'),
 ('all_action_own_children','residual_forged_zero'),
 ('all_action_own_children','error_bound_forged_zero'),('shared_reset','reset_discounted'),
 ('skew_probability','lp_physical_law_substituted'),
 ('all_action_own_children','sixteenth_atom_omitted'),('shared_reset','reset_charged_entry'),
 ('all_action_own_children','flow_tariff_moved'),('all_action_own_children','invalid_square_root_lower'),
 ('all_action_own_children','root_prefix_omitted'),('all_action_own_children','request_weights_changed'),
 ('alias_opposite_reset','encoder_conflict_erased'),('equal_stops','continuous_optimum_overclaimed'),
 ('reset_exact_tie','tie_changed_old_action'),('equal_stops','whole_policy_domain_missing'),
 ('equal_stops','bool_variance_alias'),('equal_stops','bool_radical_alias'))


def recreate(base,kind):
    value=deepcopy(base)
    actions=value['own']['actions'];r=actions['r0'];continuation=value['continuation_bounds']['r0']
    if kind=='optimal_children_substituted':r['flow:U']=deepcopy(value['optimal']['actions']['r0']['flow:U'])
    elif kind=='unselected_action_omitted':r.pop('reset')
    elif kind=='residual_forged_zero':value['residuals_from_all_own_children'].update(r0=(F(0),F(0)))
    elif kind=='error_bound_forged_zero':value['node_error_bounds'].update(r0=F(0))
    elif kind=='reset_discounted':continuation['reset']['value']=F(4,5)*continuation['reset']['value']
    elif kind=='lp_physical_law_substituted':
        lp=continuation['flow:U']['lp'];lp.update(weights=lp['p'],value=sum(lp['p'][i]*lp['errors'][i] for i in range(16)))
    elif kind=='sixteenth_atom_omitted':r['flow:U']['children']=tuple(r['flow:U']['children'][i] for i in range(15))
    elif kind in ('reset_charged_entry','flow_tariff_moved'):
        action='reset' if kind=='reset_charged_entry' else 'flow:U'
        offset=F(-1,2000) if kind=='reset_charged_entry' else F(1,1000)
        a,b=r[action]['value'];r[action]['value']=(a+offset,b+offset)
    elif kind=='invalid_square_root_lower':
        point=r['flow:U']['risk']['low_point'];a,b=point['square_root'];point['square_root']=(a+F(1,64),b)
    elif kind=='root_prefix_omitted':
        v=value['own']['values'];value['own']['root_values_after_prefix']=(v['r0'],v['r1'])
    elif kind=='request_weights_changed':value['own']['initial']['low_point']['p']=(F(3,4),F(1,4))
    elif kind=='encoder_conflict_erased':
        groups=[g for g in value['feature_aliases'] if g['nodes']==('r0','r1')]
        if len(groups)!=1:raise ValueError('Exactly one registered root conflict group')
        groups[0].update(eta=(F(0),F(0)),strict_no_common_optimal_action=False)
    elif kind=='continuous_optimum_overclaimed':value['continuous_parameter_optimum_claimed']=True
    elif kind=='tie_changed_old_action':value['interval_safe_policy'].update(r0='stop')
    elif kind=='whole_policy_domain_missing':value['whole_policy_domain']['values'].pop('l15')
    elif kind in ('bool_variance_alias','bool_radical_alias'):
        point=actions['b0']['flow:U']['risk']['low_point']
        key='variance' if kind=='bool_variance_alias' else 'radical'
        point[key]=False if key=='variance' else True
    else:raise ValueError('Unregistered negative construction')
    if exact(base,value):raise ValueError('Negative must change an original typed value')
    return value


def verify_negative_record(index,record,base):
    case,kind=NEGATIVES[index];stem='CASE%02d'%CASES.index(case)
    if type(record) is not dict or set(record)!={'kind','case','input_file','base_analysis_file','mutated_analysis','rejected','reason'}:
        raise ValueError('Complete registered negative record')
    header=(record['kind'],record['case'],record['input_file'],record['base_analysis_file'])
    if header!=(kind,case,stem+'.INPUT.json',stem+'.ANALYSIS.json') or record['rejected'] is not True or type(record['reason']) is not str:
        raise ValueError('Exact negative identity, order and source files')
    if not exact(record['mutated_analysis'],recreate(base,kind)):
        raise ValueError('Whole specified base-to-mutation relation, without unrelated changes')
    return case
