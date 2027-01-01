"""The sole fixed candidate-construction rule; no evaluation input is needed."""

ARMS = ('direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000')


def need(condition, message):
    if not condition:
        raise ValueError(message)


def filter_saved(parent, old, flags):
    need(type(parent) is bytes and type(old) is bytes and type(flags) is bytes and
         len(parent) == len(old) == len(flags) > 0, 'complete fixed byte axes')
    result = bytearray()
    changed = kept_nonparent = 0
    for p, a, flag in zip(parent, old, flags):
        need(0 <= p < 6 and 0 <= a < 6 and flag & 1, 'original legal action code')
        need(bool(flag & 128) == (p == a), 'saved actual parent-equality bit')
        need(bool(flag & 8) == (bool(flag & 2) and bool(flag & 4)), 'saved joint flag consistency')
        if p == a:
            need(flag == 255, 'unchanged parent has all exact gates')
        selected = a if flag & 8 else p
        changed += selected != a
        kept_nonparent += selected == a and a != p
        result.append(selected)
    return bytes(result), dict(states=len(parent),replaced_old_actions=changed,
        retained_nonparent_actions=kept_nonparent,rule='old if saved joint-safe else original E6 parent')


def verify_against_original_gate(parent, old, filtered, rows, masks):
    need(len(parent) == len(old) == len(filtered) == len(rows) == len(masks), 'sealed gate axes')
    for state, (p,a,new,gate,mask) in enumerate(zip(parent,old,filtered,rows,masks)):
        need(type(mask) is list and len(mask) == 6 and all(type(x) is bool for x in mask), 'legal mask type')
        need(all(type(x) is int and 0 <= x < 6 for x in (p,a,new)), 'bounded action indexes')
        need(mask[p] and mask[a] and mask[new], 'all original and filtered actions legal')
        bits=gate['joint_safe_bits']
        need(type(bits) is int and 0 <= bits < 64 and bits & (1<<p), 'original parent admitted')
        need(new == (a if bits & (1<<a) else p) and bits & (1<<new), 'exact all-state rule and admission')
    return dict(states=len(parent),all_state_filtered_gate=True)
