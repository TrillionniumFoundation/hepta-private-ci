"""Bounded complete group originals, root action targets and scalar summaries."""
from safe_groups import actions,LAWS
from value_io import need
def export(groups,roots,out,counts,budget):
 gs=groups.groups;summary=dict(groups=len(gs),states=sum(len(g.members) for g in gs),
  plain_size_histogram={str(i):0 for i in range(7)},protected_size_histogram={str(i):0 for i in range(7)},
  empty_protected_groups=0,empty_protected_member_states=0,baseline_not_protected_groups=0,
  baseline_not_protected_member_states=0,root_actions_legal=0,root_actions_common_strict=0,
  root_actions_common_strict_and_group_plain=0,root_actions_common_strict_and_group_protected=0,
  roots_with_common_strict_protected_action=0)
 need(summary['states']==76984 and 1<=len(gs)<=76984,'complete group cover')
 for start in range(0,len(gs),256):
  budget();block=gs[start:start+256]
  out.event(dict(kind='GROUP_EXPORT_BEGIN',start=start,groups=len(block)))
  records=[]
  for j,g in enumerate(block,start):
   records.append(g.record(j));summary['plain_size_histogram'][str(g.plain.bit_count())]+=1
   summary['protected_size_histogram'][str(g.protected.bit_count())]+=1
   if not g.protected:summary['empty_protected_groups']+=1;summary['empty_protected_member_states']+=len(g.members)
   if not g.protected&(1<<g.base):summary['baseline_not_protected_groups']+=1;summary['baseline_not_protected_member_states']+=len(g.members)
  out.save('groups/%06d_KEYS.raw390'%start,b''.join(g.key for g in block))
  out.json('groups/%06d_RECORDS.json.gz'%start,records,True)
  out.event(dict(kind='GROUP_EXPORT_COMPLETE',start=start,groups=len(block)))
 targets=[]
 for root in roots:
  group=gs[root['group']];has_target=False
  for action in range(6):
   legal=bool(root['legal_mask']&(1<<action));av=[r[action] for r in root['advantages']]
   strict=legal and all(v>0 for v in av)
   plain=bool(group.plain&(1<<action));protected=bool(group.protected&(1<<action))
   record={k:root[k] for k in ('ordinal','case_id','source_group_key','root','group','baseline_action')}
   record.update(action=action,legal=legal,group_plain=plain,group_protected=protected,both_laws_strict_positive=strict,
    advantages={law:None if av[li] is None else str(av[li]) for li,law in enumerate(LAWS)},
    minimum_root_advantage=None if not legal else str(min(av)))
   targets.append(record);counts['root_action_records']+=1
   summary['root_actions_legal']+=legal;summary['root_actions_common_strict']+=strict
   summary['root_actions_common_strict_and_group_plain']+=strict and plain
   summary['root_actions_common_strict_and_group_protected']+=strict and protected
   has_target |= strict and protected
  summary['roots_with_common_strict_protected_action']+=has_target
 out.json('ALL_ROOT_ACTION_TARGETS.json.gz',targets,True)
 out.json('COMMON_SAFE_GROUP_SUMMARY.json',summary)
 return summary
