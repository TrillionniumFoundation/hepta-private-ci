"""Exact uniform-eight posterior kernels from complete audited occurrence laws."""
from fractions import Fraction as F
import hashlib

import a16_law_types as typed
import a16_tree as adapter
from a16_sources import postcheck_current as core_postcheck
from a16_posterior_types import (ACTIONS,Action,UNIFORM,PROFILE,CohortPrior,PublicHistory,
    PublicDecisionState,SourceOccurrence,PosteriorMember,PosteriorDistribution,
    ConditionalAtom,PublicConditionalLaw,ProjectedTerminal,FixedActorProjection,PosteriorModel)

need,sha,canonical,record=typed.need,typed.sha,typed.canonical,typed.record


def root_history_digest(observation):
    value=hashlib.sha256()
    for part in (observation.state_f32,observation.mask_f32):
        value.update(len(part).to_bytes(8,'big'))
        value.update(part)
    return value.hexdigest()


def _sources(laws):
    """Physical-history mass deliberately excludes every actor probability."""
    occurrences,mu,parent,roots,by_digest={},{},{},{},{}
    for law in laws:
        ld=law.law_digest
        by_digest[ld]=law
        for state in law.states:
            ref=SourceOccurrence(ld,law.source.context_index,state.occurrence_id,state)
            need(ref.key not in occurrences,'Every original occurrence has one source locator')
            occurrences[ref.key]=ref
        root=occurrences[(ld,law.root_state_id)]
        roots[ld]=root
        need(root.state.actor_observation.original_public_history_sha256
             ==root_history_digest(root.state.actor_observation),'Root identity uses only exact state/mask words')
        mu[root.key]=F(1,8)
        for action in ACTIONS[:4]:
            for atom in law.predict(law.root_state_id,action).atoms:
                child=occurrences[(ld,atom.successor_id)]
                need(child.state.terminal_kind is None and child.state.remaining_refines==1
                     and child.key not in parent and child.key not in mu,'Complete unique first-refinement decision source')
                mu[child.key]=F(1,8)*atom.model_mass.fraction()
                parent[child.key]=(root.key,action)
    decisions={key for key,ref in occurrences.items() if ref.state.terminal_kind is None}
    need(set(mu)==decisions and len(mu)==72 and len(parent)==64,'All eight roots and sixty-four child sources')
    return occurrences,mu,parent,roots,by_digest


def _public_states(laws,model_identity,occurrences,mu,roots):
    groups,digest_to_history={},{}
    by_digest={law.law_digest:law for law in laws}
    source_nodes={key:adapter.parse(law.original_tree_bytes,131072)['policy_nodes'] for key,law in by_digest.items()}
    for key in sorted(mu):
        ref=occurrences[key]
        root=roots[ref.law_digest].state.actor_observation
        obs=ref.state.actor_observation
        history=PublicHistory(root.state_f32,root.mask_f32,root.original_public_history_sha256,
                              obs.original_public_history_sha256,obs.visible_emissions)
        visible=history.visible_key
        need(digest_to_history.setdefault(obs.original_public_history_sha256,visible)==visible,
             'An original public history cannot merge distinct roots or action/emission histories')
        source_law=by_digest[ref.law_digest]
        actor=tuple(source_law.predict(ref.occurrence_id,a).retained_actor_mass.units for a in ACTIONS)
        pwords=source_nodes[ref.law_digest][ref.state.original_node_index]['policy_f32_hex']
        view=(history,obs,actor,pwords)
        group=groups.setdefault(visible,dict(view=view,members=[]))
        need(group['view']==view,'Same complete observable history requires the same state and original actor')
        group['members'].append(ref)
    states,posteriors,source_to_public=[],[],{}
    for visible,group in sorted(groups.items()):
        history,obs,_actor,_pwords=group['view']
        sid=sha(canonical(dict(model_identity=model_identity,history=record(history),observation=record(obs))))
        states.append(PublicDecisionState(model_identity,sid,history,obs))
        refs=tuple(sorted(group['members'],key=lambda r:(r.context_index,r.state.original_node_index)))
        total=sum(mu[r.key] for r in refs)
        members=tuple(PosteriorMember(ref,mu[ref.key],mu[ref.key]/total) for ref in refs)
        posteriors.append(PosteriorDistribution(sid,total,members))
        for ref in refs:
            need(ref.key not in source_to_public,'No source appears in two observable groups')
            source_to_public[ref.key]=sid
    need(set(source_to_public)==set(mu),'No source omitted by public grouping')
    return tuple(states),tuple(posteriors),source_to_public


