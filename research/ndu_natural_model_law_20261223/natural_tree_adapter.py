"""Frozen natural-tree to exact model-law adapter; no producer/model imports."""
from fractions import Fraction as F
import json
import math
import struct

from typed_law import (ACTIONS, FEES, MODES, REWARD_CONTRACT_SHA, Action, ActorObservation,
    ConditionalActionLaw, EnumeratedJointLaw, EnumeratedMass, JointAtom, OccurrenceState,
    FrozenContinuation, SourceBinding, VisibleEmission, canonical, digest, need, record, sha)

READER_SHA='b86afcde5c42a76e519301ecbeb2fc80dcb0b43551a4390d65de9bd967e75665'
CORE_SHA='cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64'
BANK_IDENTITY='ae5eff9d3f0be8ec807b51943249938aaedfa6fce66a9c6dd457efb808bfdc3b'
MASK=struct.pack('<4f',1,1,1,1)


def parse(raw, cap):
    need(type(raw) is bytes and 0<len(raw)<=cap,'Bounded original immutable JSON bytes')
    def pairs(items):
        result={}
        for key,value in items:
            need(key not in result,'Duplicate original JSON key')
            result[key]=value
        return result
    def real(token):
        value=float(token); need(math.isfinite(value),'Finite JSON float'); return value
    def invalid(_value):
        raise ValueError('Nonfinite JSON constant')
    return json.loads(raw,object_pairs_hook=pairs,parse_float=real,parse_constant=invalid)


def rational(value):
    need(type(value) is list and len(value)==2 and all(type(x) is str and len(x)<=128 for x in value),
         'Bounded canonical exact natural reward/quality')
    result=F(int(value[0]),int(value[1]))
    need(record(result)==value,'Reduced exact rational representation')
    return result


def words(value, count, code):
    raw=bytes.fromhex(value)
    need(raw.hex()==value and len(raw)==struct.calcsize('<'+str(count)+code)
         and all(math.isfinite(x) for x in struct.unpack('<'+str(count)+code,raw)),
         'Exact finite original floating-point words')
    return raw


