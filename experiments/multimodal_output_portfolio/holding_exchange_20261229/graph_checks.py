"""Exhaustive checks against the unchanged successful-execution metadata graph."""
from collections import deque
from fractions import Fraction as F
import hashlib
import json

from exchange_core import LEGITIMACY, exchange_lower_bound, residual_excludes_inversion
import frozen_contract as old
from holding_profile import EXPECTED_GRAPH_COUNTS, fee_ticks, holding_ticks


CONDITIONS = {name: True for name in LEGITIMACY}


def check_graph(profile, budget, output, gain_table):
    initial = (0, (0, 0, 0))
    queue, seen, adjacency = deque([initial]), {initial}, {}
    edges, maximum_fee = 0, 0
    while queue:
        state = queue.popleft()
        slot, progress = state
        actions = old.legal_actions(slot, progress, budget)
        adjacency[state] = actions
        assert 0 <= slot <= profile['horizon']
        for action, following in actions:
            assert slot < profile['horizon']
            fee = fee_ticks(profile, progress, action)
            assert fee == old.slot_fee_ticks(action) + holding_ticks(profile, progress)
            assert F(fee, profile['scale']) <= profile['parameters']['reward_bound']
            maximum_fee = max(maximum_fee, fee)
            target = (slot + 1, following)
            edges += 1
            if target not in seen:
                seen.add(target)
                queue.append(target)
    assert (len(seen), edges) == EXPECTED_GRAPH_COUNTS[budget]
    count, minimum_gain = 0, None
    filename = output / ('EXCHANGES_' + str(budget) + '.jsonl')
    artifact_hash = hashlib.sha256()
    artifact_bytes = 0
    remaining_cache = {}
    with filename.open('xb') as handle:
        for (slot, progress), actions in sorted(adjacency.items()):
            if slot + 2 > profile['horizon']:
                continue
            assert ('wait', progress) in actions
            for action, following in adjacency[(slot + 1, progress)]:
                if action == 'wait':
                    continue
                assert (action, following) in actions
                assert ('wait', following) in adjacency[(slot + 1, following)]
                assert (slot + 2, following) in seen
                quota = old.owner_remaining(slot, progress)
                quota_after_action = old.owner_remaining(slot + 1, following)
                quota_after_wait = old.owner_remaining(slot + 1, progress)
                quota_final = old.owner_remaining(slot + 2, following)
                cleanup = old.cleanup_operations(following)
                assert quota_after_action == quota - 2
                assert quota_after_wait == quota - 1 and quota_final == quota - 3
                assert quota >= profile['horizon'] - slot + 1 + cleanup
                assert quota_final >= profile['horizon'] - slot - 2 + cleanup
                if progress not in remaining_cache:
                    remaining_cache[progress] = old.remaining(budget, progress)
                if following not in remaining_cache:
                    remaining_cache[following] = old.remaining(budget, following)
                before_resources = remaining_cache[progress]
                after_resources = remaining_cache[following]
                assert tuple(a-b for a, b in zip(before_resources, old.NEXT_COST[action])) == after_resources
                c_ticks = old.slot_fee_ticks(action) - old.DISPATCH_TICKS
                before, after = holding_ticks(profile, progress), holding_ticks(profile, following)
                delta, rho = profile['parameters']['delta'], profile['parameters']['rho']
                assert before - after > delta * rho * c_ticks
                key = action + '@' + str(slot)
                direct = (F(before-after) - delta*rho*c_ticks) / (
                    profile['scale'] * (1+delta*rho)**(slot+2))
                if key not in gain_table:
                    bound = exchange_lower_bound(delta, rho, profile['parameters']['lambda_'],
                        F(c_ticks, profile['scale']), F(profile['dispatch'], profile['scale']),
                        F(before, profile['scale']), F(after, profile['scale']), F(0), slot, CONDITIONS)
                    assert bound['root_gain_lower'] == direct
                    gain_table[key] = dict(action=action, prefix_steps=slot,
                        incremental_ticks=c_ticks, holding_drop_ticks=before-after,
                        root_gain_lower=direct)
                assert gain_table[key]['root_gain_lower'] == direct
                assert residual_excludes_inversion(profile['loss_upper'], direct)
                minimum_gain = direct if minimum_gain is None else min(minimum_gain, direct)
                row = dict(slot=slot, progress=progress, action=action, after_progress=following,
                           common_final_slot=slot+2, remaining_resources=after_resources,
                           owner_remaining=quota_final, gain_table_key=key)
                data = (json.dumps(row, separators=(',', ':')) + '\n').encode()
                handle.write(data)
                artifact_hash.update(data)
                artifact_bytes += len(data)
                count += 1
    assert count > 0 and minimum_gain > profile['loss_upper']
    return dict(budget=budget, states=len(seen), edges=edges,
                legal_adjacent_exchanges=count, minimum_root_gain_lower=minimum_gain,
                maximum_reachable_fee_ticks=maximum_fee, all_exchanges_exceed_loss_gate=True,
                exchange_artifact=dict(file=filename.name, bytes=artifact_bytes,
                                       sha256=artifact_hash.hexdigest()),
                metadata_graph_only=True, model_or_native_runs=0)