def _kernels(laws,posteriors,occurrences,source_to_public,terminal_id):
    by_digest={law.law_digest:law for law in laws}
    result,coverage=[],set()
    for posterior in posteriors:
        for action in ACTIONS:
            atoms=[]
            units=None
            for member in posterior.members:
                source=member.source
                original=by_digest[source.law_digest].predict(source.occurrence_id,action)
                units=original.retained_actor_mass.units if units is None else units
                need(original.retained_actor_mass.units==units and original.retained_actor_mass.total_units==16,
                     'All members share the same observable actor rule')
                for atom in original.atoms:
                    target=occurrences[(source.law_digest,atom.successor_id)]
                    successor=(terminal_id if target.state.terminal_kind is not None else source_to_public[target.key])
                    key=(source.key,action,atom.successor_id)
                    need(key not in coverage,'No duplicated source action/innovation atom')
                    coverage.add(key)
                    atoms.append(ConditionalAtom(member.conditional_mass*atom.model_mass.fraction(),
                                                 successor,atom,source,target))
            result.append(PublicConditionalLaw(posterior.public_state_id,action,units,tuple(atoms)))
    expected={((ld,row.state_id),row.action,atom.successor_id)
              for ld,law in by_digest.items() for row in law.action_laws for atom in row.atoms}
    need(coverage==expected and len(coverage)==648,'Every source branch is retained once with its paired reward')
    return tuple(result)


def _verify_bayes(states,posteriors,kernels,source_to_public,parent):
    public={state.public_state_id:state for state in states}
    posterior={row.public_state_id:row for row in posteriors}
    incoming={}
    for row in kernels:
        state=public[row.public_state_id]
        if state.observation.remaining_refines!=2 or row.action is Action.STOP:
            continue
        grouped={}
        for atom in row.atoms:
            need(atom.original_atom.net_reward_exact==0 and atom.original_atom.net_reward_q32_raw==0,
                 'Ordinary physical posterior is used only before zero intermediate reward')
            child=atom.successor_public_state_id
            need(child in public and public[child].observation.remaining_refines==1,
                 'First refinement reaches a public child decision')
            values=grouped.setdefault(child,{})
            key=atom.successor_source.key
            need(key not in values,'Each successor source appears once for its public parent action')
            values[key]=atom.model_mass
            recorded_parent,action=parent[key]
            need(source_to_public[recorded_parent]==row.public_state_id and action is row.action,
                 'Complete public child history retains its actual parent and selected action')
        need(sum(sum(v.values()) for v in grouped.values())==1,'Complete observation transition law')
        for child,values in grouped.items():
            parent_action=(row.public_state_id,row.action)
            need(incoming.setdefault(child,parent_action)==parent_action,
                 'Do not merge histories from different public roots or actions')
            probability=sum(values.values())
            expected={v.source.key:v.conditional_mass for v in posterior[child].members}
            need(probability>0 and {key:value/probability for key,value in values.items()}==expected,
                 'Exact successor posterior follows the paired physical transition, not rounded weights')
    children={state.public_state_id for state in states if state.observation.remaining_refines==1}
    need(set(incoming)==children,'Every public child posterior has its complete physical predecessor law')


