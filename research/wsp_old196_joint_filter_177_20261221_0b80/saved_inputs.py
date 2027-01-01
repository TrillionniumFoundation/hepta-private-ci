"""Two-phase input binding: old action/gate bits first, own evaluation after seal."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from filter_rule import ARMS,need
from saved_io import read,unique,expanded,manifest,identity,pin,completed_h

PARENT='E6_BASELINE'
AXIS=('ordinal','case_id','group','split','states')


def bind(protocol,allowed,log,budget):
    raw={name:read(ref,allowed,log,budget) for name,ref in protocol['metadata_inputs'].items()}
    meta={name:unique(value) for name,value in raw.items()}
    for prefix in ('export','audit'):
        ep=meta[prefix+'_protocol'];er=meta[prefix+'_result']
        need(ep['status']=='FROZEN_REVIEWED_ONCE' and er['complete'] is True and
             er['event']==ep['event'],'completed original metadata')
        old=protocol['predecessors'][prefix]
        completed_h(meta,prefix,raw[prefix+'_protocol'],ep['event'],old['job'],old['request_digest'],old['root'])
    ep,er=meta['export_protocol'],meta['export_result']
    need(er['cases']==177 and er['states']==76984 and tuple(er['arms'])==ARMS and
         er['saved_action_tables_exported']==1416 and er['original305_seal_bound'] is True and
         er['original_parameters_bound'] is True and
         er['original_parent_actions_identical_to_reward_risk_parent'] is True,'original action lineage')
    previous=meta['audit_result'];audit_protocol=meta['audit_protocol']
    need(previous['counts']['worlds']==177 and previous['counts']['states']==76984 and
         previous['counts']['BFS_calls']==2832 and previous['new_value_or_distribution_DP']==0 and
         previous['saved_scalar_counts']['unsupported_rows']==0 and tuple(previous['arms'])==ARMS,
         'complete original flags without newly evaluated policies')
    for name,ref in audit_protocol['metadata_inputs'].items():
        need(ref==protocol['metadata_inputs'][name],'exact predecessor input roles and paths')
    maps={name:manifest(meta[name+'_manifest']) for name in ('export','audit','risk','reward','pmf')}
    for key,kind,name in (
        ('export_result','export','RESULT.json'),('export_models','export','MODEL_IDENTITIES.json'),
        ('export_case_index','export','CASE_INDEX.json'),('audit_result','audit','RESULT.json'),
        ('audit_schema','audit','ARRAY_SCHEMA.json'),('risk_result','risk','RESULT.json'),
        ('risk_case_index','risk','CASE_INDEX.json'),('risk_threshold','risk','GLOBAL_PARENT_THRESHOLD.json'),
        ('reward_case_index','reward','CASE_INDEX.json'),('pmf_result','pmf','RESULT.json'),
        ('pmf_case_index','pmf','CASE_INDEX.json')):
        need(maps[kind][name]==pin(raw[key]),'metadata bound by original manifest: '+key)
    schema=meta['audit_schema']['FLAGS']
    need(schema==dict(shape='[7, states]',arms=list(ARMS),dtype='uint8',bits={
        '0':'legal','1':'A>=0','2':'B<=0','3':'joint_safe','4':'A-5B>=0','5':'A-20B>=0',
        '6':'A-80B>=0','7':'same_parent_action'}),'exact saved construction-bit schema')
    rp,rr=meta['risk_protocol'],meta['risk_result'];pr=meta['pmf_result']
    need(rr['complete'] is True and rr['event']==rp['event'] and rr['statistics']['states']==76984 and
         rr['statistics']['worlds']==177 and rr['new_Actor']==rr['independent_law_reads']==0,
         'complete unchanged nominal risk gate')
    for obj in (ep,er,rp,rr,pr):
        need(identity(obj['metadata_inputs']['reward_manifest'])==pin(raw['reward_manifest']),
             'same canonical own input manifest')
    for obj in (rp,rr,pr):
        need(identity(obj['metadata_inputs']['reward_case_index'])==pin(raw['reward_case_index']),
             'same canonical own ordered case axis')
    for obj in (rp,rr):
        for key in ('pmf_result','pmf_case_index','pmf_manifest'):
            need(identity(obj['metadata_inputs'][key])==pin(raw[key]),'same original gate parent PMF identity')
    threshold=meta['risk_threshold']
    need(threshold['parent_optimal_threshold_confirmed'] is True and threshold['tail_mass']=='1/20' and
         threshold['uniform_world_weight']=='1/177' and threshold['threshold']==protocol['fixed_eta']==
         rr['common_parent_optimal_eta']==previous['common_eta'],'same fixed parent-optimal threshold')
    need(pr['complete'] is True and pr['cases']==177 and pr['states']==76984 and
         pr['selected_role']=='e6_learned_pmf' and pr['selected_members_decoded']==177 and
         pr['original_payoff_strings_preserved'] is True,'complete saved parent PMF export')
    for key in ('independent_members_decoded','candidate_members_decoded','joint_C_members_decoded',
                'r3_members_decoded','world_or_graph_members_decoded','new_model_forwards','new_DP',
                'new_LP','new_PMF','new_mean_or_CVaR_computations'):
        need(pr[key]==0,'saved parent PMF role boundary')
    models=meta['export_models']
    need(models['parent']==ep['parent_model'] and set(models['arms'])==set(ARMS) and
         models['parameter_payloads_read'] is False and models['head_or_model_execution'] is False,
         'old model identities without parameter payloads')
    axes=[meta[k] for k in ('export_case_index','risk_case_index','reward_case_index','pmf_case_index')]
    need(all(type(x) is list and len(x)==177 for x in axes),'four complete original world axes')
    cases=[]
    for ordinal,(old,risk,own,pmf) in enumerate(zip(*axes)):
        budget();prefix=f'development_{ordinal:03d}';n=old['states']
        need(old['ordinal']==ordinal and old['output_name']==prefix and old['group']=='development177' and
             type(n) is int and 0<n<=5461 and all(old[k]==risk[k] for k in ('ordinal','case_id','split','states'))
             and all(old[k]==pmf[k] for k in AXIS),'same ordered case identity')
        need(own['name']==prefix+'/OWN_SAFE_INPUTS.json.gz' and identity(own)==maps['reward'][own['name']] and
             pmf['reward177_input']==own,'same unopened original own-law source')
        gate_name=prefix+'_RISK_GATE.json.gz';flag_name=prefix+'_FLAGS.u8'
        need(old['risk_gate_reference']==risk['output'] and risk['output']['name']==gate_name and
             identity(risk['output'])==maps['risk'][gate_name] and
             maps['audit'][flag_name]['bytes']==7*n,'exact fixed gate and saved flags')
        refs={}
        need(set(old['actions'])==set(old['original_action_assets'])=={PARENT,*ARMS},'complete original eight arms')
        for arm in (PARENT,*ARMS):
            row=old['actions'][arm];name=prefix+'_'+arm+'_ACTIONS.u8'
            need(row['name']==name and identity(row)==maps['export'][name]==
                 identity(old['original_action_assets'][arm]) and row['bytes']==n,'original action bytes')
            refs[arm]=dict(path=str(Path(protocol['action_root'])/name),**identity(row))
            allowed.add(refs[arm]['path'])
        need(identity(refs[PARENT])==maps['reward'][prefix+'/PARENT_ACTIONS.u8'],'parent action exact binding')
        refs['flags']=dict(path=str(Path(protocol['audit_root'])/flag_name),**maps['audit'][flag_name])
        allowed.add(refs['flags']['path'])
        need(pmf['payoff']['name']==prefix+'_PAYOFF.json' and
             identity(pmf['payoff'])==maps['pmf'][pmf['payoff']['name']],'exact unopened parent PMF')
        refs['own']=dict(path=str(Path(protocol['reward_root'])/own['name']),**identity(own))
        refs['risk']=dict(path=str(Path(protocol['risk_root'])/gate_name),**identity(risk['output']))
        refs['pmf']=dict(path=str(Path(protocol['pmf_root'])/pmf['payoff']['name']),**identity(pmf['payoff']))
        cases.append({k:old[k] for k in (*AXIS,'output_name')}|dict(refs=refs,reward177_input=own))
    need(sum(x['states'] for x in cases)==76984 and len({x['case_id'] for x in cases})==177 and
         Counter(x['split'] for x in cases)==dict(old=1,train=16,validation=16,iid=72,ood=72),
         'complete fixed development177 split axis')
    for role in ('own','risk','pmf'):
        need(all(c['refs'][role]['path'] not in allowed for c in cases),'evaluation payload still closed')
    return cases,models,previous,threshold


def load_evaluation(case,actions,protocol,allowed,log,budget,counts,ar):
    own=unique(expanded(read(case['refs']['own'],allowed,log,budget),counts))
    risk=unique(expanded(read(case['refs']['risk'],allowed,log,budget),counts))
    saved=unique(read(case['refs']['pmf'],allowed,log,budget));n=case['states'];parent=actions[PARENT]
    need(own['schema']=='hepta.reward147.own-parent-sparse-export.v1' and own['root']==0 and
         risk['schema']=='hepta.common-eta-all-state-risk-action-gate.v1' and
         saved['schema']=='hepta.saved-e6-own-root-payoff.v1' and
         all(own[k]==risk[k]==saved[k]==case[k] for k in AXIS),'same own/risk/PMF identity')
    need(identity(own['input_roles']['parent_actions'])==identity(case['refs'][PARENT]) and
         identity(risk['sources']['parent'])==identity(case['refs'][PARENT]) and
         risk['sources']['law']==case['refs']['own'] and risk['sources']['payoff']==case['refs']['pmf'] and
         saved['reward177_input']==case['reward177_input'] and saved['source']['role']=='e6_learned_pmf' and
         saved['numeric_semantics_recomputed'] is False,'exact saved evaluation source closure')
    need(risk['global_eta']==protocol['fixed_eta'] and risk['tail_mass']=='1/20' and
         risk['advantage_tuple_order']==['exact_parent_mean_advantage','maximum_hinge_advantage',
                                        'prefix_cost_attaining_maximum'],'unchanged risk scalar definition')
    fields=('masks','normalized_own_edges','canonical_parent_values','own_posterior_exact','canonical_advantage')
    need(all(type(own[k]) is list and len(own[k])==n for k in fields) and
         type(risk['rows']) is list and len(risk['rows'])==n,'complete original state axes')
    edges=[];posterior=[];aa=[];bb=[];intervals=[]
    for i,(mask,raw,gate) in enumerate(zip(own['masks'],own['normalized_own_edges'],risk['rows'])):
        ar.budget()
        need(type(mask) is list and len(mask)==6 and all(type(x) is bool for x in mask) and
             mask[0] and mask[4] and mask[5] and all(len(v)==n and v[i]<6 and mask[v[i]] for v in actions.values()),
             'same legal masks and original saved actions')
        need(type(raw) is list and len(raw)==6 and type(gate['advantages']) is list and
             len(gate['advantages'])==6 and type(own['canonical_advantage'][i]) is list and
             len(own['canonical_advantage'][i])==6 and type(gate['prefix']) is list and
             len(gate['prefix'])==2,'complete supported risk row')
        low,high=map(ar.parse,gate['prefix']);need(0<=low<=high,'saved nonnegative fee envelope')
        intervals.append((low,high));p=ar.parse(own['own_posterior_exact'][i])
        need(0<=p<=1,'own posterior range');posterior.append(p)
        decoded=[];arow=[];brow=[];expected_bits=0
        for action,legal in enumerate(mask):
            pair=gate['advantages'][action]
            if not legal:
                need(raw[action] is None and pair is None and own['canonical_advantage'][i][action] is None,
                     'no illegal action record')
                decoded.append(None);arow.append(None);brow.append(None);continue
            need(type(pair) is list and len(pair)==3,'saved A/B/maximizer tuple')
            a,b,at=map(ar.parse,pair)
            need(a==ar.parse(own['canonical_advantage'][i][action]) and low<=at<=high,
                 'same canonical mean advantage and in-interval B witness')
            arow.append(a);brow.append(b);expected_bits|=(1<<action) if a>=0 and b<=0 else 0
            counts['legal_actions']+=1
            if action in (0,4,5):
                need(raw[action] is None,'terminal has no continuation edges');decoded.append(None);continue
            row=raw[action];need(type(row) is list and 1<=len(row)<=3,'original ternary continuation row')
            out=[]
            for edge in row:
                need(type(edge) is list and len(edge)==3 and type(edge[1]) is int and i<edge[1]<n,
                     'strict saved DAG successor')
                probability,fee=ar.parse(edge[0]),ar.parse(edge[2])
                need(0<probability<=1 and fee>=0,'same original strictly positive probability and fee')
                out.append((probability,edge[1],fee));counts['normalized_edges']+=1
            need(ar.total(x[0] for x in out)==1,'exact normalized stored row')
            decoded.append(out);counts['normalized_rows']+=1
        need(type(gate['joint_safe_bits']) is int and gate['joint_safe_bits']==expected_bits and
             arow[parent[i]]==brow[parent[i]]==0 and expected_bits&(1<<parent[i]),
             'complete original joint gate and zero parent anchor')
        edges.append(decoded);aa.append(arow);bb.append(brow);counts['parent_anchors']+=1
    need(counts['legal_actions']<=289166 and counts['normalized_edges']<=83478 and
         counts['normalized_rows']<=58214 and counts['parent_anchors']<=76984,'fixed total graph axis')
    law=dict(n=n,masks=own['masks'],edges=edges,posterior=posterior,A=aa,B=bb,intervals=intervals,
        parent_root_value=ar.parse(own['canonical_parent_values'][0]))
    atoms=saved['payoff'];need(type(atoms) is list and 1<=len(atoms)<=54,'original parent binary payoff support')
    parent_pmf={}
    for atom in atoms:
        loss=-ar.parse(atom['payoff']);mass=ar.parse(atom['mass'])
        need(mass>0 and loss not in parent_pmf,'unique positive original payoff atom');parent_pmf[loss]=mass
    need(ar.total(parent_pmf.values())==1,'original exact probability one')
    return law,risk['rows'],parent_pmf
