"""Independent saved-byte/exact-arithmetic audit of four descriptive B49 cases.
No author module imports, model calls, argmax provider, native kernels or value DP.
"""
import collections,gzip,hashlib,json,math,os,pathlib,resource,struct,sys,time,traceback,zipfile
from fractions import Fraction as F
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE=ROOT/'owner_inputs/b49_fixed177_value_preparation'
ARMS=('baseline','direct','bp');LAWS=('independent','learned')
PAIRS=(('direct','baseline'),('bp','baseline'),('direct','bp'))
ONE=1<<1074;WONE=1<<149;DENOM=ONE*WONE
C=collections.Counter()
def need(x,m):
    if not x:raise AssertionError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def save(p,x):
    b=canon(x)+b'\n'
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return dict(bytes=len(b),sha256=sha(b))
def int64(w):
    e=(w>>52)&2047;m=w&((1<<52)-1);need(e!=2047,'finite F64')
    n=m if e==0 else ((1<<52)|m)<<(e-1)
    return -n if w>>63 else n
def ints64(b):return [int64(w) for (w,) in struct.iter_unpack('<Q',b)]
def int32(w):
    e=(w>>23)&255;m=w&((1<<23)-1);need(e!=255,'finite F32')
    n=m if e==0 else ((1<<23)|m)<<(e-1)
    return -n if w>>31 else n
def numeric(x):
    need(type(x) in (float,int),'literal numeric')
    y=float(x);need(type(x)!=int or int(y)==x,'lossless integer literal')
    return F(int64(struct.unpack('<Q',struct.pack('<d',y))[0]),ONE)
def check_packed(got,value):
    need(got['exact']==str(value) and got['float_for_display']==float(value),'exact fraction/display')
def interval_regions(mask,j,c):
    # Independently intersect all score(a)>=score(b), strict when b has earlier index.
    scores={}
    if j is not None:scores[j]=(F(0),c)
    for a,slope in ((4,F(-1)),(5,F(1))):
        if mask[a]:scores[a]=(slope,F(0))
    regions={}
    for a,(sa,ba) in scores.items():
        lo,hi=F(-1),F(1);lc=hc=True
        for b,(sb,bb) in scores.items():
            if a==b:continue
            slope=sa-sb;rhs=bb-ba;closed=b>a
            need(slope!=0,'distinct retained score slopes')
            edge=rhs/slope
            if slope>0:
                if edge>lo:lo,lc=edge,closed
                elif edge==lo:lc=lc and closed
            else:
                if edge<hi:hi,hc=edge,closed
                elif edge==hi:hc=hc and closed
        regions[str(a)]={'lower':str(lo),'upper':str(hi),'lower_closed':lc,'upper_closed':hc,
                         'nonempty_score_relaxation':lo<hi or lo==hi and lc and hc}
    return regions
def contains(r,x):
    lo,hi=F(r['lower']),F(r['upper'])
    return (x>lo or x==lo and r['lower_closed']) and (x<hi or x==hi and r['upper_closed'])

