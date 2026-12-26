"""Saved-value algebra only: no model, compiler, DP or policy replay."""
from collections import defaultdict
from fractions import Fraction as F
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import zipfile

ROOT=Path(__file__).resolve().parent
ETA=F(84307385024375687,72057594037927936)
COST=F(1,100)

def sha(raw):return hashlib.sha256(raw).hexdigest()

def load_decoder():
    path=ROOT/'code/evidence_decode.py'
    assert sha(path.read_bytes())=='2ff01632e14d5eeb8b445e70551fa7db2a92589b12f89866c968e4c58aa17515'
    spec=importlib.util.spec_from_file_location('saved_fraction_decoder',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

def evidence(h):
    work=ROOT/'run_local_v2/work'
    summary=json.loads((work/'SUMMARY.json').read_bytes())
    dispatch=json.loads((work/'DISPATCH.json').read_bytes())
    outer=json.loads((ROOT/'run_local_v2/EXECUTION_RECEIPT.json').read_bytes())
    assert summary['completed'] is dispatch['scientific_completed'] is outer['scientific_completed'] is True
    assert dispatch['child_returncode']==outer['child_returncode']==0
    assert dispatch['science_child_dispatch_bound']==[1,1]
    assert len(summary['evidence']['parts'])==14
    entries={};locations={};parts=[]
    for ordinal,expected in enumerate(summary['evidence']['parts']):
        name='EVIDENCE_'+str(ordinal).zfill(2)+'.zip';raw=(work/name).read_bytes()
        assert expected['file']==name and h.pin(raw)=={k:expected[k] for k in ('bytes','sha256')}
        assert len(raw)<=3*1024**2
        with zipfile.ZipFile(work/name) as archive:
            records=json.loads(archive.read('MANIFEST.json'))['entries'];names=archive.namelist()
            assert len(names)==len(set(names))
            assert set(names)=={r['name'] for r in records}|{'MANIFEST.json'}
            for record in records:
                body=archive.read(record['name'])
                assert h.pin(body)=={k:record[k] for k in ('bytes','sha256')}
                assert record['name'] not in entries
                entries[record['name']]=body;locations[record['name']]={'part':ordinal,**record}
        parts.append({'file':name,**h.pin(raw)})
    assert locations=={x['name']:x for x in summary['evidence']['entries']}
    assert locations['RESULT.json']==summary['result_record']
    result=json.loads(entries['RESULT.json'])
    assert result['completed'] is True and result['counts']==summary['counts']
    assert result['profiles']==summary['profiles'] and len(summary['profiles'])==1
    for name in ('PROTOCOL.json','SOURCE_BINDINGS.json'):assert entries[name]==(ROOT/name).read_bytes()
    return entries,summary,parts,outer

def input_laws(decoder,h):
    folder=ROOT/'inputs';pins=json.loads((ROOT/'INPUT_PINS.json').read_bytes())['files']
    for name,expected in pins.items():assert h.pin((folder/name).read_bytes())==expected
    layout=json.loads((folder/'CLOSURE_LAYOUT.private.json').read_bytes());scalars=[]
    for part in layout['parts']:
        raw=(folder/part['file']).read_bytes()
        assert h.pin(raw)=={k:part[k] for k in ('bytes','sha256')}
        first,rows=decoder.slots(raw);assert first==len(scalars)
        scalars.extend(row[0] for row in rows)
    assert len(scalars)==833
    old=json.loads(gzip.decompress((folder/'world.json.gz').read_bytes()))['raw_laws']['independent']
    ids={(r['state'],F(r['fee'])):i for i,r in enumerate(layout['nodes'])};laws=[[],[]]
    for index,row in enumerate(layout['nodes']):
        fee=F(row['fee']);state=row['state'];common={'fee':fee,'tick':row['tick'],'legal':tuple(row['legal'])}
        primary={int(a):tuple((scalars[e['probability_index']],e['child']) for e in entries)
                 for a,entries in row['edges'].items()};secondary={}
        for action,branches in primary.items():
            raw=old['edges'][state][action-1];probs=[F(float(entry[0])) for entry in raw]
            total=sum(probs,F());assert total>0
            transformed=tuple((p/total,ids[(child,fee+F(float(cost)))]) for p,(_,child,cost) in zip(probs,raw))
            assert [c for _,c in branches]==[c for _,c in transformed];secondary[action]=transformed
        laws[0].append({**common,'positive':scalars[row['positive_index']],'edges':primary})
        laws[1].append({**common,'positive':F(float(old['posterior'][state])),'edges':secondary})
        for law in laws:
            node=law[-1];assert 0<=node['positive']<=1 and 0<=fee<=2
            for branches in node['edges'].values():
                assert sum((p for p,_ in branches),F())==1
                assert all(p>=0 and child>index for p,child in branches)
    assert len(laws[0])==len(laws[1])==396
    return laws

def head_value(head,theta):
    return max(theta*v[0]+(1-theta)*v[1] for v in head['vectors'])

def terminal(node,action):
    f=node['fee'];p=node['positive']
    def utility(reward):return reward-5*max(-reward-ETA,F())
    if action==0:return utility(-f)-COST
    win=p if action==5 else 1-p
    return win*utility(1-f)+(1-win)*utility(-1-f)-COST

def canonical_head(head,counters):
    vectors=[tuple(v) for v in head['vectors']];cuts=head['cuts']
    assert 1<=len(vectors)<=128 and len(cuts)==len(vectors)+1
    assert cuts[0]==0 and cuts[-1]==1 and all(x<y for x,y in zip(cuts,cuts[1:]))
    slopes=[v[0]-v[1] for v in vectors]
    assert all(x<y for x,y in zip(slopes,slopes[1:]))
    for i in range(1,len(vectors)):
        t=cuts[i]
        assert t*vectors[i-1][0]+(1-t)*vectors[i-1][1]==t*vectors[i][0]+(1-t)*vectors[i][1]
        counters['adjacent_crossing_equalities']+=1
    counters['canonical_heads']+=1

def check_nodes(entries,decoder,h,laws,counters):
    table={};summaries=[];index=json.loads(entries['COMPLETE_TABLE_INDEX.json'])
    assert index['all_396_required'] and len(index['nodes'])==396
    assert sorted(row['node'] for row in index['nodes'])==list(range(396))
    for node in range(395,-1,-1):
        doc,_=h.document(entries,'NODE_'+str(node).zfill(3),decoder)
        depth=6-laws[0][node]['tick'];assert doc['node']==node and doc['depth']==depth
        heads=doc['heads'];actions=heads['actions']
        assert set(map(int,actions))==set(laws[0][node]['legal'])
        for head in [*actions.values(),heads['value']]:canonical_head(head,counters)
        for action in (0,4,5):
            expected=tuple(terminal(law[node],action) for law in laws)
            assert [tuple(v) for v in actions[str(action)]['vectors']]==[expected]
            counters['terminal_pair_equalities']+=1
        for action,left in laws[0][node]['edges'].items():
            right=laws[1][node]['edges'][action];cuts=set(actions[str(action)]['cuts']);branches=[]
            for (p0,child),(p1,other) in zip(left,right):
                assert child==other and table[child]['depth']==depth-1
                head=table[child]['heads']['value'];branches.append((p0,p1,head))
                if p0==p1==0:continue
                for knot in head['cuts'][1:-1]:
                    den=p0*(1-knot)+p1*knot;assert den>0
                    cuts.add(knot*p1/den)
            assert len(cuts)<=513
            for theta in cuts:
                expected=-COST
                for p0,p1,child in branches:
                    expected+=max(theta*p0*v[0]+(1-theta)*p1*v[1] for v in child['vectors'])
                assert expected==head_value(actions[str(action)],theta)
                counters['continuation_endpoint_equalities']+=1
        inputs={tuple(v) for head in actions.values() for v in head['vectors']}
        global_head=heads['value'];assert all(tuple(v) in inputs for v in global_head['vectors'])
        for v in inputs:
            for theta in global_head['cuts']:
                assert theta*v[0]+(1-theta)*v[1]<=head_value(global_head,theta)
                counters['global_endpoint_dominance_inequalities']+=1
        assert doc['certificate']['all_theta_Bellman_identity'] is True
        assert doc['reused_prior_head'] is (node==66)
        table[node]=doc
        summaries.append({'node':node,'depth':depth,'global_vectors':len(global_head['vectors']),
            'action_vector_counts':{a:len(v['vectors']) for a,v in actions.items()}})
        counters['all_theta_nodes_rechecked']+=1
    return table,summaries

def joint(rows):
    result={}
    for row in rows:
        key=(row['reward'],row['calls']);p=row['probability']
        assert key not in result and type(key[1]) is int and 1<=key[1]<=7 and 0<p<=1
        result[key]=p
    assert sum(result.values(),F())==1
    return result

def audit(h):
    decoder=load_decoder();entries,summary,parts,outer=evidence(h)
    qualification,_=h.document(entries,'QUALIFICATION',decoder)
    assert qualification['passed'] and len(qualification['graph_fixtures'])==6
    assert len(qualification['rejected_invalid_certificates'])==6
    counters=defaultdict(int);laws=input_laws(decoder,h)
    table,node_summaries=check_nodes(entries,decoder,h,laws,counters);heads=table[0]['heads']
    for i in range(summary['Bayes_queries_saved']):
        doc,_=h.document(entries,'BAYES_'+str(i).zfill(4),decoder)
        theta=doc['theta'];scores={a:head_value(v,theta) for a,v in heads['actions'].items()}
        assert scores==doc['scores']
        assert doc['action']==min(int(a) for a,v in scores.items() if v==max(scores.values()))
        counters['saved_Bayes_action_value_equalities']+=len(scores)
    assert summary['Bayes_queries_saved']==summary['counts']['Bayes']['root_queries_completed']
    previous=ROOT.parent/'joint_law_history_v2/ROOT_POLICY_CATALOG.private.json'
    assert sha(previous.read_bytes())=='aa879bf5344e8b3c3847bdd270c1aa1b23ff8dec98432589808d184559e4c38a'
    old=json.loads(previous.read_bytes());old_global=[x for x in old['policies'] if x['profile_node']==66]
    assert len(old_global)==3
    old_pairs=[[{(F(r),n):F(p) for r,n,p in pmf} for pmf in x['component_PMFS_including_prefix_calls']] for x in old_global]
    outcomes=[];catalog=[]
    for i,theta in enumerate((F(),F(1,2),F(1))):
        components=[];source_records=[]
        for law in (0,1):
            name='PMF_'+str(i)+'_LAW_'+str(law);doc,_=h.document(entries,name,decoder)
            assert doc['theta']==theta and doc['law']==law
            distribution=joint(doc['joint_R_N']);assert h.metrics(distribution,ETA,0)==doc['metrics']
            components.append(distribution);source_records.append(h.pin(entries[name+'.json']))
            counters['component_joint_PMFS_rechecked']+=1
        name='PMF_'+str(i)+'_MIXTURE';doc,_=h.document(entries,name,decoder);mixture=defaultdict(F)
        for factor,component in ((theta,components[0]),(1-theta,components[1])):
            for key,p in component.items():mixture[key]+=factor*p
        mixture={k:v for k,v in mixture.items() if v};assert mixture==joint(doc['joint_R_N'])
        metric=h.metrics(mixture,ETA,0);assert metric==doc['metrics']
        scores={a:head_value(v,theta) for a,v in heads['actions'].items()};assert scores==doc['root_scores']
        assert max(scores.values())==metric['fixed_eta_lower_bound']+ETA/4
        upper=theta*head_value(heads['value'],F(1))+(1-theta)*head_value(heads['value'],F())
        assert upper-max(scores.values())==doc['perfect_law_information_upper_gap']>=0
        signatures=h.canonical(components[0]),h.canonical(components[1])
        outcomes.append({'theta':str(theta),'root_action':doc['root_action'],
            'old_full_suffix_global_joint_PMF_exact_match':all(components==pair for pair in old_pairs),
            'joint_component_signature':sha(json.dumps(signatures,separators=(',',':')).encode()),
            'component_metrics_display':[{k:float(v) for k,v in h.metrics(d,ETA,0).items()} for d in components],
            'perfect_information_gap':str(doc['perfect_law_information_upper_gap'])})
        catalog.append({'initial_controller_prior':str(theta),'complete_controller_heads':h.pin(entries['COMPLETE_TABLE_INDEX.json']),
            'component_law_order':['learned_exact','archived_independent'],
            'component_PMFS_including_all_calls':signatures,'source_component_documents':source_records})
        counters['component_mixture_PMFS_rechecked']+=1
    catalog_raw=(json.dumps({'schema':'joint-law-full-horizon-fixed-root-controller-catalog-v1',
        'profile_node':0,'depth':6,'source_protocol_pin':h.pin(entries['PROTOCOL.json']),
        'policies':catalog},sort_keys=True,indent=2)+'\n').encode()
    return {'schema':'joint-law-full-horizon-v2-independent-saved-audit-v1','passed':True,
        'all_14_parts_all_members_verified':True,'parts':parts,'entry_count':len(entries),
        'counts':dict(counters),'RESULT_pin':h.pin(entries['RESULT.json']),'outer_execution':outer,
        'all_396_complete_local_Bellman_certificates_rechecked':True,
        'independent_global_check':'all claimed interval endpoints for every input line, no slope search',
        'independent_continuation_check':'unnormalized pair-dot max on saved child vectors, no normalized value DP',
        'independent_CVaR_check':'fill worst 1/20 loss mass, no eta optimization',
        'node_head_sizes':node_summaries,'fixed_prior_outcomes':outcomes,
        'distributionally_distinct_frozen_policies_on_two_laws':len({x['joint_component_signature'] for x in outcomes}),
        'root_global_vectors':len(heads['value']['vectors']),
        'root_action_vector_counts':{a:len(v['vectors']) for a,v in heads['actions'].items()},
        'catalog_pin':h.pin(catalog_raw),'new_Actor':0,'new_worlds':0,'new_DP':0,
        'new_optimizer_runs':0,'new_qualification_runs':0,'new_weight_edits':0},catalog_raw

def main():
    assert __debug__
    resource.setrlimit(resource.RLIMIT_CPU,(30,35))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    sys.set_int_max_str_digits(30000)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    def deadline(signum,frame):raise TimeoutError('FROZEN_SAVED_AUDIT_LIMIT')
    signal.signal(signal.SIGALRM,deadline);signal.signal(signal.SIGXCPU,deadline);signal.alarm(40)
    freeze=json.loads((ROOT/'AUDIT_SOURCE_FREEZE.json').read_bytes())
    for name,expected in freeze['files'].items():
        raw=(ROOT/name).read_bytes()
        assert {'bytes':len(raw),'sha256':sha(raw)}==expected
    import audit_helpers as h
    intent={'source_freeze':h.pin((ROOT/'AUDIT_SOURCE_FREEZE.json').read_bytes()),
        'effects':'saved artifact and scalar algebra only','new_DP':0,'retry':False,
        'CPU_soft_hard':[30,35],'wall_alarm':40}
    h.save_new(ROOT/'SAVED_AUDIT_INTENT.json',(json.dumps(intent,indent=2)+'\n').encode())
    cpu,wall=time.process_time(),time.monotonic();result={'passed':False}
    try:
        result,catalog=audit(h)
        h.save_new(ROOT/'FULL_ROOT_POLICY_CATALOG.private.json',catalog)
    except BaseException as failure:
        result.update(passed=False,failure_type=type(failure).__name__,message=str(failure),traceback=traceback.format_exc())
    finally:
        signal.alarm(0);signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        result.update(audit_CPU_seconds=time.process_time()-cpu,audit_wall_seconds=time.monotonic()-wall,
                      source_freeze=intent['source_freeze'])
        h.save_new(ROOT/'INDEPENDENT_SAVED_AUDIT.json',(json.dumps(result,sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps({k:result[k] for k in ('passed','audit_CPU_seconds','audit_wall_seconds')}),flush=True)
    return 0 if result['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
