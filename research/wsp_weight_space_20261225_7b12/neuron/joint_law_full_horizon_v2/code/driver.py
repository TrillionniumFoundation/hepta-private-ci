"""One full-horizon two-law experiment with complete local exact certificates."""
from collections import defaultdict
from fractions import Fraction as F
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import codec
import data
from durable import Evidence,atomic,json_bytes,pin
from hull_core import Compiler,action_at,partition
from local_certificate import Verifier
from frozen_policy import FrozenHeads
from pmf import Replay,mix,metrics
from reference import Reference
import qualify_local_certificate
import reused_head


def main(folder):
    assert __debug__ and sys.version_info >= (3,11)
    sys.set_int_max_str_digits(30000)
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(180,190))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    if hasattr(os,'sched_getaffinity'):
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    def deadline(signum,frame):
        raise TimeoutError('FROZEN_FULL_HORIZON_DEADLINE')
    signal.signal(signal.SIGXCPU,deadline)
    signal.signal(signal.SIGALRM,deadline)
    signal.alarm(225)
    begin_cpu,begin_wall=time.process_time(),time.perf_counter()
    root=Path(folder)
    state={'schema':'joint-law-full-horizon-study-v1','completed':False,
        'phase':'INITIALIZING','active_operation':None,'active_node_operation':None,
        'active_Bayes_query':None,'input_counts':{},'counts':{},'costs':[],
        'nodes_saved':[],'Bayes_queries_saved':0,'profiles':[],
        'new_worlds':0,'original_Actor_forwards':0,'gradient_updates':0,
        'weight_updates':0,'new_physical_kernel_construction':0,'fresh_entropy_draws':0,
        'secondary_is_exposed_planning_input':True,'global_quality_claim':False}
    writer=None;serial=0;current_phase=None;current_start=None
    def flush():
        state['CPU_seconds_so_far']=time.process_time()-begin_cpu
        state['wall_seconds_so_far']=time.perf_counter()-begin_wall
        state['maximum_RSS_bytes_so_far']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        if writer is not None:state['evidence']=writer.inventory()
        body=json_bytes(state);assert len(body)<=512*1024
        atomic(Path('SUMMARY.json'),body)
    def phase(name,bounds):
        nonlocal serial,current_phase,current_start
        if current_phase is not None:
            state['costs'].append({'phase':current_phase,'completed':True,
                'CPU_seconds':time.process_time()-current_start[0],
                'wall_seconds':time.perf_counter()-current_start[1]})
        serial+=1;state['phase']=name;state['active_operation']=bounds
        writer.add('PHASE_'+str(serial).zfill(3)+'_INTENT.json',json_bytes({
            'phase':name,'unfinished_bounds':bounds,'known_counts':state['counts']}))
        flush();current_phase=name;current_start=(time.process_time(),time.perf_counter())
    try:
        writer=Evidence(Path('.'));flush()
        bindings=json.loads((root/'SOURCE_BINDINGS.json').read_bytes())
        for name,expected in bindings['files'].items():
            assert pin((root/name).read_bytes())==expected
        protocol=json.loads((root/'PROTOCOL.json').read_bytes())
        assert protocol['request_id']=='wsp25-7b12-joint-law-full-horizon-v2'
        state['source_bindings']=pin((root/'SOURCE_BINDINGS.json').read_bytes())
        state['protocol']=pin((root/'PROTOCOL.json').read_bytes())
        state['environment']={'Python':sys.version,'byteorder':sys.byteorder,
            'affinity':sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None}
        writer.add('SOURCE_BINDINGS.json',(root/'SOURCE_BINDINGS.json').read_bytes())
        writer.add('PROTOCOL.json',(root/'PROTOCOL.json').read_bytes())
        phase('SYNTHETIC_LOCAL_CERTIFICATE_QUALIFICATION',{'actual_value_DPs':[0,0],
            'synthetic_graph_fixtures':[0,6],'unreturned_synthetic_work':'UNKNOWN'})
        qualification=qualify_local_certificate.run()
        assert qualification['passed'] and len(qualification['graph_fixtures'])==6
        assert len(qualification['rejected_invalid_certificates'])==6
        state['qualification_artifact']=codec.store_document(writer,'QUALIFICATION',qualification)
        state['synthetic_qualification_completed']=True
        phase('ORIGINAL_INPUT_AND_REUSED_HEAD',{'paired_graph_nodes':[0,396],
            'reused_heads':[0,1],'new_value_DPs':[0,0]})
        inputs=json.loads((root/'INPUT_PINS.json').read_bytes())
        old_protocol=json.loads((root/'OLD_INPUT_PROTOCOL.json').read_bytes())
        input_counts=defaultdict(int);state['input_counts']=input_counts
        laws,correction=data.load(root/'inputs',inputs['files'],old_protocol,input_counts)
        provenance=json.loads((root/'REUSE_NODE066_PROVENANCE.json').read_bytes())
        reused,reuse_receipt=reused_head.load(root/'inputs/reuse_node66',provenance,inputs['files'])
        assert set(reused['actions'])==set(laws[0][66]['legal'])
        state['reuse_artifact']=codec.store_document(writer,'REUSED_NODE066',reuse_receipt)
        state['input_artifact']=codec.store_document(writer,'INPUT_VALIDATION',{
            'pins':inputs,'counts':dict(input_counts),'secondary_raw_row_correction':correction,
            'reuse_provenance':provenance,'physical_fee_only_in_terminal':True})
        eta=F(84307385024375687,72057594037927936);cost=F(1,100)
        compile_counts=defaultdict(int);certificate_counts=defaultdict(int)
        state['counts']['compiler']=compile_counts;state['counts']['certificate']=certificate_counts
        phase('COMPLETE_NODE_TABLE_AND_BELLMAN_CERTIFICATES',{'new_node_heads':[0,395],
            'reused_node_heads':[1,1],'all_node_certificates':[0,396],
            'compiler_checked_scalars':[0,2000000],'certificate_checked_scalars':[0,4000000]})
        compiler=Compiler(laws,eta,cost,compile_counts)
        compiler.cache[(66,2)]=reused
        verifier=Verifier(laws,eta,cost,certificate_counts)
        table_records=[]
        for index in range(395,-1,-1):
            depth=6-laws[0][index]['tick']
            state['active_node_operation']={'node':index,'depth':depth,
                'new_head_bound':[0,0] if index==66 else [0,1],
                'certificate_bound':[0,1],'complete_document_bound':[0,1]}
            flush()
            heads=compiler.compile(index,depth)
            certificate=verifier.verify_node(index,depth,heads)
            name='NODE_'+str(index).zfill(3)
            record=codec.store_document(writer,name,{'node':index,'depth':depth,
                'heads':heads,'certificate':certificate,'reused_prior_head':index==66})
            table_records.append({'node':index,'depth':depth,'record':record})
            state['nodes_saved'].append(index);state['active_node_operation']=None;flush()
        expected={(i,6-row['tick']) for i,row in enumerate(laws[0])}
        assert set(compiler.cache)==set(verifier.verified)==expected
        assert compile_counts['compiler_nodes_completed']==395
        assert certificate_counts['certificate_nodes_completed']==396
        writer.add('COMPLETE_TABLE_INDEX.json',json_bytes({'nodes':table_records,
            'source_bindings':state['source_bindings'],'protocol':state['protocol'],
            'all_396_required':True,'unknown_or_missing_node_rejects_policy_use':True}))
        policy_counts=defaultdict(int);state['counts']['policy']=policy_counts
        policy=FrozenHeads(laws,compiler.cache,policy_counts)
        assert len(policy.cache)==396
        compiler.cache.clear();verifier.verified.clear()
        del compiler,verifier
        phase('ROOT_ALL_PRIOR_PARTITION',{'root_partition_points':[0,385],
            'root_intervals':[0,384],'value_DP_calls':[0,0]})
        heads=policy.compile(0,6)
        pieces=partition(policy.algebra,heads)
        for label,rows in (('POINTS',pieces['points']),('INTERVALS',pieces['open_intervals'])):
            for first in range(0,len(rows),16):
                codec.store_document(writer,'PARTITION_'+label+'_'+str(first).zfill(4),
                                     {'first':first,'rows':rows[first:first+16]})
        state['partition']={'points':len(pieces['points']),'open_intervals':len(pieces['open_intervals'])}
        query_points={F(0),F(1,2),F(1)}
        query_points.update(row['theta'] for row in pieces['points'])
        query_points.update((row['low']+row['high'])/2 for row in pieces['open_intervals'])
        assert len(query_points)<=769
        bayes_counts=defaultdict(int);state['counts']['Bayes']=bayes_counts
        phase('INDEPENDENT_NORMALIZED_BAYES',{'root_queries':[0,769],
            'per_root_query_structural_node_visits':[0,480],
            'per_root_query_cache_entries':[0,512],
            'total_checked_reference_scalars':[0,2000000]})
        for number,theta in enumerate(sorted(query_points)):
            state['active_Bayes_query']={'ordinal':number,'unreturned_node_visit_bound':[0,480]}
            flush()
            reference=Reference(laws,eta,cost,bayes_counts)
            normalized=reference.bayes(0,6,theta)
            action,scores=action_at(policy.algebra,heads,theta)
            assert scores==normalized
            assert action==min(a for a in normalized if normalized[a]==max(normalized.values()))
            assert len(reference.bayes_cache)<=480
            bayes_counts['root_queries_completed']+=1
            bayes_counts['root_action_values_matched']+=len(scores)
            codec.store_document(writer,'BAYES_'+str(number).zfill(4),
                {'theta':theta,'action':action,'scores':scores,
                 'query_cache_entries':len(reference.bayes_cache)})
            reference.bayes_cache.clear();del reference
            state['Bayes_queries_saved']+=1;state['active_Bayes_query']=None;flush()
        assert state['Bayes_queries_saved']==len(query_points)
        pmf_counts=defaultdict(int);state['counts']['PMF']=pmf_counts
        phase('FIXED_THREE_PRIOR_FULL_PMFS',{'component_root_PMFS':[0,6],
            'mixture_PMFS':[0,3],'metric_summaries':[0,9],
            'PMF_cache_entries':[0,4096],'PMF_atoms_per_distribution':[0,1188],
            'new_value_head_compilations':[0,0]})
        replay=Replay(policy,pmf_counts)
        root_records=[];aggregates=[]
        for prior_index,theta in enumerate((F(0),F(1,2),F(1))):
            components=[];component_metrics=[];component_records=[]
            for law in (0,1):
                state['active_PMF']={'prior_index':prior_index,'law':law,
                    'unreturned_complete_distribution_bound':[0,1]};flush()
                distribution=replay.replay(0,6,theta,law)
                assert len(distribution)<=1188
                summary=metrics(distribution,eta,0,pmf_counts)
                record=codec.store_document(writer,'PMF_'+str(prior_index)+'_LAW_'+str(law),
                    {'theta':theta,'law':law,'joint_R_N':[{'reward':r,'calls':n,'probability':p}
                        for (r,n),p in sorted(distribution.items())], 'metrics':summary})
                components.append(distribution);component_metrics.append(summary);component_records.append(record)
                pmf_counts['component_root_PMFS_completed']+=1
                state['active_PMF']=None;flush()
            combined=mix(components[0],components[1],theta,pmf_counts)
            assert len(combined)<=1188
            summary=metrics(combined,eta,0,pmf_counts)
            action,scores=action_at(policy.algebra,heads,theta)
            assert summary['fixed_eta_lower_bound']+eta/4==max(scores.values())
            oracle=theta*policy.algebra.value(heads['value'],F(1))
            oracle+=(1-theta)*policy.algebra.value(heads['value'],F(0))
            information_gap=oracle-max(scores.values());assert information_gap>=0
            record=codec.store_document(writer,'PMF_'+str(prior_index)+'_MIXTURE',
                {'theta':theta,'joint_R_N':[{'reward':r,'calls':n,'probability':p}
                    for (r,n),p in sorted(combined.items())],'metrics':summary,
                 'root_action':action,'root_scores':scores,
                 'perfect_law_information_upper_gap':information_gap,
                 'fixed_eta_value_identity':True})
            root_records.append({'prior_index':prior_index,'components':component_records,'mixture':record})
            aggregates.append({'theta':str(theta),'root_action':action,
                'component_metrics_display':[{k:float(v) for k,v in m.items()} for m in component_metrics],
                'mixture_metrics_display':{k:float(v) for k,v in summary.items()},
                'perfect_information_upper_gap_display':float(information_gap)})
            flush()
        decisions=[{'node':key[0],'depth':key[1],'theta':key[2],'action':action}
                   for key,action in sorted(replay.decisions.items())]
        assert len(decisions)<=1440
        for first in range(0,len(decisions),64):
            codec.store_document(writer,'CONTROLLER_DECISIONS_'+str(first).zfill(4),
                                 {'first':first,'rows':decisions[first:first+64]})
        writer.add('FIXED_POLICY_DIRECTORY.json',json_bytes({'prior_records':root_records,
            'prior_menu':['0','1/2','1'],'all_components_required':True,
            'full_table_index':'COMPLETE_TABLE_INDEX.json','source_bindings':state['source_bindings']}))
        assert pmf_counts['component_root_PMFS_completed']==6
        assert pmf_counts['component_PMF_mixtures_completed']==3
        assert pmf_counts['PMF_metrics_completed']==9
        assert sorted(state['nodes_saved'])==list(range(396))
        state['profiles']=[{'node':0,'depth':6,'prefix_calls':0,
            'all_396_heads_and_certificates_complete':True,'new_node_heads':395,'reused_heads':1,
            'root_action_hull_vector_counts':{str(a):len(h['vectors']) for a,h in heads['actions'].items()},
            'root_value_hull_vectors':len(heads['value']['vectors']),
            'root_partition_points':len(pieces['points']),
            'root_open_intervals':len(pieces['open_intervals']),
            'root_Bayes_queries':len(query_points),'component_root_PMFS':6,'mixture_PMFS':3,
            'fixed_priors':aggregates,'common_controller_decisions':len(decisions)}]
        phase('COMPLETE',{'scientific_operations_remaining':[0,0]})
        state['active_operation']=None;state['completed']=True
    except BaseException as error:
        state['completed']=False
        state['failure']={'type':type(error).__name__,'message':str(error)[:256]}
    finally:
        signal.alarm(0);signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        if current_phase is not None:
            state['costs'].append({'phase':current_phase,'completed':bool(state['completed']),
                'CPU_seconds':time.process_time()-current_start[0],
                'wall_seconds':time.perf_counter()-current_start[1]})
        state['CPU_seconds_before_final_evidence']=time.process_time()-begin_cpu
        state['wall_seconds_before_final_evidence']=time.perf_counter()-begin_wall
        state['final_IO_time_is_in_outer_child_receipt']=True
        try:
            if writer is None:
                state['completed']=False;state['result_record']=None
            else:
                result={key:value for key,value in state.items() if key!='evidence'}
                body=json_bytes(result);assert len(body)<=512*1024
                state['result_record']=writer.add('RESULT.json',body,reserved=True)
        except BaseException as error:
            state['completed']=False;state['result_persistence_failure']=type(error).__name__
        finally:
            flush()
    return state['completed']


if __name__=='__main__':
    complete=main(sys.argv[1])
    print(json.dumps({'scientific_completed':complete,'original_Actor_forwards':0}),flush=True)
    raise SystemExit(0 if complete else 1)