def _project(laws,states,roots,kernels,terminal_id,model_identity):
    """Marginalize to public children before applying their source posterior."""
    tables={(row.public_state_id,row.action):row for row in kernels}
    source_order=tuple(law.law_digest for law in laws)
    expected={ld:adapter.flatten(law) for ld,law in zip(source_order,laws)}
    found={}
    def terminal(atom,mass):
        source=atom.successor_source
        state=source.state
        need(atom.successor_public_state_id==terminal_id and state.terminal_kind is not None,
             'No continuation after a terminal reward')
        index=state.original_leaf_index
        key=(source.law_digest,index)
        original=expected[source.law_digest][index]
        need(key not in found and mass==original['model_mass'].fraction()/8,
             'Each original tree/leaf retains exactly its mass over 8192')
        units=mass*8192
        need(units.denominator==1 and atom.original_atom.original_leaf_index==index
             and atom.original_atom.net_reward_exact==original['net_reward_exact']
             and atom.original_atom.net_reward_q32_raw==original['net_reward_q32_raw']
             and state.output_payload_ids==original['output_payload_ids']
             and atom.original_atom.terminal_full_fee==typed.FEES[original['depth']]
             and state.remaining_refines==2-original['depth'],
             'Joint reward, one full fee, path, cache and unused budget remain paired')
        found[key]=ProjectedTerminal(source.law_digest,source.context_index,index,mass,units.numerator,
            original['net_reward_exact'],original['net_reward_q32_raw'],original['original_path'],
            state.output_payload_ids,state.remaining_refines)
    for root,root_mass in roots:
        for action in ACTIONS:
            first=tables[(root,action)]
            if action is Action.STOP:
                for atom in first.atoms:
                    terminal(atom,root_mass*first.actor_mass*atom.model_mass)
                continue
            # Keeping a particular incoming hidden source here would incorrectly
            # resample it from the whole posterior at the next decision.
            public_reach={}
            for atom in first.atoms:
                sid=atom.successor_public_state_id
                need(sid!=terminal_id,'Two-refinement profile has a genuine first child decision')
                public_reach[sid]=public_reach.get(sid,F(0))+atom.model_mass
            for child,observation_probability in public_reach.items():
                for next_action in ACTIONS:
                    second=tables[(child,next_action)]
                    for atom in second.atoms:
                        terminal(atom,root_mass*first.actor_mass*observation_probability
                                 *second.actor_mass*atom.model_mass)
    keys={(ld,index) for ld in source_order for index in range(73)}
    need(set(found)==keys and len(found)==584,'All fixed-actor terminal source leaves retained')
    rows=tuple(found[(ld,index)] for ld in source_order for index in range(73))
    return FixedActorProjection(model_identity,rows)


def build_posterior(laws, prior=UNIFORM):
    core_postcheck()
    need(type(laws) is tuple and len(laws)==8 and all(type(v) is typed.ProposalJointLaw for v in laws),
         'Exactly eight immutable admitted occurrence laws, with no selected subset')
    for law in laws:
        adapter.validate_law(law)
    adapter.verify_public_groups(laws)
    cohort=CohortPrior(tuple(v.law_digest for v in laws),prior,tuple(v.source for v in laws),typed.REWARD_CONTRACT_SHA)
    identity=sha(canonical(dict(profile=PROFILE,cohort_prior=cohort.identity,
                               physical_model_scope=laws[0].model_scope,reward_contract=typed.REWARD_CONTRACT_SHA)))
    terminal_id=sha(canonical(dict(model=identity,absorbing_terminal=True)))
    occurrences,mu,parent,source_roots,_by_digest=_sources(laws)
    states,posteriors,source_to_public=_public_states(laws,identity,occurrences,mu,source_roots)
    kernels=_kernels(laws,posteriors,occurrences,source_to_public,terminal_id)
    _verify_bayes(states,posteriors,kernels,source_to_public,parent)
    root_ids={v.public_state_id for v in states if v.observation.remaining_refines==2}
    roots=tuple(sorted((p.public_state_id,p.unnormalized_mass) for p in posteriors if p.public_state_id in root_ids))
    projection=_project(laws,states,roots,kernels,terminal_id,identity)
    model=PosteriorModel(cohort,laws,identity,states,roots,posteriors,kernels,terminal_id,projection)
    core_postcheck()
    return model


def validate_posterior(model):
    need(type(model) is PosteriorModel,'Exact immutable posterior-model type')
    rebuilt=build_posterior(model.source_laws,model.cohort.weights)
    need(model==rebuilt,'Every posterior/kernel/projection field equals its complete immutable source reconstruction')
    return dict(profile=PROFILE,model_identity=model.model_identity,cohort_prior_identity=model.cohort.identity,
        roots=len(model.root_distribution),public_decision_states=len(model.decision_states),
        source_decision_occurrences=72,source_conditional_atoms=648,projected_original_leaves=584,
        exact_batch_mass_units=8192,all_five_actions_retained=True,posterior_control_table_constructed=True,
        neural_or_codec_execution=False,numerical_Bellman_backup=False,
        prior_source_attestation_is_not_independently_reauthenticated=True,authority='DENY_ALL')


def conditional_table(model, public_state_id, actions=ACTIONS):
    need(type(actions) is tuple and actions==ACTIONS,'All five candidate actions are required')
    validate_posterior(model)
    return tuple(model.predict(public_state_id,action) for action in actions)
