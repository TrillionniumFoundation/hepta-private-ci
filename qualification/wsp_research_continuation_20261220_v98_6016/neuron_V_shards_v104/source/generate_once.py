"""G: one admitted new tape, 64 fixed public draws, two complete law graphs.
No top-level science, old sampler, Actor.predict, optimization or value DP.
"""
import json
import math
import os
from shared import (need, pin, canonical, sources, interfaces, unpack_models,
                    FrameSink, MAX_WORLD_STATES, MAX_LAW_STATES, DOMAINS)


class CountedRng:
    def __init__(self, rng, counts):
        self.rng, self.counts = rng, counts

    def choice(self, *args, **kwargs):
        self.counts['rng_choice_calls'] += 1
        need(self.counts['rng_choice_calls'] <= 49152, 'six choices times fixed proposal cap')
        return self.rng.choice(*args, **kwargs)


def prepare(np, cfg, inputs, outputs, budget, parent_sources, counts):
    root = sources(inputs, cfg, outputs.root, budget)
    api = interfaces(np, root, parent_sources['fresh_interfaces_4304.py'])
    models = unpack_models(inputs, np, cfg)
    raw = inputs.read('history')
    need(pin(raw) == cfg['history_pin'], 'one fixed known-history set')
    history = [json.loads(line) for line in raw.decode('utf-8').splitlines()]
    need(len(history) == 5520 and all(type(x) is str for x in history)
         and len(set(history)) == 5520, 'complete unique 5520 signatures')
    actor = api.Actor(models['e6'])
    counts.update(entropy_calls=0, entropy_bytes=0, proposal_calls_started=0,
        proposal_calls_completed=0, rng_choice_calls=0, default_rng_calls=0,
        accepted_publics=0, Actor_predict_calls=0, model_training_calls=0,
        graph_calls_started=0, graph_calls_completed=0, law_states=0,
        all_action_edges=0, exact_value_DP_calls=0)
    own = api.planning['OwnTableLaw'](actor, api.ctx)
    return dict(api=api, source_root=root, e6=actor, own=own, known=frozenset(history))


