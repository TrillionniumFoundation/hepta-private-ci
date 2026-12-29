"""Separate unchanged GC counts and all72 actual node-lane return counts."""
from gc_capture import Capture as BaseCapture
import tl_contract as parent_contract


class Capture(BaseCapture):
    def snapshot(self, label, value):
        receipt = super().snapshot(label, value)
        if len(self.store.dense_tuples) > 512 or len(self.store.stencils) > 16:
            raise ValueError('Fixed main graph complete catalog envelope')
        return receipt

    def _keys(self, label, value):
        keys = list(super()._keys(label, value))
        fixed = {'ascii94.generated_endpoint': 'complete_N2_forwards',
                 'ascii94.terminal.complete_return': 'law_terminal_returns',
                 'text-law.restricted_proposal.complete_return': 'candidate_proposals',
                 'ascii94.target_cache.return': 'endpoint_target_releases',
                 'codec.decode:return': 'codec_decode'}
        if label in fixed: keys.append(fixed[label])
        if label.startswith('ascii94.equal_payoff.'): keys.append('law_identity_columns')
        if label.startswith('ascii94.ce.') and label.endswith('.cell.return'): keys.append('law_CE_cells')
        if label.startswith('ascii94.ce.') and label.endswith(('.raw.return', '.zero.return')):
            keys.append('law_raw_CE_calls')
        if label.startswith('ascii94.local_logit_vjp.') and label.endswith('.return'):
            keys.append('law_local_logit_vjp')
        return tuple(keys)

    def qualify(self, bank):
        expected = parent_contract.counts()
        for name in ('law_supports', 'law_forced_outputs', 'hard_bundles', 'hard_rewards',
                     'codec_serialize', 'codec_visible'):
            del expected[name]
        expected['codec_decode'] = 8  # original public input reads only
        main = self.require_counts(expected)
        actual = {}; stages = {'generate': 0, 'score': 0}
        if bank.active is not None or len(bank.finished) != 72:
            raise ValueError('Exactly72 complete original typed node lanes')
        for key, value in bank.finished.items():
            stages[key[3]] += 1
            for name, count in value['complete_original_return_counts'].items():
                actual[name] = actual.get(name, 0) + count
        wanted = {'ascii94.input_support.return': 18, 'ascii94.anchor_forced_outputs.return': 36,
            'ascii94.original_compose:return': 36, 'ascii94.complete_bundle_mapping.return': 3384,
            'ascii94.complete_family.return': 36, 'codec.serialize:return': 3492,
            'codec.decode:return': 3636, 'codec.visible:return': 3636,
            'ascii94.original_hard_reward:return': 36,
            'ascii94.exact_text_quality_table.return': 36,
            'ascii94.exact_joint_quality_table.return': 36, 'ascii94.complete_scores.return': 36}
        if stages != {'generate': 36, 'score': 36} or {k: actual.get(k, 0) for k in wanted} != wanted:
            raise ValueError('Full actual generation/score return ledger')
        c, z = self.durable.get('law_CE_cells', 0), self.durable.get('law_identity_columns', 0)
        if (not 0 <= c <= 72 or not 108 <= z <= 180 or c + z != 180
                or self.durable.get('law_raw_CE_calls', 0) != 2*c
                or self.durable.get('law_local_logit_vjp', 0) != c):
            raise ValueError('All180 terminal columns including exact equality branches')
        return {'passed': True, 'GC_main': main, 'node_lanes': stages,
                'node_return_counts': actual, 'exact_expected_node_returns': wanted,
                'law_CE_cells': c, 'law_identity_columns': z,
                'law_raw_CE_calls': 2*c, 'retention_is_complete_not_machine_work': True}
