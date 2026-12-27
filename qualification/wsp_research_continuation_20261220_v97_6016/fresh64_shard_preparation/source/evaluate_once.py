"""E: three frozen complete Actors on all G states; no sampler or search."""
import hashlib
import json
import struct
import time
from shard_contract import fixed_shard
from shared import (need, pin, canonical, sources, interfaces, unpack_models,
                    dependency, FrameSink, read_frames, f64bytes, first_legal,
                    MODELS, LAWS, DOMAINS, MAX_LAW_STATES, MAX_WORLD_STATES)

PROJECTION = struct.Struct('<Bdd')
HEADER = struct.Struct('<4sI32s32s')


def prepare(np, cfg, inputs, outputs, budget, parent_sources, counts):
    prior = dependency(inputs, cfg, 'G')
    need(prior['scientific_result']['worlds'] == 64
         and prior['scientific_result']['three_model_pins'] == cfg['model_pins'], 'fixed G cohort/models')
    partition, shard = fixed_shard(cfg, prior)
    root = sources(inputs, cfg, outputs.root, budget)
    api = interfaces(np, root, parent_sources['fresh_interfaces_4304.py'])
    artifacts = unpack_models(inputs, np, cfg)
    policies = {name: api.Actor(artifacts[name]) for name in MODELS}
    publics = json.loads(inputs.read('G_publics'))
    need(publics['schema'] == 'fixed-known5520-postselection-publics-v1'
         and len(publics['worlds']) == 64 and publics['history'] == cfg['history_pin'], 'all fixed original publics')
    counts.update(Actor_calls_started=0, Actor_calls_completed=0, extra_representation_started=0,
                  extra_representation_completed=0, law_states=0, completed_worlds=0,
                  hidden_word_comparisons=0, protected_return_word_comparisons=0,
                  complete_full_return_words=0, new_draws=0, optimizers_or_training=0,
                  expected_Actor_calls=3*shard['law_states'],
                  expected_extra_representation_calls=2*shard['law_states'], G_frames_verified=0)
    return dict(source_root=root, api=api, policies=policies, publics=publics['worlds'], prior=prior,
                partition=partition, shard=shard, selected=set(shard['world_indices']))


def returned_words(answer):
    need(set(answer) == {'q', 'belief', 'mass', 'bank', 'logit'}
         and len(answer['q']) == 6 and len(answer['mass']) == 33 and len(answer['bank']) == 9,
         'complete original Actor return schema')
    values = answer['q']+[answer['belief']]+answer['mass']+answer['bank']+[answer['logit']]
    return f64bytes(values, 50)


def representation_words(np, policy, public, state):
    mass, bank, pub = policy.represent(public, state)
    n = policy.network
    hidden = np.tanh(n['w1'] @ np.r_[pub, mass, bank]+n['b1'])
    need(mass.shape == (33,) and bank.shape == (9,) and pub.shape == (43,) and hidden.shape == (48,),
         'original protected representation dimensions')
    return f64bytes(mass.tolist()+bank.tolist()+pub.tolist()+hidden.tolist(), 133)


def one_model(policy, public, states, masks, world, law, model, counts, budget,
              full, projection, graph_sha, partial):
    rows, picks, small = [], bytearray(), bytearray()
    partial.update(world=world, law=law, model=model, completed_rows=rows, expected_rows=len(states))
    start_cpu, start_wall = time.process_time(), time.monotonic()
    for i, state in enumerate(states):
        budget('before_original_Actor_predict', counts['Actor_calls_started'])
        counts['Actor_calls_started'] += 1
        need(counts['Actor_calls_started'] <= counts['expected_Actor_calls'], 'fixed shard three-Actor call cap')
        # Only public and original state enter the Actor; no oracle field or teacher.
        answer = policy.predict(public, state)
        raw = returned_words(answer)
        action = first_legal(answer['q'], masks[i])
        rows.append(raw)
        picks.append(action)
        small.extend(PROJECTION.pack(action, answer['q'][action], answer['belief']))
        counts['Actor_calls_completed'] += 1
    elapsed = {'CPU': time.process_time()-start_cpu, 'wall': time.monotonic()-start_wall,
               'includes_return_serialization': True, 'extra_representation_and_packet_IO_excluded': True}
    body = struct.pack('<4sI', b'F50W', len(states))+b''.join(rows)
    name = '%02d/%s/%s' % (world, law, model)
    full.add(name, body)
    projected = HEADER.pack(b'VP17', len(states), graph_sha, hashlib.sha256(body).digest())+small
    projection.add(name, projected)
    counts['complete_full_return_words'] += 50*len(states)
    partial.clear()
    return rows, bytes(picks), pin(projected), elapsed


def check_protected(np, policies, public, states, returns, counts, budget):
    digest = hashlib.sha256()
    for i, state in enumerate(states):
        budget('before_extra_protected_represent', counts['extra_representation_started'])
        pairs = []
        for model in ('e6', 'rn32'):
            counts['extra_representation_started'] += 1
            need(counts['extra_representation_started'] <= counts['expected_extra_representation_calls'], 'fixed shard extra representation cap')
            pairs.append(representation_words(np, policies[model], public, state))
            counts['extra_representation_completed'] += 1
        need(pairs[0] == pairs[1], 'actual E6/new complete representation and hidden words match')
        digest.update(pairs[0])
        counts['hidden_word_comparisons'] += 133
        a, b = returns['e6'][i], returns['rn32'][i]
        need(a[:8] == b[:8] and a[32:] == b[32:], 'actual protected47 return words match')
        counts['protected_return_word_comparisons'] += 47
    return digest.hexdigest()


