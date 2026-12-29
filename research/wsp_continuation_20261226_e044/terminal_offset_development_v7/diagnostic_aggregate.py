"""No-Actor whole-cohort aggregation of six completed diagnostic blocks."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import argparse,gzip,json,os,resource,sys,time,zipfile
from diagnostic_common import authorize,checked,runtime_check,pin,canonical,decode_pmf,support

def run(args):
    start=time.monotonic();cpu=time.process_time();p,protocol=authorize(args.protocol,args.authority)
    runtime=runtime_check(p);root=Path(args.run_root);groups={'train':[],'selection':[]};counts=Counter();blocks=[]
    sys.path.insert(0,p['inherited_source_root']);import baseline_certificate as cert
    publics={'train':json.loads(checked(p['inputs']['TRAIN_PUBLICS.json'])),
             'selection':json.loads(checked(p['inputs']['SELECTION_PUBLICS.json']))}
    for block in p['worker_blocks']:
        path=root/block['id']/'OUTPUTS.private.zip';blob=path.read_bytes()
        if len(blob)>p['caps']['worker_zip_bytes']:raise ValueError('block cap')
        with zipfile.ZipFile(path) as z:
            if set(z.namelist())!={'RESULT.json','WORLDS.private.json.gz','PHYSICAL_WORDS.private.json.gz'}:raise ValueError('members')
            receipt=json.loads(z.read('RESULT.json'))
            if not receipt['completed'] or receipt['block']!=block or receipt['protocol']!=pin(protocol):raise ValueError('block receipt')
            if receipt['runtime']!=runtime:raise ValueError('block runtime')
            for name,identity in receipt['members'].items():
                if pin(z.read(name))!=identity:raise ValueError('member identity')
            worlds=json.loads(gzip.decompress(z.read('WORLDS.private.json.gz')))
            physical=json.loads(gzip.decompress(z.read('PHYSICAL_WORDS.private.json.gz')))
        if [w['world'] for w in worlds]!=list(range(block['start'],block['stop'])):raise ValueError('world order')
        if [w['world'] for w in physical]!=[w['world'] for w in worlds]:raise ValueError('physical order')
        for row,words in zip(worlds,physical):
            wi=row['world'];expected=next(x for x in p['world_records'] if x['cohort']==block['cohort'] and x['index']==wi)
            if row['public_sha256']!=pin(canonical(publics[block['cohort']][wi]))['sha256']:raise ValueError('public identity')
            if len(words['records'])!=row['physical_states'] or row['augmented_states']!=expected['expected_augmented_states']:raise ValueError('state counts')
            if pin(canonical(row['PMFs']['e6']))!=expected['e6_PMF']:raise ValueError('saved baseline PMF identity')
            for label,actions in row['actions'].items():
                raw=bytes.fromhex(actions['hex'])
                if pin(raw)!={k:actions[k] for k in ('bytes','sha256')}:raise ValueError('action bytes')
                if label=='e6' and pin(raw)!=expected['e6_actions']:raise ValueError('saved baseline actions')
        if receipt['counts']['original_Actor_calls']>block['Actor_call_cap']:raise ValueError('Actor cap')
        if receipt['counts']['baseline_action_and_exact_PMF_matches']!=8:raise ValueError('bridge count')
        counts.update(receipt['counts']);groups[block['cohort']].extend(worlds)
        blocks.append({'id':block['id'],'archive':pin(blob),'reported_CPU_seconds':receipt['CPU_seconds'],
                       'worker_peak_RSS_KiB_at_receipt':receipt['peak_RSS_KiB_at_receipt']})
    if counts['original_Actor_calls']!=p['calls']['expected_original_Actor_calls']:raise ValueError('total physical forward count')
    if counts['existing_world_graph_reconstructions']!=48:raise ValueError('reconstruction count')
    labels=['e6','offset_eta_0','offset_eta_1','offset_eta_original_train'];result={}
    old_compiled=json.loads(checked(p['inputs']['COMPILED.json']))
    old_seal=json.loads(checked(p['inputs']['CANDIDATES_SEALED.json']))
    for cohort,rows in groups.items():
        if len(rows)!=(32 if cohort=='train' else 16):raise ValueError('cohort count')
        old_eta=F(p['baseline_gate_eta'][cohort]);n=len(rows)
        pools={label:cert.pool([decode_pmf(row['PMFs'][label]) for row in rows]) for label in labels}
        values={label:cert.metrics(pool,old_eta) for label,pool in pools.items()}
        expected=old_compiled['baseline_metrics'] if cohort=='train' else old_seal['summaries']['e6']['baseline']
        for key in ('J','mean','calls','cvar','optimal_eta'):
            if values['e6'][key]!=F(expected[key]):raise ValueError('whole-cohort baseline '+key)
        matrix={};effect_sums={};structural=Counter();belief={};references={}
        for row in rows:
            structural.update(row['original_structural_counts'])
            structural['roots_with_STOP_excluded']+=row['original_root_STOP_excluded']
            for key,v in row['baseline_occupancy_belief'].items():belief[key]=belief.get(key,F(0))+F(v)/n
        for label in labels:
            matrix[label]={}
            for eta_text in p['program_eta_menu']:
                eta=F(eta_text);gain=sum((F(row['certificates'][label][eta_text]['support_gain']) for row in rows),F(0))/n
                before=support(cert,pools['e6'],eta);after=support(cert,pools[label],eta)
                if gain!=after-before:raise AssertionError('pooled support identity')
                baseline_gap=values['e6']['J']-before;candidate_gap=values[label]['J']-after
                actual=values[label]['J']-values['e6']['J'];lower=gain-baseline_gap
                if min(baseline_gap,candidate_gap)<0 or actual!=lower+candidate_gap:raise AssertionError('eta gap identity')
                matrix[label][eta_text]={'support_gain':gain,'baseline_eta_gap':baseline_gap,'candidate_eta_gap':candidate_gap,
                    'J_gain_lower_bound':lower,'actual_J_gain':actual,'global_gap_gate_nonnegative':lower>=0,
                    'global_gap_gate_strict':lower>0,
                    'unsafe_all_states':sum(row['certificates'][label][eta_text]['unsafe_all_states'] for row in rows),
                    'unsafe_candidate_reachable_states':sum(row['certificates'][label][eta_text]['unsafe_candidate_reachable_states'] for row in rows)}
            if label!='e6':
                c=Counter();transition=[[0]*6 for _ in range(6)];oldvis=newvis=F(0);root_changes=0
                for row in rows:
                    e=row['effects'][label];c.update(e['counts']);root_changes+=e['root_old']!=e['root_new']
                    oldvis+=F(e['original_expected_changed_state_visits'])/n;newvis+=F(e['candidate_expected_changed_state_visits'])/n
                    for i in range(6):
                        for j in range(6):transition[i][j]+=e['augmented_action_transition_counts'][i][j]
                effect_sums[label]={'counts':dict(c),'augmented_transition_counts':transition,'root_changes':root_changes,
                    'original_expected_changed_state_visits':oldvis,'candidate_expected_changed_state_visits':newvis,
                    'mechanism_classification':{'positive_occupancy_action_change':oldvis>0 or newvis>0,
                                                'development_J_gain':values[label]['J']>values['e6']['J']}}
        for eta in p['program_eta_menu']:
            c=Counter();mass=F(0)
            for row in rows:
                r=row['true_terminal_reference'][eta];c.update(r['counts']);mass+=F(r['original_expected_STOP_terminal_optimal_visits'])/n
            references[eta]={'counts':dict(c),'original_expected_STOP_terminal_optimal_visits':mass}
        result[cohort]={'pooled_metrics':values,'eta_gate_matrix':matrix,'effects':effect_sums,
                        'original_structural_counts':dict(structural),'baseline_occupancy_belief':belief,'true_terminal_reference':references}
    out={'schema':'hepta-terminal-development-complete-result','completed':True,'protocol':pin(protocol),'runtime':runtime,
         'blocks':blocks,'counts':dict(counts),'cohorts':result,'new_public_draws':0,'new_fits':0,'checkpoint_edits':0,
         'eta_winner_selected':False,'generalization_claim':False,'production_adoption':False,
         'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,
         'peak_RSS_KiB_at_receipt':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
         'RSS_scope':'own Linux peak before summary serialization; parent records cumulative child peak after exit'}
    raw=canonical(out);target=Path(args.output)/'RESULT.json'
    if len(raw)>2<<20:raise ValueError('summary output cap')
    with target.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({'completed':True,'result':pin(raw),'counts':dict(counts)}),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('protocol','authority','run-root','output'):parser.add_argument('--'+name,required=True)
    run(parser.parse_args())
