"""First-run, standard-library synthetic posterior qualification; no real bank."""
import argparse
from dataclasses import FrozenInstanceError,fields,replace
from fractions import Fraction as F
import json
from pathlib import Path
import platform
import struct
import sys
import time

from qualification_io import Output
from posterior_sources import typed,adapter,read,core_postcheck,CORE_ROOT,CORE_IDENTITIES
from posterior_types import (ACTIONS,Action,UNIFORM,ActorInputs,ConditionalAtom,
    PublicHistory,PosteriorDistribution,PosteriorModel)
from posterior_constructor import build_posterior,validate_posterior,conditional_table
from posterior_fixture import synthetic_laws,helper_postcheck,HELPER_IDENTITIES,READER

ROOT=Path(__file__).resolve().parent


def rejected(function):
    try:
        function()
    except (ValueError,KeyError,TypeError,FrozenInstanceError):
        return
    raise AssertionError('Malformed synthetic posterior contract accepted')


def require(condition,message):
    if not condition:
        raise AssertionError(message)


def qualification(output,checks):
    def passed(name):
        checks.append(dict(case=name,passed=True))
    laws,files,audit_raw=synthetic_laws()
    for name,raw in sorted(files.items()):
        output.write('fixture/'+name,raw)
    output.write('fixture/MOCK_PROVENANCE_AUDIT.json',audit_raw)
    output.json('fixture/SCOPE.json',dict(synthetic_only=True,independent_media_tree_checks=8,
        archive_checkpoint_runtime_full_audit_attestations='explicitly mocked',
        neural_head_or_CE_interval_execution=False,real_bank_or_results_read=False))
    model=build_posterior(laws)
    output.json('posterior/PRIVATE_MODEL_RECORD.json',model.to_private_record())
    summary=validate_posterior(model)
    output.json('posterior/SUMMARY.json',summary)
    require(len(model.decision_states)==18 and len(model.root_distribution)==3
            and len(model.conditional_laws)==90,'Three roots and fifteen distinct complete child histories')
    require(sum(len(p.members) for p in model.posteriors)==72
            and sum(len(row.atoms) for row in model.conditional_laws)==648,'Complete original sources')
    require(sum(len(law.states) for law in laws)==656,'Eight complete eighty-two-state occurrence graphs')
    passed('eight_actual_synthetic_media_trees_to_18_public_states_90_kernels_648_atoms')
    public={state.public_state_id:state for state in model.decision_states}
    posteriors={p.public_state_id:p for p in model.posteriors}
    roots={struct.unpack('<f',public[key].observation.state_f32[:4])[0]:(key,mass)
           for key,mass in model.root_distribution}
    require({key:value[1] for key,value in roots.items()}=={0.0:F(3,8),.125:F(3,8),.25:F(1,4)},
            'Initial public law is the exact original uniform cohort marginal')
    root=roots[0.0][0]
    require(tuple(m.conditional_mass for m in posteriors[root].members)==(F(1,3),)*3,
            'Three-source posterior remains exact one-third')
    require(all(m.actor_free_history_mass==F(1,8) for m in posteriors[root].members),
            'Root physical-history prior has no actor multiplier')
    passed('uniform_eight_prior_3_3_2_root_groups_and_exact_one_third_posterior')
    text=model.predict(root,Action.REFINE_TEXT)
    text_children={atom.successor_public_state_id for atom in text.atoms}
    require(len(text_children)==2,'Different visible text emissions remain distinct')
    for child in text_children:
        require(sum(a.model_mass for a in text.atoms if a.successor_public_state_id==child)==F(1,2),
                'Physical visible text observation probability')
        require(tuple(m.conditional_mass for m in posteriors[child].members)==(F(1,3),)*3,
                'Visible sign-specific text branch still has a three-source posterior')
    image=model.predict(root,Action.REFINE_IMAGE)
    image_children={atom.successor_public_state_id for atom in image.atoms}
    require(len(image_children)==1 and len(image.atoms)==6,'Colliding hidden signs are not actor states')
    image_child=next(iter(image_children))
    require(tuple(m.conditional_mass for m in posteriors[image_child].members)==(F(1,6),)*6,
            'Six hidden source/sign members have exact one-sixth posterior')
    require({m.actor_free_history_mass for m in posteriors[image_child].members}=={F(1,16)},
            'First innovation contributes one-half without the actor factor')
    passed('sign_collision_and_distinct_emission_Bayes_updates_retain_one_sixth_and_one_third')
    image_states=[s for s in model.decision_states if s.history.visible_emissions
                  and s.history.visible_emissions[0].action is Action.REFINE_IMAGE]
    require(len(image_states)==3 and len({s.observation.state_f32 for s in image_states})==1
            and len({s.public_state_id for s in image_states})==3,'Equal current hidden vectors cannot erase root history')
    require(len({public[key].observation.state_f32 for key in text_children})==1,
            'Visible emissions distinguish otherwise equal current hidden vectors')
    passed('full_root_action_emission_history_prevents_latent_only_state_coarsening')
    rows=conditional_table(model,root)
    require(tuple(row.action for row in rows)==ACTIONS and sum(row.retained_actor_units for row in rows)==16,
            'The consumer obtains all five source actions and their common actor rule')
    require(all(sum(a.model_mass for a in row.atoms)==1 for row in model.conditional_laws),
            'Every conditional probability law is exactly normalized')
    require(all(type(a.model_mass) is F for row in model.conditional_laws for a in row.atoms),
            'No floating posterior masses')
    passed('all_five_candidate_laws_exact_normalization_and_fixed_actor_units')
    seen=set();source_by_digest={law.law_digest:law for law in laws}
    for row in model.conditional_laws:
        for atom in row.atoms:
            key=(atom.source.law_digest,atom.source.occurrence_id,row.action,atom.successor_source.occurrence_id)
            require(key not in seen,'Unique original conditional source')
            seen.add(key)
            source=source_by_digest[atom.source.law_digest]
            original=source.predict(atom.source.occurrence_id,row.action)
            require(atom.original_atom in original.atoms,'Reward remains paired with its actual source successor')
    require(len(seen)==648,'All source conditionals retained')
    heterogeneous=model.predict(roots[.125][0],Action.STOP)
    require(len({a.original_atom.net_reward_exact for a in heterogeneous.atoms})>1
            and {a.successor_public_state_id for a in heterogeneous.atoms}=={model.terminal_public_state_id},
            'Same public terminal retains distinct private rewards instead of their mean')
    passed('complete_source_coverage_and_joint_reward_successor_pairing_not_reward_averaging')
    projected=model.fixed_actor_projection.terminals
    for i,law in enumerate(laws):
        original=json.loads(law.original_tree_bytes)['leaves']
        selected=projected[73*i:73*(i+1)]
        require(len(selected)==73,'Each source tree retains every original leaf')
        for index,(leaf,term) in enumerate(zip(original,selected)):
            require((term.law_digest,term.context_index,term.original_leaf_index)==(law.law_digest,i+8,index)
                and term.model_mass==F(leaf['count'],8192) and term.mass_units_8192==leaf['count']
                and term.net_reward_exact==F(*map(int,leaf['reward']))
                and term.net_reward_q32_raw==leaf['reward_q32_raw']
                and term.original_path==tuple(leaf['path']) and term.output_payload_ids==tuple(leaf['payload_ids'])
                and term.remaining_refines==2-leaf['depth'],'Exact source leaf law, not just moments')
    require(sum(t.model_mass for t in projected)==1 and sum(t.mass_units_8192 for t in projected)==8192,
            'No hidden-source cross multiplication or duplicated terminal mass')
    passed('all_584_fixed_actor_leaves_exact_counts_rewards_Q32_paths_outputs_and_budget')
    for row in model.conditional_laws:
        for atom in row.atoms:
            a=atom.original_atom;s=atom.successor_source.state
            if s.terminal_kind is None:
                require(a.net_reward_exact==0 and a.terminal_full_fee is None,'Zero intermediate reward')
            else:
                require(a.terminal_full_fee==typed.FEES[2-s.remaining_refines]
                        and a.net_reward_exact==a.terminal_quality-a.terminal_full_fee,'Full fee paid once at terminal')
    require({t.remaining_refines for t in projected}=={0,1,2},'STOP preserves unspent refinement budget')
    stop=heterogeneous.atoms[0].original_atom
    rejected(lambda:replace(stop,net_reward_exact=stop.net_reward_exact-stop.terminal_full_fee))
    passed('zero_intermediate_rewards_one_full_terminal_fee_and_no_double_charge')
    require({f.name for f in fields(ActorInputs)}=={'history','observation'},'No actor identity/provenance labels')
    for state in model.decision_states:
        inputs=model.actor_inputs(state.public_state_id)
        require(type(inputs) is ActorInputs and inputs.history==state.history
                and inputs.observation==state.observation,'Separate actual actor feature view')
    rejected(lambda:model.actor_inputs(laws[0].root_state_id))
    rejected(lambda:model.actor_inputs(model.terminal_public_state_id))
    rejected(lambda:model.predict('0'*64,Action.STOP))
    rejected(lambda:model.predict(root,'unknown'))
    rejected(lambda:conditional_table(model,root,ACTIONS[:-1]))
    passed('actor_view_excludes_context_sign_target_and_model_labels_rejects_private_or_missing_actions')
    for bad in (laws[:-1],laws+(laws[0],),(laws[0],)*8,laws[::-1],list(laws)):
        rejected(lambda bad=bad:build_posterior(bad))
    for prior in ([F(1,8)]*8,(.125,)*8,(F(1,4),)*8,UNIFORM[:-1]):
        rejected(lambda prior=prior:build_posterior(laws,prior))
    other=replace(laws[0].source,generator_checkpoint_sha256=typed.sha(b'OTHER_SYNTHETIC_MODEL'))
    mixed=adapter._build(other,laws[0].original_tree_bytes)
    rejected(lambda:build_posterior((mixed,)+laws[1:]))
    passed('full_ordered_cohort_exact_uniform_prior_and_one_model_identity_required')
    # Negative record deliberately has mocked provenance; it is not represented
    # as a newly audited real source. The old structural core accepts its own
    # local topology, while this new full-history consistency gate rejects it.
    bad_tree=json.loads(laws[0].original_tree_bytes)
    other_tree=json.loads(laws[3].original_tree_bytes)
    for branch in (2,3):
        key=other_tree['policy_nodes'][branch+1]['public_history_sha256']
        bad_tree['policy_nodes'][branch+1]['public_history_sha256']=key
        bad_tree['first_branches'][branch]['public_key']=key
    bad_raw=typed.canonical(bad_tree)
    output.write('negative_fixtures/forged_cross_root_history.json',bad_raw)
    forged=adapter._build(replace(laws[0].source,original_tree_sha256=typed.sha(bad_raw)),bad_raw)
    adapter.verify_public_groups((forged,)+laws[1:])
    rejected(lambda:build_posterior((forged,)+laws[1:]))
    passed('forged_same_digest_across_distinct_roots_rejected_despite_equal_current_latents')
    rejected(lambda:replace(model,decision_states=list(model.decision_states)))
    rejected(lambda:replace(model,conditional_laws=model.conditional_laws[:-1]))
    state=model.decision_states[0]
    rejected(lambda:replace(state.history,root_state_f32=bytearray(state.history.root_state_f32)))
    rejected(lambda:replace(state.history,visible_emissions=list(state.history.visible_emissions)))
    rejected(lambda:replace(state.history,root_state_f32=struct.pack('<16f',*([float('nan')]*16))))
    rejected(lambda:setattr(model,'model_identity','0'*64))
    posterior=posteriors[root]
    rejected(lambda:replace(posterior,members=posterior.members[:-1]))
    rejected(lambda:replace(posterior.members[0],conditional_mass=.333333333333))
    passed('immutable_nested_contract_rejects_lists_bytearrays_nonfinite_and_incomplete_support')
    target_row=next(row for row in model.conditional_laws if row.action is Action.STOP)
    atom=target_row.atoms[0];old=atom.original_atom
    q=old.terminal_quality-F(1,128);reward=q-old.terminal_full_fee
    altered=replace(old,terminal_quality=q,net_reward_exact=reward,net_reward_q32_raw=round(reward*(1<<32)))
    new_atom=replace(atom,original_atom=altered)
    new_row=replace(target_row,atoms=(new_atom,)+target_row.atoms[1:])
    corrupted=replace(model,conditional_laws=tuple(new_row if row is target_row else row for row in model.conditional_laws))
    rejected(lambda:validate_posterior(corrupted))
    rejected(lambda:conditional_table(corrupted,root))
    passed('source_reconstruction_rejects_validly_typed_but_repaired_reward_pair_corruption')
    alternate,alternate_files,alternate_audit=synthetic_laws(alternate_target=True)
    for name,raw in sorted(alternate_files.items()):
        output.write('alternate_target_fixture/'+name,raw)
    output.write('alternate_target_fixture/MOCK_PROVENANCE_AUDIT.json',alternate_audit)
    other=build_posterior(alternate)
    require(model.model_identity!=other.model_identity and model.cohort.identity!=other.cohort.identity,
            'Changed private target/source/cohort law must create another model identity')
    old_inputs={s.history.visible_key:model.actor_inputs(s.public_state_id) for s in model.decision_states}
    new_inputs={s.history.visible_key:other.actor_inputs(s.public_state_id) for s in other.decision_states}
    require(old_inputs==new_inputs,'Different target binding does not leak into actor feature inputs')
    output.json('posterior/ALTERNATE_TARGET_IDENTITY.json',dict(model_identity=other.model_identity,
        cohort_prior_identity=other.cohort.identity,actor_inputs_equal=True,alternate_target_is_synthetic=True))
    passed('cohort_target_model_identity_changes_while_all_public_actor_inputs_remain_equal')
    require(not any(name.split('.')[0] in {'torch','numpy','scipy','mpmath','transformers'} for name in sys.modules),
            'No ML or scientific numerical package import')
    core_postcheck();helper_postcheck()
    passed('standard_library_only_and_all_frozen_core_reader_fixture_sources_unchanged')
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();output=Output(args.output)
    started=time.monotonic();checks=[]
    manifest_raw=read(ROOT/'SOURCE_MANIFEST.json',65536);manifest=json.loads(manifest_raw)
    identities={}
    for name,item in manifest['files'].items():
        raw=read(ROOT/name)
        require(item==dict(bytes=len(raw),sha256=typed.sha(raw)),'Exact frozen qualification source closure')
        output.write('sources/posterior/'+name,raw);identities[name]=item
    output.write('sources/posterior/SOURCE_MANIFEST.json',manifest_raw)
    for name,size,digest in CORE_IDENTITIES:
        raw=read(CORE_ROOT/name);require(len(raw)==size and typed.sha(raw)==digest,'Core source snapshot')
        output.write('sources/core/'+name,raw)
    for name,size,digest in HELPER_IDENTITIES:
        raw=read(READER/name);require(len(raw)==size and typed.sha(raw)==digest,'Reader fixture source snapshot')
        output.write('sources/reader_fixture/'+name,raw)
    result=dict(schema='natural-observable-posterior-synthetic-qualification-v1',tests_passed=False,
        source_manifest_sha256=typed.sha(manifest_raw),sources=identities,
        python=platform.python_version(),checks=checks,real_natural_bank_or_results_read=False,
        ML_or_neural_forward_executed=False,real_model_quality_or_training_claimed=False,
        archive_checkpoint_runtime_attestation_is_mock=True,
        actual_independent_synthetic_media_tree_checks_per_fixture=8,authority='DENY_ALL')
    try:
        result['posterior_summary']=qualification(output,checks)
        require(read(ROOT/'SOURCE_MANIFEST.json',65536)==manifest_raw,'Frozen manifest unchanged')
        require(all(typed.sha(read(ROOT/name))==row['sha256'] for name,row in identities.items()),'Own source postcheck')
        result['tests_passed']=True
    except BaseException as error:
        result.update(error_type=type(error).__name__,error=str(error))
        output.failure(error)
    result.update(checks_completed=len(checks),wall_seconds=time.monotonic()-started)
    try:
        terminal=output.finish(result)
    except BaseException as error:
        output.finalization_failure(error)
        return 2
    print(json.dumps(dict(passed=terminal['passed'],checks_completed=len(checks),
                         wall_seconds=result['wall_seconds']),sort_keys=True))
    return 0 if terminal['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
