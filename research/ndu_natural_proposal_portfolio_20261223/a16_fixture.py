"""Prospective synthetic media and explicitly mocked outer a16 attestation only."""
from fractions import Fraction as F
import json
import struct

from a16_sources import load_once
from a16_law_types import (A16_READER_SHA,CORE_SHA,NUMERIC_PROTOCOL_SHA,canonical,record,sha)
from a16_model_types import canonical as math_canonical
from a16_evidence import (INHERITED_READER_SHA,STAGES,CheckpointBinding,BatchBinding,
                          ProposalArtifactBinding,ProposalTreeWitness)


def tagged(value):
    return sha(('synthetic-a16-qualification:'+value).encode())


def plain(value):
    return json.loads(math_canonical(value))


def helpers(context):
    key = 'qualification_base/qualify_codec_tree.py'
    return load_once('a16_codec_fixture',context['paths'][key],context['words'][key])


def synthetic_batch(stage, checkpoint_sha, context, restored):
    helper,codec,tree = helpers(context),context['modules']['audit_codec'],context['modules']['audit_tree']
    files,raws,checks,targets = {},[],[],[]
    shared,all_atoms = {},[]
    totals = dict(failure=F(0),G=F(0),fee=F(0),reward=F(0))
    modal,depths = [F(0)]*4,[F(0)]*3
    nonempty = restored and stage != 'initial'
    for position in range(8):
        output_media,values = helper.synthetic_media()
        local,document,mask = helper.fixture(output_media,values)
        context_index = position+8
        target_media = [b'OK' if position < 4 else b'NO',*output_media[1:]]
        decoded_targets = [codec.decode(i,raw) for i,raw in enumerate(target_media)]
        target_hashes = [sha(raw) for raw in target_media]
        for i,raw in enumerate(target_media):
            files['synthetic_targets/%02d/%d' % (context_index,i)] = raw
        for index,payload in enumerate(document['payloads']):
            mode = codec.MODES.index(payload['mode'])
            if mode == 0:
                raw = (b'NO' if index == 13 else b'OK') if nonempty else b''
            else:
                raw = output_media[mode]
            decoded = codec.decode(mode,raw)
            name = 'objects/%d/' % mode+sha(raw)+codec.EXTENSIONS[mode]
            files[name] = raw
            payload.update(bytes=len(raw),sha256=sha(raw),decoded_valid=decoded[0],
                decode_status=decoded[2],quality=codec.pair(codec.quality(mode,decoded,decoded_targets[mode])),
                feedback_f64_hex=codec.feedback_words(mode,decoded).hex(),
                original_file=dict(name=name,bytes=len(raw),sha256=sha(raw)))
        group = 0 if position < 3 else 1 if position < 6 else 2
        state = struct.pack('<16f',*([group/8]*16))
        rootkey = (state,mask)
        document['policy_nodes'][0].update(state_f32_hex=state.hex(),
                                           public_history_sha256=helper.digest(rootkey))
        document.update(context_index=context_index,target_sha256=target_hashes,
                        initial_public_sha256=helper.digest(rootkey))
        for index,branch in enumerate(document['first_branches']):
            action = index//2
            raw = files[document['payloads'][4+9*index]['original_file']['name']]
            key = helper.digest(rootkey+(bytes([action]),raw))
            branch['public_key'] = key
            document['policy_nodes'][index+1].update(public_history_sha256=key,
                state_f32_hex=struct.pack('<16f',*([0.5+action/10]*16)).hex())
        for leaf in document['leaves']:
            qualities = [F(*map(int,document['payloads'][i]['quality'])) for i in leaf['payload_ids']]
            joint = sum(qualities)/8+min(qualities)/2
            fee = F((10,15,19)[leaf['depth']],64)
            reward = joint-fee
            leaf.update(quality=codec.pair(joint),fee=codec.pair(fee),reward=codec.pair(reward),
                        reward_q32_raw=round(reward*(1 << 32)))
            mass = F(leaf['count'],8192)
            complete = all(document['payloads'][i]['decoded_valid']
                and (document['payloads'][i]['mode'] != 'text' or document['payloads'][i]['bytes'] > 0)
                for i in leaf['payload_ids'])
            totals['failure'] += mass*int(not complete)
            totals['G'] += mass*joint
            totals['fee'] += mass*fee
            totals['reward'] += mass*reward
            depths[leaf['depth']] += mass
            for i,q in enumerate(qualities):
                modal[i] += mass*q
        checked = tree.verify_tree(files.__getitem__,document,decoded_targets,mask_f32=mask,
            context_index=context_index,target_sha256=target_hashes,shared_public=shared)
        all_atoms.extend(checked['atoms'])
        raw = canonical(document)
        raws.append(raw);checks.append(plain(checked));targets.append(target_hashes)
    interval = context['modules']['interval'].enclosure(all_atoms)
    prefix = 'actual/'+stage
    actual = dict(schema='natural-proposal-actual-evaluation-v1',prefix=prefix,
        checkpoint_sha256=checkpoint_sha,context_indices=list(range(8,16)),target_sha256=targets,
        tree_sha256=list(map(sha,raws)),atoms=584,total_mass=8192,
        failure_mass=codec.pair(totals['failure']),exact_modal_quality=list(map(codec.pair,modal)),
        exact_joint_quality=codec.pair(totals['G']),exact_fee=codec.pair(totals['fee']),
        exact_reward=codec.pair(totals['reward']),depth_masses=list(map(codec.pair,depths)),
        explicit_stop_mass=codec.pair(depths[0]+depths[1]),
        ce_interval={key:codec.pair(interval[key]) for key in ('lower','upper')},
        fixture_only=True,outer_original_runtime_and_full_checkpoint_attestation_mocked=True)
    independent = dict(passed=True,prefix=prefix,context_indices=list(range(8,16)),
        trees=8,atom_count=584,total_count=8192,
        tree_json_identities=[dict(bytes=len(raw),sha256=sha(raw)) for raw in raws],
        fixture_only=True,actual_stdlib_synthetic_tree_checks=checks,
        full_original_a16_archive_runtime_checkpoint_gate_executed=False)
    return BatchBinding(prefix,checkpoint_sha,canonical(actual),canonical(independent)),tuple(raws),files


