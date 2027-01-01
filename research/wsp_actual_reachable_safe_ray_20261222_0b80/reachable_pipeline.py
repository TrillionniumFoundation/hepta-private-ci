"""Exact candidate-own support along the fixed original147 direction, original177 only."""
from collections import Counter
from fractions import Fraction as F
from affine_regions import UNIT, Interval, normalize, intersect_unions, largest_binary64, encode
from dyadic_direction import words, direction, slopes, construct
from input_io import need, read, unique, expand, pin
from ray_pipeline import bind, manifest, original_terminal, rational
from reachable_regions import solve


def qualified_sources(data, protocol):
    q=data['reachable_qualification'];execution=data['reachable_execution']
    need(q['complete'] is True and q['actual_worlds']==q['actual_checkpoint_reads']==0,
         'completed synthetic-only support qualification')
    need(q['counts']==protocol['reused_reachable_qualification_counts'], 'complete fixed qualification axis')
    for name in ('affine_regions.py','reachable_regions.py'):
        need(q['source_files'][name]==protocol['sources'][name], 'qualified exact interval/support source')
    need(execution['terminal']['exit_code']==0 and execution['terminal']['output']=='', 'original qualification terminal')
    summary=unique(execution['start']['output'].encode())
    need(summary['complete'] is True and summary['counts']==q['counts'] and
         summary['result']=={k:protocol['metadata_inputs']['reachable_qualification'][k] for k in ('bytes','sha256')},
         'original qualification stdout/full result binding')
    old=data['old_proposal_result'];om=manifest(data['old_proposal_manifest'])
    original_terminal(data['old_proposal_H_status'],data['old_proposal_H_log'],'1a29d160b7e-d253-933b',331)
    need(old['complete'] is True and old['worlds']==177 and
         om['RESULT.json']==dict(name='RESULT.json',**{k:protocol['metadata_inputs']['old_proposal_result'][k]
                                                     for k in ('bytes','sha256')}), 'completed all-state proposal binding')
    need(old['synthetic_directional_qualification']==dict(families=40,exact_directional_dot_checks=120,
        parameter_bodies=7,parameter_word_checks=1372,
        reference='direct Fraction multiply/sum and independent full196 parameter coordinate construction'),
        'reused completed exact direction qualification')
    parts=[]
    for row in old['global_regions']:
        need(set(row)=={'lo','hi','left_closed','right_closed'}, 'complete prior interval encoding')
        parts.append(Interval(rational(row['lo']),rational(row['hi']),row['left_closed'],row['right_closed']))
    need(parts==normalize(parts) and any(x.contains(F(0)) for x in parts), 'canonical prior safe set contains parent')
    return old,parts