def run(np, cfg, prepared, inputs, outputs, budget, counts, profiles):
    api, known = prepared['api'], prepared['known']
    need(cfg['allow_one_new_entropy_tape'] is True and profiles['before_frozen'],
         'explicit new-draw contract and frozen actual runtime before entropy')
    budget('before_unique_entropy', 0)
    counts['entropy_calls'] += 1
    tape = os.urandom(131072)
    need(len(tape) == 131072, 'one complete entropy tape')
    counts['entropy_bytes'] = len(tape)
    tape_receipt = outputs.put('ENTROPY_TAPE.private.bin', tape, 131072)
    proposals = FrameSink(outputs, 'PROPOSALS', 4, 1 << 20, 8192)
    graphs = None
    accepted, domains, last = [], {}, None
    try:
        definition = {'namespace': cfg['namespace'], 'prior_distances': api.ctx.protocol['prior_distances']}
        for domain_index, domain_name in enumerate(DOMAINS):
            domain = api.ctx.protocol['train_domain' if domain_name == 'iid' else 'ood_domain']
            count, rejected = 0, 0
            for slot in range(4096):
                budget('before_original_proposal', domain_index*4096+slot)
                offset = (domain_index*4096+slot)*16
                seed = int.from_bytes(tape[offset:offset+16], 'big', signed=False)
                rng = np.random.default_rng(seed)
                need(type(rng.bit_generator) is np.random.PCG64, 'original PCG64 implementation')
                counts['default_rng_calls'] += 1
                counts['proposal_calls_started'] += 1
                before = counts['rng_choice_calls']
                public = api.draw(definition, api.ctx, domain, CountedRng(rng, counts), domain_name, slot)
                need(counts['rng_choice_calls']-before == 6, 'unchanged six-choice original proposal')
                signature = api.signature(public)
                need(public['id'] == cfg['namespace']+'/'+domain_name+'/'+str(slot), 'fixed metadata naming')
                old = signature in known
                last = {'domain': domain_name, 'slot': slot, 'signature': signature,
                        'historical_match': old, 'accepted': not old, 'public': public}
                counts['proposal_calls_completed'] += 1
                proposals.json('%s/%04d' % (domain_name, slot), last)
                if old:
                    rejected += 1
                    continue
                accepted.append(dict(last, domain_index=count, world_index=len(accepted)))
                counts['accepted_publics'] += 1
                count += 1
                if count == 32:
                    break
            domains[domain_name] = {'accepted': count, 'historical_rejections': rejected,
                                    'attempted_slots': slot+1}
            need(count == 32, 'fixed 4096-slot domain exhausted; no redraw/partial cohort')
        need(len(accepted) == 64 and counts['entropy_calls'] == 1
             and counts['default_rng_calls'] <= 8192, 'one complete predeclared cohort')
        proposal_index, _ = proposals.finish()
        public_receipt = outputs.json('ALL_PUBLICS_BEFORE_GRAPHS.private.json', {
            'schema': 'fixed-known5520-postselection-publics-v1', 'worlds': accepted,
            'domains': domains, 'history': cfg['history_pin'], 'tape': tape_receipt,
            'peer_duplicates_retained': 64-len({x['signature'] for x in accepted}),
            'actual_entropy_calls': 1, 'proposal_index_stream_sha256': proposal_index['sha256'],
            'quality_or_graph_complexity_used_for_selection': False}, 256 << 10)
        graphs = FrameSink(outputs, 'GRAPH', 4, 1 << 20)
        ctx, e6 = api.ctx, prepared['e6']
        own = prepared['own']
        for world_index, sample in enumerate(accepted):
            budget('before_enumerate_full_state', world_index)
            public = sample['public']
            state_map = api.planning['enumerate_states'](ctx, public, True, MAX_WORLD_STATES)
            pairs = sorted(state_map.items(), key=lambda item: (item[1]['tick'], item[0]))
            keys, states = [x[0] for x in pairs], [x[1] for x in pairs]
            indices = {key: i for i, key in enumerate(keys)}
            need(0 < len(states) <= MAX_WORLD_STATES and
                 indices[canonical(ctx.initial(public)).decode()] == 0, 'complete sorted state axis')
            need(counts['law_states']+2*len(states) <= MAX_LAW_STATES, 'fixed total two-law state cap')
            counts['law_states'] += 2*len(states)
            masks = [list(ctx.legal(public, state)) for state in states]
            raw_laws = {}
            for law_name, law in (('own', own), ('independent', ctx.law)):
                budget('before_original_law_graph', counts['graph_calls_started'])
                counts['graph_calls_started'] += 1
                need(counts['graph_calls_started'] <= 128, 'two graphs per fixed world')
                oracle = ctx.Oracle(public, law, e6.confusion)
                raw = api.law_graph(ctx, public, states, indices, oracle)
                raw['posterior'] = raw['posterior'].tolist()
                raw['terminal_rewards'] = raw['terminal_rewards'].tolist()
                for i, edge_rows in enumerate(raw['edges']):
                    need(len(edge_rows) == 3, 'three continuation actions')
                    for a, row in enumerate(edge_rows, 1):
                        need(len(row) in (0, 1, 3) and bool(row) == masks[i][a], 'original one/three outcome rows')
                        for probability, child, fee in row:
                            need(math.isfinite(probability) and probability >= 0 and
                                 type(child) is int and i < child < len(states) and
                                 states[child]['tick'] == states[i]['tick']+1 and
                                 math.isfinite(fee) and 0 <= fee <= .25,
                                 'original finite DAG and source-derived edge-payment bound')
                        counts['all_action_edges'] += len(row)
                need(counts['all_action_edges'] <= 9*MAX_LAW_STATES, 'fixed all-action edge cap')
                raw_laws[law_name] = raw
                counts['graph_calls_completed'] += 1
            graphs.json('world/%02d' % world_index, {'world_index': world_index,
                'domain': sample['domain'], 'domain_index': sample['domain_index'],
                'signature': sample['signature'], 'public': public, 'root': 0,
                'states': states, 'masks': masks, 'raw_laws': raw_laws,
                'full_state_includes_stored_charges': True})
        graph_index, graph_receipt = graphs.finish()
        need(counts['graph_calls_completed'] == 128 and counts['Actor_predict_calls'] == 0,
             'complete G with no Actor forward')
        budget('all_G_evidence_read_back', 64)
        return {'completed': True, 'worlds': 64, 'per_domain': 32, 'law_states': counts['law_states'],
                'target_population': 'fixed-source PCG64 Q_d conditioned on signature outside H5520',
                'historical_never_seen_globally_claimed': False, 'history': cfg['history_pin'],
                'three_model_pins': cfg['model_pins'], 'tape': tape_receipt,
                'publics': public_receipt, 'graph_index': graph_receipt,
                'graph_stream_sha256': graph_index['sha256'], 'domains': domains,
                'peer_duplicates_retained': 64-len({x['signature'] for x in accepted}),
                'partial_cohort_adopted': False}
    except BaseException:
        if last is not None:
            try:
                outputs.json('LAST_PROPOSAL_ON_FAILURE.private.json', last, 8192)
            except BaseException:
                pass
        raise
    finally:
        # Hard kill can interrupt this close. Tape/prefix persists; no absence claim.
        proposals.close_prefix()
        if graphs is not None:
            graphs.close_prefix()
