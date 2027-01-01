"""One predeclared old TRAIN world: complete graph/score mechanics, no sampling."""
import argparse
from collections import Counter, deque, defaultdict
from fractions import Fraction as F
import gzip, hashlib, importlib.util, json, os, sys, time
from pathlib import Path


def wire(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'


def pin(raw): return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def read(path, expected):
    raw=Path(path).read_bytes();assert pin(raw)==expected, str(path)
    return raw


def module(name, path):
    spec=importlib.util.spec_from_file_location(name,path)
    value=importlib.util.module_from_spec(spec);sys.modules[name]=value
    spec.loader.exec_module(value);return value


def key(state): return wire(state).decode().rstrip('\n')


def fingerprint(actor):
    rows={'artifact':pin(wire(actor.artifact))}
    for group,items in [('network',actor.network.items()),('tables',actor.tables.items()),
                        ('other',[('confusion',actor.confusion),('mask',actor.mask)])]:
        for name,array in items:
            rows[group+':'+str(name)]={'shape':list(array.shape),'dtype':str(array.dtype),
                                      **pin(array.tobytes(order='C'))}
    return rows


def enumerate_fee_graph(root_key, masks, supports, law_index):
    edges={(r['state_key'],r['action']):r['laws'][law_index]['edges'] for r in supports}
    queue=deque([(root_key,F())]);seen={(root_key,F())};counts=Counter();actions={}
    while queue:
        state_key,fee=queue.popleft();mask=masks[state_key]
        for action,valid in enumerate(mask):
            if not valid: continue
            counts['state_actions']+=1
            if action in (0,4,5):
                counts['terminal_actions']+=1;continue
            counts['continuation_actions']+=1
            row=[]
            for edge in edges[state_key,action]:
                child=edge['child'];cost=F(edge['cost']);probability=F(edge['probability'])
                assert probability>0 and cost>=0
                nxt=(child,fee+cost);row.append((nxt,cost,probability))
                counts['positive_edges']+=1
                if nxt not in seen:seen.add(nxt);queue.append(nxt)
            assert sum((p for _,_,p in row),F())==1
            actions[((state_key,fee),action)]=sorted(row)
    counts.update(physical_states=len({s for s,f in seen}),augmented_states=len(seen))
    return seen,actions,dict(counts)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--protocol',required=True)
    args=parser.parse_args();entry_wall=time.monotonic()
    protocol_path=Path(args.protocol);protocol_raw=protocol_path.read_bytes()
    protocol=json.loads(protocol_raw);here=protocol_path.parent
    assert protocol['schema']=='hepta.whole-world-old-graph-qualification.v1'
    assert protocol['data_role']=='seen_TRAIN0000_mechanics_only'
    assert type(protocol['frozen_unix_ns']) is int and protocol['frozen_unix_ns']>0
    run_started_ns=time.time_ns();assert run_started_ns>protocol['frozen_unix_ns']
    for name,identity in protocol['sources'].items():read(here/name,identity)
    output=Path(protocol['output']);output.mkdir(exist_ok=False)
    (output/'STARTED.private.json').write_bytes(wire({'run_started_unix_ns':run_started_ns,
         'protocol':pin(protocol_raw),'process_cpu_at_entry':time.process_time()}))
    graph_raw=read(protocol['old_graph']['path'],protocol['old_graph']['identity'])
    old=json.loads(gzip.decompress(graph_raw))
    assert old['schema']=='hepta.wsp.exact-finite-occupancy-reference-input.v1'
    assert old['inventory']['fixed_TRAIN_index']==0
    public=old['public'];source_root=Path(protocol['source_root'])
    for name,identity in old['inventory']['source_pins'].items():read(source_root/name,identity)
    sys.path.insert(0,str(here))
    core=module('whole_world_calibration',here/'whole_world_calibration.py')
    adapter=module('hepta_whole_world_adapter_v2',here/'hepta_whole_world_adapter_v2.py')
    common=module('common',source_root/'reference/common.py')
    loader=module('original_loader',source_root/'reference/original_loader.py')
    load_cpu=time.process_time();import numpy as np
    assets=json.loads((source_root/'reference/original_ASSETS.json').read_bytes())
    interfaces=loader.load_learned(np,source_root/'reference/assets/learned',
                                  assets['learned_sources'],assets['generator'])
    checkpoint_raw=read(protocol['parent']['path'],protocol['parent']['identity'])
    decoded=gzip.decompress(checkpoint_raw)
    parent=loader.load_actor(np,interfaces,protocol['parent']['path'],
                            protocol['parent']['identity'],pin(decoded))
    calls=Counter()
    def forbidden_predict(*args,**kwargs):
        calls['forbidden_predict_attempts']+=1
        raise RuntimeError('No full Actor.predict permitted in this qualification')
    parent.predict=forbidden_predict
    before=fingerprint(parent)
    seal=wire({'stage':'candidates_frozen','selection_law':'learned',
               'qualification_only':True,'parent':protocol['parent']['identity'],
               'protocol':pin(protocol_raw)})
    independent=loader.load_independent_tables(np,interfaces,parent,protocol['evaluation_root'],
                                               assets['evaluation_sources'],seal,pin(seal))
    load_seconds=time.process_time()-load_cpu
    domain=adapter.HeptaWholeWorld(public,interfaces,parent,independent)
    cpu=time.process_time();wall=time.monotonic()
    score=core.enumerate_world_score(domain,max_states=protocol['max_states'],
                                    max_branches=protocol['max_branches'])
    full_cpu=time.process_time()-cpu;full_wall=time.monotonic()-wall
    assert score['complete_relative_to_frozen_callbacks']
    assert score['score_evaluations']==score['completed_states']
    masks={r['state_key']:r['legal'] for r in score['closure_rows']}
    assert len(masks)==score['completed_states']
    root_key=key(domain.root);audit_cpu=time.process_time()
    own_nodes,own_actions,own_counts=enumerate_fee_graph(root_key,masks,domain.support_rows,0)
    truth_nodes,truth_actions,truth_counts=enumerate_fee_graph(root_key,masks,domain.support_rows,1)
    old_states={r['id']:key(r['state']) for r in old['physical_states']}
    for row in old['physical_states']:
        assert pin(common.wire(row['state']))==row['identity']
    old_nodes={n['id']:(old_states[n['state_id']],F(n['past_fee'])) for n in old['nodes']}
    assert own_nodes==set(old_nodes.values())
    assert {k for k,f in own_nodes}==set(old_states.values())
    assert own_counts==protocol['expected_old_own_counts']
    for n in old['nodes']:
        assert n['legal']==[i for i,v in enumerate(masks[old_states[n['state_id']]]) if v]
    old_actions={}
    for row in old['actions']:
        if 'edges' not in row:continue
        old_actions[(old_nodes[row['node']],row['action'])]=sorted(
            (old_nodes[e['child']],F(e['fee_increment']),F(e['probability'])) for e in row['edges'])
    assert own_actions==old_actions
    all_union={r['state_key'] for r in score['score_rows']}
    assert {k for k,f in own_nodes}|{k for k,f in truth_nodes}<=all_union
    for row in domain.support_rows:
        actual=set(row['union'])
        expected={e['child'] for law in row['laws'] for e in law['edges']}
        assert actual==expected
    audit_seconds=time.process_time()-audit_cpu
    # A second, predeclared one-state run must fail conservatively and keep the
    # world. It is counted separately, including its real analytic root call.
    cap=adapter.HeptaWholeWorld(public,interfaces,parent,independent)
    cpu=time.process_time()
    capped=core.enumerate_world_score(cap,max_states=1,max_branches=protocol['max_branches'])
    cap_seconds=time.process_time()-cpu
    assert not capped['complete_relative_to_frozen_callbacks']
    assert capped['score_upper']=='1/1' and capped['incomplete_world_retained']
    assert capped['local_failure']=='per-world state cap'
    assert fingerprint(parent)==before and calls['forbidden_predict_attempts']==0
    read(protocol['parent']['path'],protocol['parent']['identity'])
    private={'public':public,'score':score,'supports':domain.support_rows,
             'cap_score':capped,'cap_supports':cap.support_rows}
    observations=gzip.compress(wire(private),mtime=0)
    (output/'OBSERVATIONS.private.json.gz').write_bytes(observations)
    result={'schema':'hepta.whole-world-old-graph-qualification-result.v1',
        'completed':True,'old_seen_worlds':1,'new_worlds':0,'new_Actor_predict_calls':0,
        'new_PMFs':0,'new_training_or_optimization':0,'proposal_generator_calls':0,
        'world_entropy_acquisitions':0,'threshold_selection_or_calibration':False,
        'population_coverage_or_quality_claim':False,'same_554_old_physical_states':True,
        'same_569_old_fee_augmented_nodes':True,'same_2195_old_legal_state_actions':True,
        'all_own_law_normalized_edges_exactly_match_saved_graph':True,
        'own_counts':own_counts,'independent_counts':truth_counts,
        'union_physical_states':len(all_union),'dual_law_union_closure_checks':len(domain.support_rows),
        'old_world_max_probability_error_diagnostic_only':score['score_upper'],
        'incomplete_cap_run_retained_at_score_one':True,'cap_failure':capped['local_failure'],
        'full_analytic_counts':dict(domain.counts),'cap_analytic_counts':dict(cap.counts),
        'load_CPU_seconds':load_seconds,'all_action_CPU_seconds':full_cpu,
        'all_action_wall_seconds':full_wall,'saved_graph_audit_CPU_seconds':audit_seconds,
        'cap_CPU_seconds':cap_seconds,'process_CPU_seconds_observed':time.process_time(),
        'internal_wall_seconds':time.monotonic()-entry_wall,'model_fingerprints_unchanged':True,
        'protocol':pin(protocol_raw),'old_graph':protocol['old_graph']['identity'],
        'parent':protocol['parent']['identity'],'observations':pin(observations),
        'source_pins':protocol['sources'],'numpy_version':np.__version__,'python_version':sys.version,
        'checked_numeric_operations':interfaces.checked_audit}
    (output/'RESULT.public.json').write_bytes(wire(result))
    (output/'INPUT_PINS.private.json').write_bytes(wire(protocol))
    print(json.dumps(result,sort_keys=True),flush=True)


if __name__=='__main__':main()