def nodes_from_case(case, data, parameter, allowed, log, budget):
    refs,n=case['refs'],case['states']
    law=unique(expand(read(refs['law'],allowed,log)))
    gate=unique(expand(read(refs['gate'],allowed,log)))
    hidden=words(expand(read(refs['hidden'],allowed,log)),48*n)
    scores=words(expand(read(refs['scores'],allowed,log)),6*n)
    parent=read(refs['parent'],allowed,log)
    need(law['schema']=='hepta.reward147.own-parent-sparse-export.v1' and law['root']==0 and
         gate['schema']=='hepta.common-eta-all-state-risk-action-gate.v1' and
         all(law[k]==gate[k]==case[k] for k in ('ordinal','case_id','group','split','states')) and
         gate['global_eta']==data['global_eta']['threshold'], 'same frozen original law/gate axis')
    need(gate['sources']['law']==refs['law'] and gate['sources']['parent']==refs['parent'] and
         law['feature_ref']==case['output_name']+'/H48.f64le.gz' and
         law['parent_score_ref']==case['output_name']+'/PARENT_Q6.f64le.gz' and
         len(parent)==len(law['masks'])==len(law['canonical_advantage'])==len(gate['rows'])==
         len(law['normalized_own_edges'])==n, 'complete frozen feature/action/graph axes')
    need(pin(parent)=={k:law['input_roles']['parent_actions'][k] for k in ('bytes','sha256')}, 'parent source identity')
    nodes=[];counts=Counter()
    for i in range(n):
        if i%64==0:budget()
        mask=law['masks'][i];raw=law['normalized_own_edges'][i]
        need(type(mask) is list and len(mask)==6 and all(type(x) is bool for x in mask) and
             mask[0] and mask[4] and mask[5] and type(raw) is list and len(raw)==6, 'six fixed legal action axes')
        legal=[a for a in range(6) if mask[a]];q=[F(x) for x in scores[6*i:6*i+6]]
        need(q[0]==0 and q[4]==-q[5] and -1<=q[4]<=1, 'saved decoder identity')
        chosen=min(legal,key=lambda a:(-q[a],a));need(parent[i]==chosen, 'saved first-index parent winner')
        row=gate['rows'][i];bits=row['joint_safe_bits']
        need(type(bits) is int and 0<bits<64 and bits&(1<<chosen) and
             not bits&~sum(1<<a for a in legal), 'legal joint-safe bits retain parent')
        if row['advantages'] is None:
            need(row['prefix'] is None and bits==1<<chosen, 'unsupported row retains only original parent')
            counts['unreachable_saved_gate_rows']+=1
        else:
            need(len(row['advantages'])==len(law['canonical_advantage'][i])==6, 'complete risk action axis')
            rebuilt=0
            for a in range(6):
                item=row['advantages'][a]
                if not mask[a]:
                    need(item is None, 'no illegal risk tuple');continue
                need(type(item) is list and len(item)==3 and item[0]==law['canonical_advantage'][i][a],
                     'same saved mean advantage')
                mean,risk=rational(item[0]),rational(item[1])
                if mean>=0 and risk<=0:rebuilt|=1<<a
                if a==chosen:need(mean==risk==0, 'zero parent mean and hinge advantage')
            need(rebuilt==bits, 'exact signs reproduce fixed gate')
        successors={}
        for a in range(6):
            if not mask[a]:
                need(raw[a] is None, 'no illegal graph row');continue
            if a in (0,4,5):
                need(raw[a] is None, 'terminal action has no graph edges');successors[a]=();continue
            edges=raw[a];need(type(edges) is list and 1<=len(edges)<=3, 'bounded original continuation row')
            targets=[];mass=F(0)
            for edge in edges:
                need(type(edge) is list and len(edge)==3 and type(edge[1]) is int and i<edge[1]<n,
                     'strict original topological successor')
                probability,fee=rational(edge[0]),rational(edge[2])
                need(0<probability<=1 and fee>=0, 'strict positive original transition and nonnegative fee')
                mass+=probability;need(max(mass.numerator.bit_length(),mass.denominator.bit_length())<=8192,
                                      'bounded normalization intermediate')
                targets.append(edge[1]);counts['normalized_edges']+=1
            need(mass==1, 'exact normalized source row')
            successors[a]=tuple(sorted(set(targets)))
            counts['positive_support_edges']+=len(successors[a]);counts['normalized_rows']+=1
        ds=slopes(hidden[48*i:48*i+48],parameter['blocks'])
        affine={a:(q[a],ds[a-1] if 1<=a<=3 else F(0)) for a in legal}
        safe={a for a in legal if bits&(1<<a)}
        nodes.append(dict(scores=affine,safe=safe,successors=successors))
        counts.update(states=1,legal_actions=len(legal),safe_actions=len(safe),directional_dots=3,integer_multiplications=147)
    return nodes,counts


