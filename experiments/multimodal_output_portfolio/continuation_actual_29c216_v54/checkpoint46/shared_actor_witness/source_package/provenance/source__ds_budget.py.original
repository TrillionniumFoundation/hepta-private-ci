"""Same path tariffs; exposure choice does not remove active modal work."""
from fractions import Fraction as F
import ds_contract as C
from jw_budget import fees


def declared_actions(node):
    history, t, k = node['history'], node['remaining_flows'], node['remaining_resets']
    at_root = history == () and node['key'] == 'root' and t == 2 and k == 1
    first = tuple(('flow', 'U', a, C.ATOMS[a]) for a in C.SECOND_LAYER_ATOMS)
    after_first = t == 1 and k == 1 and len(history) == 1 and history[0] in first
    after_reset = (t == 1 and k == 0 and len(history) == 2 and history[0] in first
                   and history[1] == ('reset',))
    return {'stop': True, 'shares': ('U',) if at_root else C.SHARE_IDS if after_first or after_reset else (),
            'reset': bool(after_first)}


def legal(node, f):
    b, t, k = node['cash'], node['remaining_flows'], node['remaining_resets']
    C.need(type(b) is F and 0 <= b <= C.CASH_CAP and type(t) is int and t in (0, 1, 2)
           and type(k) is int and k in (0, 1), 'Exact finite resource state')
    d = C.P if t else F(0)
    entry = F(0) if node['entry_paid'] else C.P
    restriction = declared_actions(node)
    stop_ok = b - d >= f['emit']
    flow_ok = bool(t and b - d - f['flow'] - entry >= (C.P if t - 1 else F(0)) + f['emit'])
    reset_ok = bool(t and k and b - d - C.P >= C.P + f['emit'])
    result = {'stop': stop_ok, 'shares': restriction['shares'] if flow_ok else (),
              'reset': bool(reset_ok and restriction['reset'])}
    C.need(stop_ok, 'Cannot remove Stop to force dynamic exposure')
    return result


def successor(node, action, f):
    a = legal(node, f)
    C.need(action in ('flow', 'reset') and (bool(a['shares']) if action == 'flow' else a['reset']),
           'Registered and affordable successor')
    d = C.P if node['remaining_flows'] else F(0)
    if action == 'flow':
        entry = F(0) if node['entry_paid'] else C.P
        cash = node['cash'] - d - f['flow'] - entry
        return {'remaining_flows': node['remaining_flows'] - 1, 'remaining_resets': node['remaining_resets'],
                'cash': cash, 'entry_paid': True, 'entry_charge': entry, 'decision_charge': d,
                'active_remaining_cash': node['cash'] - d - f['refine'] - entry,
                'paid_prefix': C.CASH_CAP - (node['cash'] - d - f['refine'] - entry)}
    return {'remaining_flows': node['remaining_flows'], 'remaining_resets': node['remaining_resets'] - 1,
            'cash': node['cash'] - d - C.P, 'entry_paid': node['entry_paid'],
            'entry_charge': F(0), 'decision_charge': d}


def recorder_limits():
    from modal_recording import cost
    from modal_path_budget import prefix
    root = prefix(4)
    extra = cost(actor=5, kernel=20, q_step=3328, readout=210, head4=210,
                 scalar_multiply=8320, scalar_add=11440, tanh=4160)
    return {k: root[k] + extra[k] for k in root}