def policy(node):
    raw=words(node['policy_f32_hex'],5,'f')
    values=[F(x) for x in struct.unpack('<5f',raw)]
    need(min(values)>=0 and sum(values)>0,'Positive-total represented F32 policy')
    normalized=[x/sum(values) for x in values]
    quotas=[11*x for x in normalized]
    counts=[q.numerator//q.denominator for q in quotas]
    for index in sorted(range(5),key=lambda i:(-(quotas[i]-counts[i]),i))[:11-sum(counts)]:
        counts[index]+=1
    counts=tuple(x+1 for x in counts)
    need(node['integer_counts']==list(counts)
         and node['normalized_represented_probabilities']==[record(x) for x in normalized],
         'Original positive integer actor law preserves its exact F32 source')
    return counts


def from_audited_tree(audit_raw, expected_audit_sha256, tree_raw, prefix, position, expected_checkpoint_sha256):
    need(digest(expected_audit_sha256) and sha(audit_raw)==expected_audit_sha256,
         'Externally pinned original passed independent audit')
    audit=parse(audit_raw,4*1024**2); tree=parse(tree_raw,131072)
    need(audit['schema']=='natural-phase-independent-complete-artifact-audit-v1'
         and audit['passed'] is True and audit['source_manifest_sha256']==READER_SHA
         and audit['actual_model_training_or_reexecution'] is False and audit['original_bytes_modified'] is False
         and audit['private_originals_and_audit'] is True
         and audit['source_binding']['scientific_core_files']==21
         and audit['source_binding']['scientific_core_bytes']==182756,
         'Fixed independent reader result; this adapter does not repeat its media/model checks')
    execution=audit['execution_record_binding']
    need(execution['passed'] is True and execution['whole_bank_files']==295
         and execution['whole_bank_identity_sha256']==BANK_IDENTITY,'Original fixed full bank provenance')
    schedule=audit['schedule']
    choices={row['prefix']:row for row in schedule['batches']}
    need(len(choices)==len(schedule['batches']) and prefix in choices and type(position) is int
         and 0<=position<8,'One original audited eight-context tree occurrence')
    batch=choices[prefix]
    need(batch['passed'] is True and batch['trees']==8 and batch['atom_count']==584
         and batch['total_count']==8192 and batch['tree_json_identities'][position]
         ==dict(bytes=len(tree_raw),sha256=sha(tree_raw)),'Exact complete original tree identity')
    need(batch['context_indices']==(list(range(8)) if prefix.startswith('eval_') else list(range(8,16))),
         'Exact original train/evaluation context order')
    if schedule['mode']=='pilot':
        need(prefix=='pilot/train_actual','Train-only pilot tree prefix')
        checkpoint=schedule['checkpoints'][0]['whole_sha256']
    else:
        need(schedule['mode']=='train','Known completed scientific mode')
        prefixes=('train_initial','round_01/actual','round_02/actual','round_03/actual',
                  'round_04/actual','eval_initial','eval_final')
        need(tuple(choices)==prefixes and len(schedule['checkpoints'])==5,'Original unchanged complete four-round schedule')
        index=prefixes.index(prefix)
        checkpoint=(schedule['final_checkpoint_sha256'] if prefix=='eval_final' else
                    schedule['checkpoints'][index if 1<=index<=4 else 0]['whole_sha256'])
    need(checkpoint==expected_checkpoint_sha256 and digest(checkpoint),
         'No model-version substitution across initial, proposed or final laws')
    binding=SourceBinding(expected_audit_sha256,audit['original_archive_sha256'],sha(tree_raw),checkpoint,
        audit['source_binding']['entry_sha256'],CORE_SHA,READER_SHA,prefix,
        batch['context_indices'][position],tuple(tree['target_sha256']))
    return _build(binding,tree_raw)


def _build(source, raw):
    need(type(source) is SourceBinding and source.generator_core_snapshot_sha256==CORE_SHA
         and source.independent_reader_manifest_sha256==READER_SHA and sha(raw)==source.original_tree_sha256,
         'Frozen source identity for this enumerated law')
    tree=parse(raw,131072)
    need(tree['schema']=='natural-phase-complete-actual-tree-v1' and tree['payloads_fully_saved'] is True
         and tree['context_index']==source.context_index and tuple(tree['target_sha256'])==source.target_sha256
         and len(tree['payloads'])==76 and len(tree['policy_nodes'])==9 and len(tree['leaves'])==73
         and len(tree['first_branches'])==8 and tree['integer_total']==1024,'Complete fixed natural-tree profile')
    nodes,payloads,leaves=tree['policy_nodes'],tree['payloads'],tree['leaves']
    need(tree['initial_public_sha256']==nodes[0]['public_history_sha256'],'Original root observable identity')
    stem=sha(canonical(record(source)))
    node_id=lambda index:stem+':node:'+str(index)
    leaf_id=lambda index:stem+':leaf:'+str(index)
    states,actions,terminal={},[],{}
    def emission(action, index):
        payload=payloads[index]
        need(payload['mode']==MODES[action] and digest(payload['sha256']) and type(payload['bytes']) is int
             and payload['bytes']>=0,'Named modality and original payload identity')
        return VisibleEmission(ACTIONS[action],payload['sha256'],payload['bytes'],words(payload['feedback_f64_hex'],16,'d'))
    def decision(index, ids, history, depth):
        node=nodes[index]
        need(node['remaining_refines']==2-depth and digest(node['public_history_sha256']),
             'Observed decision budget and public history')
        observation=ActorObservation(node['public_history_sha256'],words(node['state_f32_hex'],16,'f'),MASK,2-depth,history)
        states[index]=OccurrenceState(node_id(index),2-depth,None,observation,ids,history,index,None)
        return policy(node)
    def stop_or_last(index, ids, path, history, depth, sign):
        leaf=leaves[index]
        need(tuple(leaf['payload_ids'])==ids and leaf['path']==path and leaf['depth']==depth
             and type(leaf['count']) is int and leaf['count']>0,'Original exact output slots, path and positive mass')
        qualities=[rational(payloads[p]['quality']) for p in ids]
        need(all(0<=q<=1 for q in qualities),'Original audited modality quality range')
        quality=(sum(qualities)/4+min(qualities))/2
        reward=quality-FEES[depth]
        need(rational(leaf['quality'])==quality and rational(leaf['fee'])==FEES[depth]
             and rational(leaf['reward'])==reward and type(leaf['reward_q32_raw']) is int
             and leaf['reward_q32_raw']==round(reward*(1 << 32)),
             'Terminal net reward includes exactly one full original fee')
        need(index not in terminal,'Every original terminal occurrence is retained once')
        terminal[index]=OccurrenceState(leaf_id(index),2-depth,'budget_exhausted' if depth==2 else 'stop',
            None,ids,history,None,index)
        return JointAtom(EnumeratedMass(1,1 if sign is None else 2),leaf_id(index),reward,
                         leaf['reward_q32_raw'],quality,FEES[depth],index,sign)
    initial=(0,1,2,3)
    for mode,index in enumerate(initial):
        emission(mode,index)
    root_counts=decision(0,initial,(),0)
    root_stop=stop_or_last(0,initial,['STOP'],(),0,None)
    first_atoms={a:[] for a in range(4)}
    for branch_index,branch in enumerate(tree['first_branches']):
        action,sign=divmod(branch_index,2); sign=(-1,1)[sign]
        first=4+9*branch_index
        visible=(emission(action,first),)
        current=list(initial);current[action]=first;current=tuple(current)
        child=branch_index+1
        need(branch['first_action']==action and branch['public_key']==nodes[child]['public_history_sha256'],
             'Original named first action and publicly visible child history')
        counts=decision(child,current,visible,1)
        first_atoms[action].append(JointAtom(EnumeratedMass(1,2),node_id(child),F(0),0,None,None,None,sign))
        stop_index=1+9*branch_index
        need(branch['stop_leaf']==stop_index and len(branch['refine_leaves'])==4
             and all(len(row)==2 for row in branch['refine_leaves']),'Complete original child topology')
        stop=stop_or_last(stop_index,current,[action,sign,'STOP'],visible,1,None)
        for next_action in range(4):
            atoms=[]
            for slot,next_sign in enumerate((-1,1)):
                index=stop_index+1+2*next_action+slot
                need(branch['refine_leaves'][next_action][slot]==index,'Original successor leaf occurrence')
                payload=first+1+2*next_action+slot
                outputs=list(current);outputs[next_action]=payload
                history=visible+(emission(next_action,payload),)
                atoms.append(stop_or_last(index,tuple(outputs),[action,sign,next_action,next_sign],history,2,next_sign))
            actions.append(ConditionalActionLaw(node_id(child),ACTIONS[next_action],EnumeratedMass(counts[next_action],16),tuple(atoms)))
        actions.append(ConditionalActionLaw(node_id(child),Action.STOP,EnumeratedMass(counts[4],16),(stop,)))
    root=[ConditionalActionLaw(node_id(0),ACTIONS[a],EnumeratedMass(root_counts[a],16),tuple(first_atoms[a])) for a in range(4)]
    root.append(ConditionalActionLaw(node_id(0),Action.STOP,EnumeratedMass(root_counts[4],16),(root_stop,)))
    law=EnumeratedJointLaw(source,raw,node_id(0),tuple(states[i] for i in range(9))+tuple(terminal[i] for i in range(73)),tuple(root+actions))
    need(len(law.action_laws)==45 and sum(len(row.atoms) for row in law.action_laws)==81,'Complete conditional action law')
    flatten(law)
    verify_public_groups((law,))
    return law


def flatten(law):
    """Reconstruct all original terminal masses without expanding pseudo-samples."""
    need(type(law) is EnumeratedJointLaw,'Typed enumerated model law')
    tree=parse(law.original_tree_bytes,131072)
    observed,visited={},set()
    def visit(state_id,mass,reward,q32,path):
        state=law.state(state_id)
        need(state_id not in visited,'Unmerged original source occurrences; no cycles or reused terminal IDs')
        visited.add(state_id)
        if state.terminal_kind is not None:
            index=state.original_leaf_index; leaf=tree['leaves'][index]
            units=mass*1024
            need(units.denominator==1 and units.numerator==leaf['count']
                 and reward==rational(leaf['reward']) and q32==leaf['reward_q32_raw']
                 and list(state.output_payload_ids)==leaf['payload_ids'] and tuple(leaf['path'])==path,
                 'Exact original terminal mass, paired net reward and output cache')
            observed[index]=dict(original_leaf_index=index,model_mass=EnumeratedMass(units.numerator,1024),
                net_reward_exact=reward,net_reward_q32_raw=q32,output_payload_ids=state.output_payload_ids,
                original_path=path,depth=2-state.remaining_refines)
            return
        rows=tuple(law.predict(state_id,action) for action in ACTIONS)
        need(sum(row.retained_actor_mass.fraction() for row in rows)==1,'Complete retained actor distribution')
        for row in rows:
            for atom in row.atoms:
                successor=law.state(atom.successor_id)
                if row.action is Action.STOP:
                    need(successor.terminal_kind=='stop' and successor.remaining_refines==state.remaining_refines,
                         'STOP preserves unspent hard budget and ends the episode')
                else:
                    need(successor.remaining_refines==state.remaining_refines-1
                         and successor.terminal_kind==('budget_exhausted' if successor.remaining_refines==0 else None),
                         'One refinement consumes exactly one unit of the actual hard budget')
                visit(atom.successor_id,mass*row.retained_actor_mass.fraction()*atom.model_mass.fraction(),
                      reward+atom.net_reward_exact,q32+atom.net_reward_q32_raw,
                      path+('STOP',) if row.action is Action.STOP else path+(ACTIONS.index(row.action),atom.provenance_innovation))
    visit(law.root_state_id,F(1),F(0),0,())
    need(set(observed)==set(range(73)) and len(visited)==82
         and sum(row['model_mass'].fraction() for row in observed.values())==1,
         'Every original occurrence and all 73 positive terminal masses retained')
    return tuple(observed[index] for index in range(73))


def verify_public_groups(laws):
    """Check fixed-actor equality; this does not construct a posterior quotient."""
    need(type(laws) is tuple and 0<len(laws)<=8 and all(type(law) is EnumeratedJointLaw for law in laws),
         'Bounded immutable set of enumerated source trees')
    groups,members={},{}
    for law in laws:
        nodes=parse(law.original_tree_bytes,131072)['policy_nodes']
        for state in law.states:
            if state.terminal_kind is not None:
                continue
            observation=state.actor_observation
            key=(law.model_scope,observation.original_public_history_sha256)
            view=(observation,tuple(law.predict(state.occurrence_id,a).retained_actor_mass for a in ACTIONS),
                  nodes[state.original_node_index]['policy_f32_hex'])
            need(groups.setdefault(key,view)==view,'Same model and original public history require the same actor')
            members.setdefault(key,[]).append(state.occurrence_id)
    return tuple(dict(model_scope=key[0],original_public_history_sha256=key[1],
                      occurrence_ids=tuple(value)) for key,value in sorted(members.items()))


def validate_law(law):
    need(type(law) is EnumeratedJointLaw,'Exact immutable model-law type')
    rebuilt=_build(law.source,law.original_tree_bytes)
    need(law==rebuilt,'Every typed field and paired branch agrees with the complete original tree')
    return dict(law_digest=law.law_digest,conditional_action_laws=45,conditional_atoms=81,
        decision_occurrences=9,terminal_occurrences=73,model_mass_units=1024,
        empirical_observation_count=None,iid_claimed=False,original_tree_bytes_retained=True,
        cross_context_observable_posterior_quotient_constructed=False)


def bellman_inputs(law, state_id, target, actions=ACTIONS):
    """Check a whole table; do not numerically solve or grant actor authority."""
    validate_law(law)
    need(type(target) is FrozenContinuation and target.law_digest==law.law_digest
         and target.reward_contract_sha256==REWARD_CONTRACT_SHA and target.eta==1.0,
         'This frozen natural profile uses the same exact law, eta1 and terminal-net-reward contract')
    need(type(actions) is tuple and actions==ACTIONS,'Complete original named action set; unknown/subset requests reject')
    state=law.state(state_id)
    need(state.terminal_kind is None,'No candidate actions after STOP or budget exhaustion')
    values=dict(target.entries)
    known={item.occurrence_id:item for item in law.states}
    need(set(values)<=set(known),'Unknown continuation state rejects')
    need(all(value==0.0 for key,value in values.items() if known[key].terminal_kind is not None),
         'All supplied terminal continuations are exactly zero; no repeated terminal reward')
    rows=tuple(law.predict(state_id,action) for action in actions)
    need({atom.successor_id for row in rows for atom in row.atoms}<=set(values),
         'Every successor for every legal candidate action needs a frozen continuation')
    return dict(schema='natural-enumerated-bellman-input-table-v1',law_digest=law.law_digest,
        model_scope=law.model_scope,reward_contract_sha256=REWARD_CONTRACT_SHA,
        target_digest=target.target_digest,eta_f64_bits=struct.pack('>d',target.eta).hex(),
        discount='1',state_occurrence_id=state_id,actor_observation=record(state.actor_observation),
        actions=[dict(action=row.action.value,retained_actor_mass=record(row.retained_actor_mass),
            atoms=[dict(**record(atom),continuation_f64_bits=struct.pack('>d',values[atom.successor_id]).hex())
                   for atom in row.atoms]) for row in rows],
        numerical_backup_executed=False,numerical_error_bound=None,population_error_bound=None,
        free_per_occurrence_argmax_is_only_a_relaxation=True,
        observable_posterior_control_qualified=False,production_Rust_consumer_integrated=False,
        utility_fee_already_in_net_reward=True,additional_utility_fee_allowed=False,authority='DENY_ALL')
