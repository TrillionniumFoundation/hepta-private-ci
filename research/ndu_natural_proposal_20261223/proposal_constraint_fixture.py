"""Hand-counted arithmetic fixture. Media/quality/neural provenance are explicit mocks."""
from fractions import Fraction as F
import struct

from proposal_types import CONTEXTS, MODES, canonical, digest, pair


def fixture(*, text=b'', text_quality=F(0), nontext_quality=F(1),
            initial_text=None, nontext_suffix=b'', node_shift=0):
    files, trees, all_atoms = {}, [], []
    counts = [4, 3, 3, 3, 3]
    for context in CONTEXTS:
        payloads, nodes, leaves, branches = [], [], [], []
        for node in range(9):
            state = struct.pack('<16f', *[(context+node+node_shift)/100]*16)
            nodes.append(dict(public_history_sha256=digest(('mock-public-%d-%d' % (context, node)).encode()),
                state_f32_hex=state.hex(), policy_f32_hex=struct.pack('<5f', *([0.2]*5)).hex(),
                normalized_represented_probabilities=[['1', '5'] for _ in range(5)],
                integer_counts=list(counts), remaining_refines=2 if node == 0 else 1))
        def emission(mode, initial=False):
            if mode == 0:
                raw = initial_text if initial and initial_text is not None else text
                try:
                    raw.decode('utf-8')
                    valid = len(raw) <= 63
                except UnicodeError:
                    valid = False
                quality = text_quality if raw and valid else F(0)
            else:
                raw = ('MOCK-NONTEXT-%d-%d' % (context, mode)).encode()+nontext_suffix
                valid, quality = True, nontext_quality
            name = 'objects/%d/%s%s' % (mode, digest(raw), ('.txt', '.png', '.wav', '.avi')[mode])
            files[name] = raw
            payloads.append(dict(mode=MODES[mode], bytes=len(raw), sha256=digest(raw),
                head_f32_sha256=digest(('mock-head-%d-%d' % (context, len(payloads))).encode()),
                decoded_valid=valid, decode_status='mock-valid' if valid else 'mock-invalid',
                feedback_f64_hex=bytes(128).hex(), quality=pair(quality),
                original_file=dict(name=name, bytes=len(raw), sha256=digest(raw))))
            return len(payloads)-1
        def leaf(path, payload_ids, count, depth):
            qualities = [F(int(payloads[i]['quality'][0]), int(payloads[i]['quality'][1])) for i in payload_ids]
            joint = sum(qualities)/8+min(qualities)/2
            fee = (F(10, 64), F(15, 64), F(19, 64))[depth]
            reward = joint-fee
            leaves.append(dict(path=path, payload_ids=list(payload_ids), count=count, depth=depth,
                quality=pair(joint), fee=pair(fee), reward=pair(reward), reward_q32_raw=round(reward*(1 << 32))))
        initial_ids = [emission(mode, initial=True) for mode in range(4)]
        leaf(['STOP'], initial_ids, 192, 0)
        for action in range(4):
            for sign in (-1, 1):
                first = emission(action)
                current = list(initial_ids)
                current[action] = first
                stop = len(leaves)
                leaf([action, sign, 'STOP'], current, 6*counts[action], 1)
                following = []
                for next_action in range(4):
                    indices = []
                    for next_sign in (-1, 1):
                        terminal = list(current)
                        terminal[next_action] = emission(next_action)
                        indices.append(len(leaves))
                        leaf([action, sign, next_action, next_sign], terminal,
                             counts[action]*counts[next_action], 2)
                    following.append(indices)
                branches.append(dict(first_action=action, stop_leaf=stop, refine_leaves=following,
                    public_key=nodes[len(branches)+1]['public_history_sha256']))
        record = dict(schema='natural-phase-complete-actual-tree-v1',
            original_schema='neural-media-actual-tree-v1', payloads_fully_saved=True,
            context_index=context, target_sha256=[digest(('mock-target-%d-%d' % (context, mode)).encode()) for mode in range(4)],
            initial_public_sha256=nodes[0]['public_history_sha256'], policy_nodes=nodes, payloads=payloads,
            leaves=leaves, first_branches=branches, integer_total=1024, actual_head_outputs=76,
            actual_byte_decodes=76, policy_calls=9, leaf_scores=73, rng_calls=0)
        trees.append(canonical(record))
        all_atoms.extend(dict(count=leaf['count'], reward_q32_raw=leaf['reward_q32_raw'],
                              continuation_f64_bits='0000000000000000') for leaf in leaves)
    interval_input = canonical(dict(eta_f64_bits='3ff0000000000000', atoms=all_atoms))
    interval = dict(input_sha256=digest(interval_input), atom_count=584, total_count=8192,
        ce_interval=dict(lower=dict(numerator='0', denominator='1'), upper=dict(numerator='0', denominator='1')),
        fixture_interval_is_mock_not_computed=True)
    return tuple(trees), interval, files
