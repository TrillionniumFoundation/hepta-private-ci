"""Hand-computed three-state fixture; no optimizer or natural-data dependency."""
from fractions import Fraction as F
import hashlib

from path_audit_model import ACTIONS, FEES, SYNTHETIC, canonical, pair


def identity(label):
    return hashlib.sha256(label.encode('ascii')).hexdigest()


def fixture():
    left, right, child = (identity(name) for name in ('synthetic-left', 'synthetic-right', 'synthetic-child'))
    quality = (F(1, 2), F(1, 3), F(2, 3), F(1))
    joint = F(23, 48)
    targets = [identity('target-' + str(index)) for index in range(4)]
    payloads = [identity('payload-' + str(index)) for index in range(4)]
    leaves = []

    def leaf(name, depth, completed):
        leaves.append(dict(key=name, quality=[pair(v) for v in quality], completed=completed,
            reward=pair(joint - FEES[depth]), fee=pair(FEES[depth]), depth=depth,
            target_hashes=targets.copy(), payload_hashes=payloads.copy()))
        return name

    left_stop = leaf('left-root-stop', 0, False)
    right_stop = leaf('right-root-stop', 0, False)
    child_stop = leaf('child-stop', 1, True)
    child_leaves = {}
    for action in ACTIONS[:-1]:
        child_leaves[action] = tuple(leaf('child-' + action + '-' + str(j), 2, True) for j in range(2))
    original = {left: (12, 1, 1, 1, 1), right: (1, 1, 1, 1, 12), child: (1, 2, 3, 4, 6)}
    candidate = {left: (1, 1, 1, 1, 12), right: (1, 1, 1, 1, 12), child: (12, 1, 1, 1, 1)}
    kernels = []
    for state in (left, right, child):
        for index, action in enumerate(ACTIONS):
            if state != child and action != 'STOP':
                atoms = [dict(mass=pair(p), successor=child, terminal=None) for p in (F(1, 3), F(2, 3))]
            elif state != child:
                atoms = [dict(mass=pair(F(1)), successor=None,
                              terminal=left_stop if state == left else right_stop)]
            elif action == 'STOP':
                atoms = [dict(mass=pair(F(1)), successor=None, terminal=child_stop)]
            else:
                atoms = [dict(mass=pair(p), successor=None, terminal=name)
                         for p, name in zip((F(1, 3), F(2, 3)), child_leaves[action])]
            kernels.append(dict(state_id=state, action=action, original_units=original[state][index], atoms=atoms))

    def expected(counts, *, original_role):
        if original_role:
            visits = {left: F(1, 3), right: F(2, 3), child: F(23, 48)}
            mass = {left_stop: F(1, 48), right_stop: F(1, 2), child_stop: F(23, 128)}
            for action, units in zip(ACTIONS[:-1], (1, 2, 3, 4)):
                mass[child_leaves[action][0]] = F(23 * units, 2304)
                mass[child_leaves[action][1]] = F(23 * units, 1152)
            depths = (F(25, 48), F(23, 128), F(115, 384))
            fee, reward, stop, failure = F(435, 2048), F(1639, 6144), F(269, 384), F(25, 48)
        else:
            visits = {left: F(1, 3), right: F(2, 3), child: F(1, 4)}
            mass = {left_stop: F(1, 4), right_stop: F(1, 2), child_stop: F(1, 64)}
            for action, units in zip(ACTIONS[:-1], (12, 1, 1, 1)):
                mass[child_leaves[action][0]] = F(units, 192)
                mass[child_leaves[action][1]] = F(units, 96)
            depths = (F(3, 4), F(1, 64), F(15, 64))
            fee, reward, stop, failure = F(195, 1024), F(887, 3072), F(49, 64), F(3, 4)
        ordered = sorted((left, right)) + [child]
        occupancy = [[state, action, pair(visits[state] * F(units, 16))]
                     for state in ordered for action, units in zip(ACTIONS, counts[state])]
        metrics = dict(failure_mass=pair(failure), modal_means=[pair(q) for q in quality],
            joint_quality=pair(joint), fee=pair(fee), reward=pair(reward),
            depth_masses=[pair(v) for v in depths], explicit_stop_mass=pair(stop), phase_compute_in_fee=False)
        return dict(occupancy=occupancy, state_mass=[[key, pair(value)] for key, value in sorted(visits.items())],
                    terminal_mass=[[key, pair(value)] for key, value in sorted(mass.items())], metrics=metrics)

    baseline_projection = expected(original, original_role=True)
    candidate_projection = expected(candidate, original_role=False)
    model = dict(profile=SYNTHETIC, original_model_identity=identity('no-original-model'),
        checkpoint_sha256=identity('no-original-checkpoint'), batch_prefix='synthetic',
        source_bindings=[['synthetic_fixture', identity('hand-algebra-only')]],
        nodes=[dict(state_id=state, public_inputs={'exact_bytes_hex': label.encode('ascii').hex()}, remaining=remaining)
               for state, label, remaining in ((left, 'left-public', 2), (right, 'right-public', 2), (child, 'shared-child-public', 1))],
        roots=[[left, pair(F(1, 3))], [right, pair(F(2, 3))]], kernels=kernels, terminals=leaves,
        original_projection=baseline_projection['terminal_mass'])
    raw = canonical(model)
    model_sha = hashlib.sha256(raw).hexdigest()

    def policy(counts):
        return dict(model_identity=model_sha, rows=[[state, list(units)] for state, units in sorted(counts.items())])

    return dict(model=model, raw=raw, model_sha256=model_sha, baseline_policy=policy(original),
        baseline_projection=baseline_projection, candidate_policy=policy(candidate),
        candidate_projection=candidate_projection, state_ids=dict(left=left, right=right, child=child),
        expected_terminal_paths=146, expected_conditional_atoms=27, expected_terminal_sources=11,
        hand_baseline_child_mass=['23', '48'], hand_candidate_child_mass=['1', '4'],
        candidate_intentionally_not_claimed_optimal=True, hidden_source_trajectory_claimed=False,
        original_outer_audit_or_native_execution_mocked_or_absent=True)
