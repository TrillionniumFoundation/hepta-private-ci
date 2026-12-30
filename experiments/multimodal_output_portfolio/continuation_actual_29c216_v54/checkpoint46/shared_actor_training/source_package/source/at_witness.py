"""Original risk constructor, three separate child tables and the original gate."""
from fractions import Fraction as F
import at_contract as C
from wa_io import need,pin,parse
from wa_graph import rat,ivwire
from wa_risk import Work
from at_policy import predictions
from at_gate import run_gate

def evaluate(pack,base_weights,trial_weights,label,store,check):
    er,ex,graph,view,teacher,checked,_labels=pack
    baseline=predictions(view,base_weights);proposal=predictions(view,trial_weights)
    actor={'schema':C.PROFILE+'.actor-records','evaluation':label,'visible_graph':er['visible_graph'],
           'baseline':baseline,'proposal':proposal,'reads_teacher_reward_p_or_future_children':False}
    manifest={'schema':C.PROFILE+'.actor-parameters','evaluation':label,
        'source_manifest':pin((C.ROOT/'SOURCE_MANIFEST.json').read_bytes()),
        'baseline':base_weights,'proposal':trial_weights,'same_parameters_at_all_rows_and_nodes':True,
        'features':parse((C.PARENT/'data/VISIBLE_FEATURE_CONTRACT.json').read_bytes()),
        'online_integration_or_generalization_qualified':False}
    prefix='evaluations/'+label;store.obj(prefix+'/ACTOR.json',actor);store.obj(prefix+'/PARAMETERS.json',manifest)
    work=Work(check);rows=[];roots={t:[] for t in ('baseline','proposal','optimal')}
    for i,(nodes,actions,fees,order) in enumerate(checked):
        old={n['key']:n for n in teacher['rows'][i]['nodes']};tables={t:{} for t in roots};out={}
        for key in order:
            check();n=nodes[key];aa=actions[key];d=F(1,2000) if n['remaining_flows'] else F(0)
            entry=F(0) if n['entry_paid'] else F(1,2000)
            record={k:v for k,v in n.items() if k!='physical_ticks'};record['tables']={}
            for t in tables:
                qs={};proofs={}
                for a in aa:
                    if a=='stop':v=rat(n['hard'])-fees['emit'];qs[a]=work.outward(v,v)
                    elif a=='reset':
                        lo,hi=tables[t][n['children'][a][0]];qs[a]=work.outward(lo-F(1,2000),hi-F(1,2000))
                    else:
                        kids=[tables[t][k] for k in n['children'][a]]
                        r,proofs[a]=work.enclosure(tuple(rat(p) for p in n['p']),kids,F(1,4),F(1,2))
                        qs[a]=work.outward(F(4,5)*(r[0]-fees['flow'])-entry,F(4,5)*(r[1]-fees['flow'])-entry)
                if t=='optimal':
                    value=work.box(work.outward(max(v[0] for v in qs.values())-d,max(v[1] for v in qs.values())-d))
                    tr={'value':ivwire(value),'risk':proofs}
                    need(tr['value']==old[key]['optimal_envelope']['value'],'Full-action envelope, never own-policy upper')
                else:
                    pred=(baseline if t=='baseline' else proposal)[i]['nodes'][key];a=pred['choice']
                    value=work.box(work.outward(qs[a][0]-d,qs[a][1]-d));tr={'choice':a,'value':ivwire(value),'risk':proofs}
                tables[t][key]=value;record['tables'][t]=tr
            pred=proposal[i]['nodes'][key];record['visible_feature_hex']=pred['visible_feature_hex']
            record['critic_Q']=pred['scores'];out[key]=record
        rows.append({'index':i,'fees':graph['rows'][i]['fees'],'nodes':[out[n['key']] for n in graph['rows'][i]['nodes']]})
        for t in tables:
            lo,hi=tables[t]['root'];roots[t].append(work.box(work.outward(lo-fees['root'],hi-fees['root'])))
    initial={}
    for t in tables:
        v,proof=work.enclosure((F(1,2),F(1,2)),roots[t],F(1,2),F(1,4));initial[t]={'value':ivwire(v),'risk':proof}
    need(initial['optimal']['value']==teacher['all_original_comparisons']['dynamic']['value']['measures']['mu']['optimal_envelope']['value'],
         'Same original fixed-mu optimal envelope')
    prereq={k:{'path':'extract/evidence/'+k+'.json',**p} for k,p in er['gate_originals'].items()}
    prereq['visible_feature_contract']={'path':'VISIBLE_FEATURE_CONTRACT.json',**store.files['VISIBLE_FEATURE_CONTRACT.json']}
    prereq['actor_source_and_parameter_manifest']={'path':prefix+'/PARAMETERS.json',**store.files[prefix+'/PARAMETERS.json']}
    prereq['actor_inference_saved_records']={'path':prefix+'/ACTOR.json',**store.files[prefix+'/ACTOR.json']}
    gate={'schema':'ndu.shared-actor.saved-interval-gate.input.v1','source_manifest_sha256':C.DS_MF,
          'prerequisites':prereq,'rows':rows,'initial':initial}
    store.obj(prefix+'/GATE_INPUT.json',gate);store.obj(prefix+'/COUNTS.json',work.counts())
    actual,process=run_gate(store,prefix+'/gate',store.root/prefix/'GATE_INPUT.json',store.root,check)
    need(actual['initial']=={t:initial[t]['value'] for t in initial},'Independent gate agrees with all own-policy intervals')
    summary={'schema':C.PROFILE+'.evaluation','label':label,'parameters':store.files[prefix+'/PARAMETERS.json'],
        'actor':store.files[prefix+'/ACTOR.json'],'gate_input':store.files[prefix+'/GATE_INPUT.json'],
        'gate_result':process['result'],'gate_process':store.files[prefix+'/gate/PROCESS.json'],
        'initial':actual['initial'],'counts':work.counts(),'same_origin_for_both_candidates':True,
        'all_new_witness_risk_arithmetic_independently_checked':True}
    store.obj(prefix+'/EVALUATION.json',summary);return summary
