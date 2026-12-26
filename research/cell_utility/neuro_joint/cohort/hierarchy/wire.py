"""Logical payload only, fixed order and known routes. A control address uses one byte."""
from .clusters import D, K, G


def traffic(users):
    q = 8*(D*(D+1)//2 + D)
    head = 8*D
    # All providers plus all clients submit one raw mean; return one leader address each.
    discovery = (K + users)*(8*(D-1) + 1)
    central = K*q + users*head
    root = G*(q + head)
    edge = (K-G)*q + root + users*head
    return dict(receivers=users, gram_rhs=q, coefficients=head, discovery=discovery,
                central=central, distributed=edge, distributed_root=root,
                leader_worst=4*q + (users+1)*head,
                pooled_local=K*q + users*q, global_local=central, direct_two=2*users*q,
                direct_four=4*users*q, direct_four_with_global=central + 4*users*q)
