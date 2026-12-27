from independent_support import need,LAWS
def finalize(recs,acc,roots,saved_roots,summary):
 hist={f:{str(i):0 for i in range(7)} for f in ('plain','protected')}
 observed=dict(groups=len(recs),states=0,empty_protected_groups=0,empty_protected_member_states=0,baseline_not_protected_groups=0,baseline_not_protected_member_states=0,root_actions_legal=0,root_actions_common_strict=0,root_actions_common_strict_and_group_plain=0,root_actions_common_strict_and_group_protected=0,roots_with_common_strict_protected_action=0)
 empties=[];negative_witnesses=0
 for g,a in zip(recs,acc):
  need(g['members']==a['members'] and g['plain_mask']==a['plain'] and g['protected_mask']==a['protected'],'complete group membership/intersections')
  legal=g['legal_mask'];base=g['baseline_action'];need(a['plain']&(1<<base),'common baseline remains plain safe')
  target=base if a['protected']&(1<<base) else next((i for i in range(6) if a['protected']&(1<<i)),None)
  need(g['selected_witness']==target and g['baseline_is_protected'] is bool(a['protected']&(1<<base)),'record witness selection')
  for family in ('plain','protected'):
   required={str(i) for i in range(6) if (legal&~a[family])&(1<<i)}
   need(set(g[family+'_exclusion_witnesses'])==required and all((family,i) in a['checked_witnesses'] for i in required),'all exclusions independently bound')
   hist[family][str(a[family].bit_count())]+=1
  for li,law in enumerate(LAWS):
   need(g['minimum_saved_advantages'][law]==[None if x is None else str(x) for x in a['min'][li]],'all exact minima')
   need(g['minimum_witnesses'][law]==a['where'][li],'first minimum witnesses')
  observed['states']+=len(a['members'])
  if a['protected']==0:
   observed['empty_protected_groups']+=1;observed['empty_protected_member_states']+=len(a['members'])
   empties.append({'group':g['group'],'members':a['members'],'single_row_empty_members':a['empty_rows'],'classification':'contains individually empty row' if a['empty_rows'] else 'cross-member intersection only'})
  if not a['protected']&(1<<base):
   observed['baseline_not_protected_groups']+=1;observed['baseline_not_protected_member_states']+=len(a['members'])
 expected_roots=[]
 for root in roots:
  rec=root['rec'];g=recs[root['gid']];has=False
  for action in range(6):
   legal=bool(root['legal']&(1<<action));v=[x[action] for x in root['values']]
   strict=legal and all(x>0 for x in v)
   plain=bool(g['plain_mask']&(1<<action));protected=bool(g['protected_mask']&(1<<action))
   z={k:rec[k] for k in ('ordinal','case_id','source_group_key','root')}
   z.update(group=root['gid'],baseline_action=root['base'],action=action,legal=legal,group_plain=plain,group_protected=protected,both_laws_strict_positive=strict,advantages={law:None if v[li] is None else str(v[li]) for li,law in enumerate(LAWS)},minimum_root_advantage=None if not legal else str(min(v)))
   expected_roots.append(z)
   observed['root_actions_legal']+=int(legal);observed['root_actions_common_strict']+=int(strict)
   observed['root_actions_common_strict_and_group_plain']+=int(strict and plain)
   observed['root_actions_common_strict_and_group_protected']+=int(strict and protected)
   has=has or (strict and protected)
  observed['roots_with_common_strict_protected_action']+=int(has)
 observed['plain_size_histogram']=hist['plain'];observed['protected_size_histogram']=hist['protected']
 need(expected_roots==saved_roots and len(expected_roots)==1062,'all six records for all roots including illegal')
 need(observed==summary,'entire summary independently rebuilt')
 return observed,empties