def run(protocol, allowed, log, writer, budget):
    need(not allowed and not log, 'no prior scientific reads')
    allowed.update(ref['path'] for ref in protocol['metadata_inputs'].values())
    data,cases,bodies=bind(protocol,allowed,log)
    old,old_regions=qualified_sources(data,protocol)
    parent_raw,reference_raw=bodies;parameter=direction(parent_raw,reference_raw)
    need(pin(parent_raw)==data['binding']['parent_body']==old['parent_body'] and
         pin(reference_raw)==data['binding']['reference_body']==old['reference_body'] and
         str(parameter['rho'])==data['binding']['rho_squared_exact'] and
         str(parameter['norm'])==data['binding']['reference_delta_norm_squared'] and
         list(map(str,parameter['delta']))==data['binding']['reference_delta_exact'], 'unchanged exact direction')
    global_parts=[UNIT];totals=Counter();index=[];tightening=[];max_components=0
    for case in cases:
        budget();nodes,counts=nodes_from_case(case,data,parameter,allowed,log,budget)
        solved=solve(nodes,root=0,component_cap=4096,total_component_cap=100000,operation_cap=1000000)
        budget();parts=solved['safe_regions'];before=global_parts
        global_parts=intersect_unions(before,parts)
        need(intersect_unions(global_parts,old_regions)==old_regions and
             any(x.contains(F(0)) for x in global_parts), 'reachable gate retains all previously all-state-safe amplitudes')
        counts.update(interval_operations=solved['interval_operations'],
            winner_halfspace_comparison_upper_bound=solved['winner_halfspace_comparison_upper_bound'],
            retained_support_components=solved['retained_components'])
        need(solved['positive_edges']==counts['positive_support_edges'], 'whole original positive support edge axis')
        max_components=max(max_components,solved['peak_counted_components'])
        record=dict(ordinal=case['ordinal'],case_id=case['case_id'],split=case['split'],counts=dict(counts),
            safe_regions=encode(parts),unsafe_regions=encode(solved['unsafe_regions']),
            global_regions_after=encode(global_parts),peak_counted_components=solved['peak_counted_components'],
            state_support_nonempty=sum(bool(x) for x in solved['reachable_regions']),source_refs=case['refs'])
        index.append(writer.json(case['output_name']+'_REACHABLE_REGIONS.json',record))
        if before!=global_parts:
            tightening.append(dict(ordinal=case['ordinal'],case_id=case['case_id'],before=encode(before),after=encode(global_parts)))
        totals.update(counts);del nodes,solved
    for key,value in dict(states=76984,legal_actions=289166,safe_actions=106996,directional_dots=230952,
                          integer_multiplications=11316648,normalized_edges=83478,normalized_rows=58214).items():
        need(totals[key]==value, 'complete fixed scientific axis '+key)
    need(len(log)==protocol['inputs']['metadata_files']+protocol['inputs']['science_file_reads'] and
         sum(row['bytes'] for row in log)==protocol['inputs']['total_pinned_input_bytes'], 'complete only fixed saved reads')
    alpha=largest_binary64(global_parts);need(alpha is not None, 'known safe parent is representable')
    body,candidate=construct(alpha,parameter,parent_raw,reference_raw)
    candidate['body']=writer.save('PROPOSED_BODY196.f64le',body)
    writer.json('CASE_INDEX.json',index);writer.json('GLOBAL_TIGHTENING.json',tightening)
    return dict(complete=True,worlds=177,counts=dict(totals),global_regions=encode(global_parts),
        old_all_state_regions=encode(old_regions),global_regions_equal_old_all_state=global_parts==old_regions,
        selected=candidate,old_all_state_selected=old['selected'],
        candidate_body_equal_old_all_state=pin(body)=={k:old['selected']['body'][k] for k in ('bytes','sha256')},
        largest_amplitude_increased=F(alpha)>rational(old['selected']['alpha_exact']),
        max_case_counted_components=max_components,parent_body=pin(parent_raw),reference_body=pin(reference_raw),
        actual_BLAS_head_calls=0,Actor=0,hidden_reconstruction=0,value_DP=0,probability_propagation=0,
        PMF=0,LP=0,gradient_steps=0,new_worlds=0,independent_law_reads=0,
        all_worlds_previously_exposed=True,producer_validation_required=True,production_admitted=False,
        scope='Exact affine surrogate with candidate-own positive graph support; one fixed direction, no new behavioral quality measurement.')