def selection(stage,checkpoints,anchor,accepted):
    steps = (8,32) if stage == 'supervised' else (1,2)
    first = next((step for step,ok in zip(steps,accepted) if ok),None)
    selected = anchor if first is None else checkpoints[stage+'_%02d' % first].whole_sha256
    return dict(schema='natural-proposal-fixed-first-pass-selection-v1',stage=stage,
        anchor_checkpoint_sha256=anchor,all_fixed_candidates_scored_before_selection=True,
        evaluation_data_used=False,selected_step=first,selected_checkpoint_sha256=selected,
        retained_anchor=first is None,candidates=[dict(step=step,
        checkpoint_sha256=checkpoints[stage+'_%02d' % step].whole_sha256,gate=dict(accepted=ok))
        for step,ok in zip(steps,accepted)],fixture_only=True,
        original_actual_selection_arithmetic_replayed=False)


def synthetic_artifact(count, context):
    if type(count) is not int or count not in (1,3,5):
        raise ValueError('Prospective complete synthetic schedule only')
    mode = 'qualify-only' if count == 1 else 'capability-train'
    checkpoints,batches,all_trees,files = [],[],{},{}
    archive_sha,archive_bytes = tagged('no-actual-archive'),37
    config_sha,build_sha = tagged('mock-config'),tagged('mock-build')
    for i,stage in enumerate(STAGES[:count]):
        cp_sha = tagged('checkpoint-'+stage)
        checked = dict(arm='phase_trainable',parameters=827147,active_parameters=827147,
            bytes=4*827147,whole_sha256=cp_sha,all_stored_words_finite=True,
            all_declared_parameter_boxes_checked=True,
            fixture_only=True,full_parameter_words_or_original_initial_seal_reproduced=False)
        parent = None if i == 0 else checkpoints[0].whole_sha256
        if i == 3:
            parent = checkpoints[1].whole_sha256
        if i == 4:
            parent = checkpoints[3].whole_sha256
        cp = CheckpointBinding(stage,cp_sha,4*827147,tagged('layout-'+stage),canonical(checked),parent,i == 4)
        checkpoints.append(cp)
        batch,trees,media = synthetic_batch(stage,cp_sha,context,count == 5)
        batches.append(batch);files.update(media)
        for j,raw in enumerate(trees):
            all_trees[batch.prefix+'/tree_%02d.json' % j] = raw
    schedule = dict(mode=mode,arm='phase_trainable',fresh_new_complete_schedule=True,
        inherited_b86_complete_schedule_executed=False,actual_batches=count,
        checkpoints=[json.loads(v.checked_json) for v in checkpoints],
        batches=[dict(actual=b.actual,independent=b.independent) for b in batches])
    if count == 1:
        schedule['parameter_updates'] = 0
    else:
        by_stage = {c.stage:c for c in checkpoints}
        warm = selection('supervised',by_stage,checkpoints[0].whole_sha256,
                         (True,True) if count == 5 else (False,False))
        schedule['supervised_selection'] = warm
        final = warm['selected_checkpoint_sha256']
        if count == 5:
            joint = selection('joint',by_stage,final,(True,True))
            schedule['joint_selection'] = joint
            final = joint['selected_checkpoint_sha256']
        schedule['final_checkpoint'] = dict(sha256=final)
    source = dict(configuration_sha256=config_sha,build_receipt_sha256=build_sha,
        core_snapshot_sha256=CORE_SHA,original_core_files=21,original_core_bytes=182756,
        numerical_protocol_sha256=NUMERIC_PROTOCOL_SHA,
        entry_sha256=tagged('mock-entry'),producer_manifest_sha256=tagged('mock-producer'))
    audit_manifest = tagged('mock-audit-output-manifest')
    terminal = dict(schema='natural-proposal-independent-complete-artifact-audit-v1',
        passed=True,verification_passed=True,finalization_complete=True,finalization_pending=False,
        source_manifest_sha256=A16_READER_SHA,inherited_reader_manifest_sha256=INHERITED_READER_SHA,
        old_b86_complete_pass_relabelled=False,mode=mode,
        original_archive=dict(bytes=archive_bytes,sha256=archive_sha),
        output_manifest=dict(sha256=audit_manifest),source_binding=source,schedule=schedule,
        fixture_only=True,real_complete_a16_audit_or_runtime_executed=False)
    raw_terminal = canonical(terminal)
    gate = dict(schema='natural-proposal-independent-audit-completion-gate-v1',passed=True,
        original_process_exit_code=0,complete_actual_namespace=True,source_manifest_sha256=A16_READER_SHA,
        original_archive_sha256=archive_sha,audit_result=dict(name='TERMINAL.private.json',
            bytes=len(raw_terminal),sha256=sha(raw_terminal)),
        fixture_only=True,real_completion_gate_executed=False)
    binding = ProposalArtifactBinding(context['source_manifest_sha256'],tagged('mock-input-spec'),
        archive_sha,archive_bytes,raw_terminal,audit_manifest,canonical(gate),tagged('mock-audit-process'),
        config_sha,build_sha,tuple(checkpoints),tuple(batches))
    return dict(binding=binding,trees=all_trees,media=files,
        fixture_scope=dict(real_natural_bank_or_outcome_read=False,
            actual_source_pin_admission=True,synthetic_media_and_rational_arithmetic=True,
            original_outer_archive_checkpoint_and_runtime_attestation_mocked=True))


def witnesses(scenario,index):
    binding = scenario['binding']
    prefix = binding.batches[index].prefix
    return tuple(ProposalTreeWitness(binding,index,i,scenario['trees'][prefix+'/tree_%02d.json' % i])
                 for i in range(8))


class FixtureBundle:
    def __init__(self,trees):
        self.trees = trees

    def read(self,name,cap):
        raw = self.trees[name]
        if len(raw) > cap:
            raise ValueError('Synthetic original tree exceeds actual source cap')
        return raw