def main():
    cpu=time.process_time();wall=time.monotonic();out=HERE/'execution_v2';out.mkdir();pins=[]
    save(out/'CLAIM.json',dict(key='wsp4f65-b49-four-cases-independent-saved-audit-20261221-v2',
         source_sha256=sha(pathlib.Path(__file__).read_bytes()),automatic_retry=False,Actor_calls=0,DP_calls=0))
    resource.setrlimit(resource.RLIMIT_CPU,(30,31));resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    result={'review_status':'FAIL'}
    def pin(p,h=None,size=None):
        raw=pathlib.Path(p).read_bytes()
        need(h is None or sha(raw)==h,'file hash '+str(p));need(size is None or len(raw)==size,'file size')
        pins.append(dict(path=str(p),bytes=len(raw),sha256=sha(raw)));C['file_pin_checks']+=1;return raw
    try:
        method_raw=pin(BASE/'FOUR_CASE_DIAGNOSTIC_METHOD.json','ea4d1b215b6837ce6237a1433fb6c3f167f1b7f8bb348d3c09d9391b5f73e73f')
        method=json.loads(method_raw)
        pin(BASE/'diagnose_saved_cases_once.py',method['script_sha256'])
        dr=pin(BASE/'four_case_diagnostic_v1/RESULT.json','8296f1c578929913eddaefb8ebaffca867a6007c85d337473754f377394096ec')
        diagnostic=json.loads(dr);claim=json.loads(pin(BASE/'four_case_diagnostic_v1/CLAIM.json'))
        need(claim['key']==method['key'] and claim['method_sha256']==sha(method_raw) and claim['no_automatic_retry'] is True,'one diagnostic claim')
        need(diagnostic['completed'] is True and diagnostic['status']=='COMPLETE_POSTHOC_FOUR_CASE_DIAGNOSTIC'
             and diagnostic['errors']==[] and diagnostic['deployment_admission'] is False
             and diagnostic['original_quality_rejections_retained'] is True
             and diagnostic['selection_is_posthoc_descriptive'] is True,'diagnostic scope/terminal')
        for p in diagnostic['input_pins']:pin(p['path'],p['sha256'],p['bytes'])
        mp=method['main_protocol'];pp=method['main_parent_result']
        p=json.loads(pin(mp['path'],mp['sha256'],mp['bytes']));parent=json.loads(pin(pp['path'],pp['sha256'],pp['bytes']))
        need(parent['scientific_completed'] is True and parent['protocol']==mp,'same complete main run')
        for s in p['source_pins'].values():pin(s['path'],s['sha256'],s['bytes'])
        filemap={x['path']:x for x in parent['files_before_parent_result']}
        need(len(filemap)==len(parent['files_before_parent_result']),'unique main inventory')
        def saved(name):
            item=filemap['worker/'+name]
            return pin(BASE/'execution_v1'/item['path'],item['sha256'],item['bytes'])
        allcases=json.loads(saved('ALL_CASE_COMPARISONS.json'));summary=json.loads(saved('STRATIFIED_VALUE_SUMMARY.json'))
        need(len(allcases)==177 and [x['ordinal'] for x in allcases]==list(range(177)),'all original ordered case summaries')
        by={x['case_id']:x for x in allcases};chosen=set()
        for law in LAWS:
            for aa,bb in PAIRS:
                key=aa+'_minus_'+bb;item=summary['all_exposed_177']['laws'][law][key]
                worstroot=min(allcases,key=lambda x:F(x['values'][law]['pairs'][key]['root_delta']))
                worststate=min(allcases,key=lambda x:F(x['values'][law]['pairs'][key]['worst_delta']))
                need(item['worst_root_case_id']==worstroot['case_id']
                     and item['worst_state_location']=={'case_id':worststate['case_id'],
                       'state_index':worststate['values'][law]['pairs'][key]['worst_state_index']},'all177 extrema tie order')
                chosen.add((worstroot['case_id'],worstroot['root']))
                chosen.add((worststate['case_id'],item['worst_state_location']['state_index']))
        need([list(x) for x in sorted(chosen)]==method['selected_cases'],'exact four-case union rule')
        old_review=pin(ROOT/'pocket4_audit/b49_fixed177_identity_review/execution_v1/INDEPENDENT_REVIEW.json',
             'c9b11e580563852532df6a3e675718deaec1aa942f084aa3d3d1a512ba7462b0')
        identities={x['arm']:x for x in json.loads(old_review)['models']}
        input_paths={'baseline':ROOT/'b49_matched_execution_preparation/inputs/BP4.safetensors',
          'direct':ROOT/'b49_matched_execution_preparation/execution_v1/direct/QUARANTINED_CANDIDATE.safetensors',
          'bp':ROOT/'b49_matched_execution_preparation/execution_v1/bp/QUARANTINED_CANDIDATE.safetensors'}
        weights={}
        for arm in ARMS:
            need(p['models'][arm]['sha256']==identities[arm]['gzip_sha256'],'same independently qualified full model')
            pin(p['models'][arm]['path'],p['models'][arm]['sha256'],p['models'][arm]['bytes'])
            raw=pin(input_paths[arm],identities[arm]['safetensors_sha256'],17592)
            need(struct.unpack_from('<Q',raw)[0]==288,'original four-tensor layout')
            weights[arm]=[int32(w) for (w,) in struct.iter_unpack('<I',raw[17384:17576]+raw[17588:17592])]
            need(len(weights[arm])==49,'complete B49 extraction');C['existing_B49_F32_words_decoded']+=49
        binding=json.loads(pin(p['input_binding']['path'],p['input_binding']['sha256'],p['input_binding']['bytes']))
        pin(p['input_bundle']['path'],p['input_bundle']['sha256'],p['input_bundle']['bytes'])
        inv={x['name']:x for x in binding['inventory']};need(len(inv)==len(binding['inventory']),'unique original bundle inventory')
        z=zipfile.ZipFile(p['input_bundle']['path'])
        def member(name):
            raw=z.read(name);i=inv[name]
            need(len(raw)==i['bytes'] and sha(raw)==i['sha256'],'original member '+name)
            pins.append(dict(archive=p['input_bundle']['path'],member=name,bytes=len(raw),sha256=sha(raw)));return raw
        cases=json.loads(member(binding['cases_pin']['name']))['cases'];original_by={x['case_id']:x for x in cases}
        reports={ (x['case_id'],x['state_index']):x for x in diagnostic['cases'] }
        need(set(reports)==chosen,'complete selected diagnostic records')
        h49_bytes=bytearray();row_bindings=[];case_summaries=[]
        for case,index in sorted(chosen):
            rec=by[case];orig=original_by[case];report=reports[(case,index)]
            need(rec['world_input']==orig['world']==report['world_input'],'same world pin')
            world_raw=member(orig['world']['name'])
            world=json.loads(gzip.decompress(world_raw) if orig['world']['name'].endswith('.gz') else world_raw)
            C['world_JSON_parses']+=1;n=rec['states'];mask=world['masks'][index]
            need(n==len(world['states']) and mask==report['mask'] and world['states'][index]==report['state']
                 and world['public']==report['public'] and 0<=index<n,'world/state identity')
            need(json.loads(pin(BASE/'four_case_diagnostic_v1'/f'{case}_{index}.json'))==report,'individual original case record')
            words={};actions={};objects={};values={};rawrow={}
            for arm in ARMS:
                fr=gzip.decompress(saved(rec['forward'][arm]['path']));need(len(fr)==n*400,'complete original forward extent')
                rawrow[arm]=fr[index*400:(index+1)*400];words[arm]=ints64(rawrow[arm]);C['saved_forward_rows_decoded']+=1
                act=saved(rec['actions'][arm]['path']);need(len(act)==n,'complete action vector');actions[arm]=act[index]
                rank=sorted((a for a in range(6) if mask[a]),key=lambda a:(-words[arm][a],a))
                need(rank[0]==actions[arm]==report['forward'][arm]['action'],'first legal maximum')
                C['saved_row_first_argmax_recomputations']+=1
                fw=report['forward'][arm]
                need(struct.pack('<6d',*fw['q'])==rawrow[arm][:48]
                     and struct.pack('<2d',fw['belief'],fw['logit'])==rawrow[arm][48:64],'saved output fields')
                need(fw['runner_up_action']==(rank[1] if len(rank)>1 else None),'runner-up tie rule')
                if len(rank)>1:check_packed(fw['selection_margin'],F(words[arm][rank[0]]-words[arm][rank[1]],ONE))
                for law in LAWS:
                    objects[arm,law]=json.loads(gzip.decompress(saved(rec['value_artifacts'][law][arm]['path'])));C['saved_value_JSON_parses']+=1
            hr=gzip.decompress(saved(rec['baseline_H48']['path']));need(len(hr)==n*384,'complete observed H48')
            hb=hr[index*384:(index+1)*384]+struct.pack('<d',1.0);h=ints64(hb);h49_bytes.extend(hb);C['saved_H48_rows_decoded']+=1
            row_bindings.append(dict(case_id=case,state_index=index,H49_sha256=sha(hb),H48_source=rec['baseline_H48'],
                                     forward_row_sha256={a:sha(rawrow[a]) for a in ARMS}))
            j=max((a for a in range(4) if mask[a]),key=lambda a:(words['baseline'][a],-a),default=None)
            c=F(words['baseline'][j],ONE) if j is not None else None
            need(report['constant_winner']==j,'constant-score winner')
            if c is not None:check_packed(report['constant_winner_score'],c)
            regions=interval_regions(mask,j,c);need(regions==report['stored_score_regions'],'independent halfspace/tie interval derivation')
            for arm in ARMS:
                need(rawrow[arm][:32]==rawrow['baseline'][:32] and words[arm][4]==-words[arm][5],'fixed constants/opposite terminals')
                need([int(a) for a,r in regions.items() if contains(r,F(words[arm][5],ONE))]==[actions[arm]],'stored output interval')
                C['stored_score_region_checks']+=1
            for aa,bb in PAIRS:
                terms=[h[k]*(weights[aa][k]-weights[bb][k]) for k in range(49)]
                C['exact_H_weight_difference_products']+=49;C['exact_weight_difference_forms']+=1
                known=report['weight_difference_explanation'][aa+'_minus_'+bb]
                total=F(sum(terms),DENOM);observed=F(words[aa][7]-words[bb][7],ONE)
                check_packed(known['exact_linear_difference'],total);check_packed(known['stored_logit_difference'],observed)
                check_packed(known['difference_of_stored_readout_rounding_errors'],observed-total)
                need(known['top10_coordinates']==sorted(range(49),key=lambda k:(-abs(terms[k]),k))[:10],'largest contribution tie order')
                for k,item in enumerate(known['terms']):
                    need(item['coordinate']==k and item['is_bias'] is (k==48)
                         and item['hidden_exact']==str(F(h[k],ONE))
                         and item['weight_change_exact']==str(F(weights[aa][k]-weights[bb][k],WONE)),'exact term identity')
                    check_packed(item['contribution'],F(terms[k],DENOM))
            def value(arm,law,i):
                key=(arm,law,i)
                if key not in values:
                    obj=objects[arm,law]
                    need(obj['case_id']==case and obj['arm']==arm and obj['law']==law and len(obj['values_exact'])==n,'saved V axes')
                    values[key]=F(obj['values_exact'][i]);C['saved_value_Fraction_decodes']+=1
                return values[key]
            safe_sets=[];positive_sets=[];interpretations={}
            for law in LAWS:
                lr=world['raw_laws'][law];vr=report['value_explanation'][law];base=value('baseline',law,index)
                need(vr['stored_reference_posterior']==lr['posterior'][index],'fixed posterior metadata')
                check_packed(vr['baseline_value'],base);edges={};adv={};qref={}
                for action in range(6):
                    if not mask[action]:continue
                    if action in (0,4,5):qref[action]=numeric(lr['terminal_rewards'][index][action])
                    else:
                        rawedges=lr['edges'][index][action-1];need(0<len(rawedges)<=64,'bounded legal original row')
                        decoded=[(numeric(pw),ch,numeric(fee)) for pw,ch,fee in rawedges]
                        need(all(pw>=0 and fee>=0 and type(ch) is int and index<ch<n
                             and world['states'][ch]['tick']==world['states'][index]['tick']+1 for pw,ch,fee in decoded),'DAG child/fee/mass')
                        mass=sum((pw for pw,_,_ in decoded),F(0));need(mass>0,'positive normalization')
                        edges[action]=[(pw/mass,ch,fee) for pw,ch,fee in decoded]
                        qref[action]=sum((pw*(value('baseline',law,ch)-fee) for pw,ch,fee in edges[action]),F(0))
                        C['reference_action_edge_products']+=len(edges[action])
                    adv[action]=qref[action]-base;check_packed(vr['all_legal_action_advantages'][str(action)],adv[action]);C['all_legal_action_advantages']+=1
                need(adv[actions['baseline']]==0,'original baseline Bellman equation');C['baseline_zero_advantage_checks']+=1
                safe_sets.append({a for a,v in adv.items() if v>=0});positive_sets.append({a for a,v in adv.items() if v>0})
                for arm in ARMS:
                    action=actions[arm];future=F(0)
                    if action in edges:
                        future=sum((pw*(value(arm,law,ch)-value('baseline',law,ch)) for pw,ch,_ in edges[action]),F(0));C['selected_future_difference_edge_products']+=len(edges[action])
                    delta=value(arm,law,index)-base;need(delta==adv[action]+future,'saved exact Bellman difference decomposition')
                    item=vr['choices'][arm];need(item['selected_action']==action,'selected choice')
                    for name,v in [('value',value(arm,law,index)),('value_delta',delta),('reference_advantage_of_selected_action',adv[action]),('candidate_future_change',future)]:check_packed(item[name],v)
                    C['exact_value_difference_decompositions']+=1
                interpretations[law]={str(a):str(q) for a,q in qref.items()}
            safe=set.intersection(*safe_sets);positive=set.intersection(*positive_sets)
            need(sorted(safe)==report['joint_nonnegative_reference_advantage_actions']
                 and sorted(positive)==report['joint_strict_positive_reference_advantage_actions'],'both fixed laws intersection')
            need({a:r for a,r in regions.items() if int(a) in safe and r['nonempty_score_relaxation']}==report['joint_safe_score_regions'],'safe score relaxation')
            case_summaries.append(dict(case_id=case,state_index=index,tick=world['states'][index]['tick'],
                actions=actions,constant_winner=j,constant_score=str(c),exact_reference_action_values=interpretations,
                joint_nonnegative_reference_actions=sorted(safe),all_chosen_future_changes_zero=all(F(x['candidate_future_change']['exact'])==0 for v in report['value_explanation'].values() for x in v['choices'].values())))
        z.close()
        expected={'exact_H_weight_difference_products':588,'exact_weight_difference_forms':12,'saved_forward_rows_decoded':12,
                  'saved_H48_rows_decoded':4,'saved_value_JSON_parses':24,'all_legal_action_advantages':34,
                  'reference_action_edge_products':14,'selected_future_difference_edge_products':12,
                  'baseline_zero_advantage_checks':8,'exact_value_difference_decompositions':24,'stored_score_region_checks':12}
        for k,v in expected.items():need(C[k]==v==diagnostic['counts'][k],'actual independent count '+k)
        for k in ('Actor_calls','DP_calls','new_native_head_calls','new_parameter_candidates','solver_calls','training_steps'):need(diagnostic['counts'][k]==0,'zero new author science')
        with (out/'SELECTED_H49_WORDS.private.bin').open('xb') as f:f.write(h49_bytes);f.flush();os.fsync(f.fileno())
        save(out/'SELECTED_SOURCE_ROWS.private.json',row_bindings)
        result.update(review_status='PASS_SAVED_FOUR_CASE_DIAGNOSTIC',original_method_sha256=sha(method_raw),
            original_result_sha256=sha(dr),main_protocol_sha256=mp['sha256'],main_parent_sha256=pp['sha256'],
            all_177_saved_case_summaries_used_for_extreme_selection=True,extreme_selection_is_posthoc_descriptive=True,
            cases=case_summaries,original_diagnostic_CPU_seconds=diagnostic['CPU_seconds'],
            original_diagnostic_wall_seconds=diagnostic['wall_seconds'],
            existing_B49_identity_review_sha256=sha(old_review),
            selected_H49_sha256=sha(h49_bytes),selected_H49_bytes=len(h49_bytes),
            numeric_profile=p['numeric_profile'],
            new_Actor_calls=0,new_DP_calls=0,new_native_head_calls=0,new_solver_calls=0,new_parameter_candidates=0,
            full_models_semantically_reparsed=0,author_scientific_modules_imported=0,
            saved_row_argmax_is_not_new_Actor_or_new_head=True,
            original_full177_main_execution_not_replayed=True,
            full_global_Bellman_table_not_reverified_by_this_local_diagnostic=True,
            local_safe_sets_are_BP4_reference_and_legal_mask_only_not_N1_R3_required_allowed_contract=True,
            score_regions_are_relaxations_not_shared_weight_feasibility=True,
            quality_rejections_unchanged=True,deployment_admission=False,
            prior_independent_attempt='v1 failed while interpreting the first gzip world member as plain JSON, after 101 file checks and 147 stored B-word decodes but before any H-weight product, Actor or DP. CPU .176837954 seconds; original source, CLAIM, failure and tool receipt preserved. v2 fixes only world-container decoding and review key.')
    except BaseException:result['error']=traceback.format_exc()
    finally:
        result.update(independent_counts=dict(C),independent_CPU_seconds=time.process_time()-cpu,
                      independent_wall_seconds=time.monotonic()-wall,timing_excludes_interpreter_startup_and_final_receipt_fsync=True)
        save(out/'VERIFIED_INPUTS.private.json',pins);r=save(out/'INDEPENDENT_REVIEW.json',result)
        print(json.dumps(dict(status=result['review_status'],receipt=r,counts=dict(C),CPU=result['independent_CPU_seconds']),sort_keys=True))
    return 0 if result['review_status'].startswith('PASS') else 1
if __name__=='__main__':sys.exit(main())
