"""One fixed-teacher positive-support and scalar-interval compatibility pass."""
from collections import Counter
from fractions import Fraction as F
import hashlib
import math
import struct
from bounded_io import need
from precheck_inputs import bind, load_case
from teacher_support import positive_support
from terminal_action_interval import intersect, teacher_interval


def run(protocol, index, reader, writer, budget, work):
    binding=bind(protocol,index,reader)
    groups={};case_summaries=[];counts=Counter();split_counts={}
    interval_calls=intersection_calls=0
    for case in index['cases']:
        budget()
        item=load_case(case,reader)
        law=item['law']
        support=positive_support(item['teacher'],law['masks'],law['normalized_own_edges'],
                                 budget=budget,work=work)
        need(len(support['states'])<=121, 'complete teacher support bound')
        counts['support_traversals']+=1
        counts['complete_axis_states']+=case['states']
        counts['teacher_legality_checks']+=case['states']
        counts['teacher_support_states']+=len(support['states'])
        counts['positive_support_edges']+=support['positive_edges']
        need(counts['teacher_support_states']<=21417, 'complete total support cap')
        state_rows=[];empty_rows=[]
        for state in support['states']:
            budget()
            hraw=item['hidden'][384*state:384*(state+1)]
            qraw=item['scores'][48*state:48*state+32]
            need(len(hraw)==384 and len(qraw)==32, 'exact selected word extents')
            hwords=struct.unpack('<48d',hraw)
            qwords=struct.unpack('<4d',qraw)
            need(all(math.isfinite(v) and -1<=v<=1 for v in hwords) and
                 all(math.isfinite(v) for v in qwords) and qwords[0]==0.,
                 'finite original supported hidden/fixed score words')
            fixed=tuple(F.from_float(v) for v in qwords)
            for value in fixed:
                work.value(value)
            mask=law['masks'][state]
            teacher=item['teacher'][state]
            interval=teacher_interval(fixed,mask,teacher);interval_calls+=1
            mask_byte=bytes([sum(1<<a for a in range(6) if mask[a])])
            key=hraw+qraw+mask_byte
            member=dict(ordinal=case['ordinal'],case_id=case['case_id'],state=state,
                        teacher=teacher,split=case['split'])
            # Full bytes are keys; hashes in outputs are only provenance labels.
            if key not in groups:
                need(len(groups)<21417,'bounded complete group table')
                groups[key]=dict(number=len(groups),interval=interval,members=[],
                    by_target={},individual_empty=False,first_empty=None)
            group=groups[key]
            if teacher in group['by_target']:
                need(interval==group['by_target'][teacher]['interval'],
                     'same complete key and target gives exactly the same interval')
            else:
                if group['members']:
                    group['interval']=intersect(group['interval'],interval);intersection_calls+=1
                group['by_target'][teacher]=dict(interval=interval,member=dict(member))
            group['members'].append(dict(member))
            if interval.empty:
                empty_rows.append(dict(member,interval=interval.record()))
                group['individual_empty']=True
                if group['first_empty'] is None:
                    group['first_empty']=dict(member,interval=interval.record())
            state_rows.append(dict(member,group=group['number'],
                key_sha256=hashlib.sha256(key).hexdigest(),
                hidden_sha256=hashlib.sha256(hraw).hexdigest(),
                fixed_score_sha256=hashlib.sha256(qraw).hexdigest(),legal_bits=mask_byte[0],
                fixed_score_hex=[v.hex() for v in qwords],interval=interval.record()))
        counts['empty_individual_intervals']+=len(empty_rows)
        report=dict(schema='hepta.b49-teacher-g-case.v1',
                    case={k:case[k] for k in ('ordinal','output_name','case_id','group','split','states')},
                    inputs=case['roles'],support=support,rows=state_rows,
                    empty_individual_intervals=empty_rows,
                    new_forward=0,new_LP=0,new_DP_or_PMF=0)
        ref=writer.json(case['output_name']+'_G_INTERVALS.private.json',report)
        summary=dict(ordinal=case['ordinal'],case_id=case['case_id'],split=case['split'],
                     states=case['states'],support_states=len(support['states']),
                     positive_edges=support['positive_edges'],empty_intervals=len(empty_rows),output=ref)
        case_summaries.append(summary)
        sc=split_counts.setdefault(case['split'],Counter())
        sc['worlds']+=1;sc['states']+=case['states'];sc['support_states']+=len(support['states'])
        sc['empty_intervals']+=len(empty_rows)
        del item,law,hwords,qwords,state_rows,report,support
    need(len(case_summaries)==177 and counts['support_traversals']==177 and
         counts['complete_axis_states']==76984 and interval_calls==counts['teacher_support_states'],
         'complete fixed world and supported interval axes')
    group_counts=Counter();group_files=[];batch=[];total_members=0
    for key,group in groups.items():
        budget()
        members=group['members'];targets=group['by_target'];combined=group['interval']
        expected_empty=group['individual_empty'] or len(targets)>1
        need(combined.empty==expected_empty, 'independent discrete target/interval equivalence')
        witness=None
        if group['individual_empty']:
            witness=dict(kind='single_empty_interval',members=[group['first_empty']])
        elif len(targets)>1:
            chosen=sorted(targets)[:2]
            left,right=(targets[a] for a in chosen)
            need(intersect(left['interval'],right['interval']).empty,
                 'two distinct feasible targets give an exact two-state conflict')
            intersection_calls+=1
            witness=dict(kind='two_distinct_targets',members=[
                dict(x['member'],interval=x['interval'].record()) for x in (left,right)])
        by_world={}
        for member in members:
            by_world.setdefault(member['ordinal'],[]).append(member)
        within_conflicts=[]
        for ordinal,subset in by_world.items():
            labels={m['teacher'] for m in subset}
            empty=any(targets[a]['interval'].empty for a in labels) or len(labels)>1
            if empty:
                within_conflicts.append(ordinal)
        repeated=len(members)>1
        cross_world=len(by_world)>1
        group_counts['groups']+=1;group_counts['members']+=len(members)
        group_counts['repeated_groups']+=repeated
        group_counts['cross_world_groups']+=cross_world
        group_counts['empty_groups']+=combined.empty
        group_counts['same_world_conflict_groups']+=bool(within_conflicts)
        group_counts['cross_world_empty_groups']+=cross_world and combined.empty
        total_members+=len(members)
        batch.append(dict(group=group['number'],key_sha256=hashlib.sha256(key).hexdigest(),
            key_bytes=len(key),members=members,teacher_actions=sorted(targets),
            intersection=combined.record(),same_world_conflicts=within_conflicts,
            contains_multiple_worlds=cross_world,witness=witness))
        if len(batch)==128:
            group_files.append(writer.json(f'GROUPS_{len(group_files):03d}.private.json',batch));batch=[]
    if batch:
        group_files.append(writer.json(f'GROUPS_{len(group_files):03d}.private.json',batch))
    need(total_members==counts['teacher_support_states'], 'all supported members retained exactly once')
    work_result=work.result()
    arithmetic=dict(guarded_arithmetic_method_calls=work_result['arithmetic_operations'],
        max_value_bits=work_result['max_value_bits'],max_pre_operation_bits=work_result['max_pre_operation_bits'],
        guarded_method_cap=work_result['operation_cap'],
        scalar_interval_calls=interval_calls,interval_intersection_calls=intersection_calls,
        fraction_comparisons_counted_in_guarded_method_calls=False,
        comparison_scope='fixed bounded-arity intervals and complete declared group/member axes; operands bounded')
    obstruction=counts['empty_individual_intervals']>0 or group_counts['empty_groups']>0
    return dict(schema='hepta.b49-fixed-teacher-g-precheck-result.v1',complete=True,
        teacher='filtered_direct_belief49',worlds=177,states=76984,
        counts=dict(counts),groups=dict(group_counts),splits={k:dict(v) for k,v in split_counts.items()},
        cases=case_summaries,group_files=group_files,binding=binding,arithmetic=arithmetic,
        compatibility_status=('FIXED_SHARED_SCORE_ARCHITECTURE_EXCLUDED' if obstruction
                              else 'NO_CONFLICT_IN_DECLARED_GROUPS'),
        scope='fixed Q0..Q3 scores, byte-identical H/fixedQ/mask, same deterministic shared g; '
              'not universal floating-buffer invariance, calibration, or 49-weight feasibility',
        interval_and_discrete_target_equivalence=True,full_bytes_used_for_group_equality=True,
        different_mask_groups_merged=False,probability_occupancy_propagated=False,
        new_support_traversals=177,new_forward=0,new_LP=0,new_DP_or_PMF=0,
        new_candidate_parameters=0,new_teacher=0,all_worlds_previously_exposed=True,
        production_NDU=False)