def run(np, cfg, prepared, inputs, outputs, budget, counts, profiles):
    need(profiles['numerical_contract'] == prepared['prior']['numerical_contract'],
         'same G numerical contract before E forward')
    full = FrameSink(outputs, 'FULL_RETURNS', 8, 3 << 20)
    projection = FrameSink(outputs, 'PROJECTION', 3, 1 << 20)
    audit, partial = [], {}
    try:
        records = read_frames(inputs, 'G_graph_index', ['G_graph_%02d' % i for i in range(4)], budget)
        for world_index, (frame_name, graph_raw) in enumerate(records):
            need(world_index < 64 and frame_name == 'world/%02d' % world_index, 'complete G frame order')
            row = prepared['partition']['world_rows'][world_index]
            need(pin(graph_raw) == row['frame'], 'exact frozen whole G frame')
            counts['G_frames_verified'] += 1
            if world_index not in prepared['selected']:
                continue
            world, sample = json.loads(graph_raw), prepared['publics'][world_index]
            public, states, masks = world['public'], world['states'], world['masks']
            n = len(states)
            need(world['world_index'] == world_index and world['root'] == 0
                 and world['domain'] == DOMAINS[world_index//32]
                 and world['domain_index'] == world_index%32
                 and public == sample['public'] and world['signature'] == sample['signature']
                 and prepared['api'].signature(public) == sample['signature']
                 and 0 < n <= MAX_WORLD_STATES and len(masks) == n
                 and set(world['raw_laws']) == set(LAWS), 'full fixed world/axis identity')
            need(n == row['states']
                 and pin(canonical(states))['sha256'] == row['state_axis_sha256']
                 and pin(canonical(masks))['sha256'] == row['mask_axis_sha256'],
                 'exact original selected state and mask axes')
            need(counts['law_states']+2*n <= prepared['shard']['law_states'], 'fixed shard law-state cap')
            counts['law_states'] += 2*n
            for i, state in enumerate(states):
                need(masks[i] == list(prepared['api'].ctx.legal(public, state)), 'original full legal masks')
            graph_sha = hashlib.sha256(graph_raw).digest()
            for law_name in LAWS:
                returns, actions, projected, costs = {}, {}, {}, {}
                for model in MODELS:
                    returns[model], actions[model], projected[model], costs[model] = one_model(
                        prepared['policies'][model], public, states, masks, world_index,
                        law_name, model, counts, budget, full, projection, graph_sha, partial)
                hidden_sha = check_protected(np, prepared['policies'], public, states, returns, counts, budget)
                audit.append({'world': world_index, 'law': law_name, 'states': n,
                    'state_axis_sha256': hashlib.sha256(canonical(states)).hexdigest(),
                    'graph_sha256': graph_sha.hex(), 'all_133_representation_words_equal': True,
                    'protected_47_return_words_equal': True, 'representation_stream_sha256': hidden_sha,
                    'action_sha256': {m: hashlib.sha256(actions[m]).hexdigest() for m in MODELS},
                    'projection': projected, 'actor_cost_by_model_fixed_order': costs})
            counts['completed_worlds'] += 1
        need(counts['G_frames_verified'] == 64
             and counts['completed_worlds'] == len(prepared['shard']['world_indices'])
             and counts['law_states'] == prepared['shard']['law_states'],
             'all64 inputs checked, exact selected whole-world extent')
        need([r['world'] for r in audit[::2]] == prepared['shard']['world_indices']
             and len(audit) == 2*counts['completed_worlds'], 'complete original world/law order')
        need(counts['Actor_calls_completed'] == 3*counts['law_states']
             and counts['extra_representation_completed'] == 2*counts['law_states'], 'complete exact call counts')
        full_index, full_ref = full.finish()
        proj_index, proj_ref = projection.finish()
        audit_ref = outputs.json('PROTECTED_REPRESENTATION_AUDIT.json', audit, 256 << 10)
        budget('all_E_bytes_read_back', counts['completed_worlds'])
        return {'completed': True, 'worlds': counts['completed_worlds'], 'law_states': counts['law_states'],
                'shard_id': cfg['shard_id'], 'world_indices': prepared['shard']['world_indices'],
                'global_world_count': 64, 'global_law_states': 55398,
                'complete_cohort_confirmation': False,
                'world_partition_canonical_sha256': cfg['world_partition_canonical_sha256'],
                'three_model_pins': cfg['model_pins'], 'full_returns_index': full_ref,
                'projection_index': proj_ref, 'full_returns_sha256': full_index['sha256'],
                'projection_sha256': proj_index['sha256'], 'protected_representation': audit_ref,
                'actual_Actor_implementation': 'unchanged NumpyPolicy.predict with original two MatMult expressions',
                'law_specific_passes_not_cached': True, 'quality_labels_to_Actor': False,
                'new_parameters_or_coefficient_selection': False}
    except BaseException:
        if partial:
            try:
                rows = partial['completed_rows']
                ref = outputs.put('PARTIAL_RETURN_PREFIX.f64le', b''.join(rows), 4 << 20)
                outputs.json('PARTIAL_RETURN_PREFIX.json',
                    {k: v for k, v in partial.items() if k != 'completed_rows'} |
                    {'completed_rows': len(rows), 'raw': ref, 'complete_world': False}, 8192)
            except BaseException:
                pass
        raise
    finally:
        full.close_prefix()
        projection.close_prefix()
