"""Work-efficient prefix and first-order adjoint for triangular renewal maps.

The classical pair-reduction scan changes evaluation order, not the real
recurrence. Floating point reassociation is not bitwise sequential equivalence.
"""
import torch
from torch.autograd.function import once_differentiable

KEYS = ("db", "g", "rb", "da", "ra")


def compose(after, before):
    """Return the coefficients of after(before(state))."""
    db2, g2, rb2, da2, ra2 = after
    db1, g1, rb1, da1, ra1 = before
    return (db2 * db1, db2 * g1 + g2 * da1,
            db2 * rb1 + g2 * ra1 + rb2, da2 * da1, da2 * ra1 + ra2)


def prefix_tree(maps):
    """Inclusive prefixes in O(T) tuple compositions and O(log T) stages."""
    count = maps[0].shape[1]
    if count == 1:
        return maps
    pairs = count // 2
    reduced = compose(tuple(x[:, 1:2 * pairs:2] for x in maps),
                      tuple(x[:, :2 * pairs:2] for x in maps))
    odd = prefix_tree(reduced)
    even_tail = compose(tuple(x[:, 2::2] for x in maps),
                        tuple(x[:, :(count - 1) // 2] for x in odd))
    even = tuple(torch.cat((x[:, :1], tail), dim=1)
                 for x, tail in zip(maps, even_tail))
    merged = tuple(torch.stack((e[:, :pairs], o), dim=2).flatten(1, 2)
                   for e, o in zip(even, odd))
    if count % 2:
        merged = tuple(torch.cat((x, e[:, -1:]), dim=1)
                       for x, e in zip(merged, even))
    return merged


def composition_count(count):
    """Count scalar map compositions per batch/coordinate, excluding copies."""
    if type(count) is not int or count < 1:
        raise ValueError("positive integer length required")
    work = 0
    while count > 1:
        work += count - 1
        count //= 2
    return work


def apply_prefixes(maps, b0, a0):
    db, g, rb, da, ra = prefix_tree(maps)
    return db * b0[:, None] + g * a0[:, None] + rb, da * a0[:, None] + ra


class _RenewalAdjoint(torch.autograd.Function):
    @staticmethod
    def forward(ctx, db, g, rb, da, ra, b0, a0):
        b, a = apply_prefixes((db, g, rb, da, ra), b0, a0)
        ctx.save_for_backward(db, g, da, b, a, b0, a0)
        ctx.set_materialize_grads(False)
        return b, a

    @staticmethod
    @once_differentiable
    def backward(ctx, direct_b, direct_a):
        db, g, da, b, a, b0, a0 = ctx.saved_tensors
        direct_b = torch.zeros_like(b) if direct_b is None else direct_b
        direct_a = torch.zeros_like(a) if direct_a is None else direct_a
        # Shift A by one step, reverse time and swap coordinates so the
        # complete adjoint recurrence is upper triangular again.
        zero = torch.zeros_like(db[:, :1])
        shifted = tuple(torch.cat((x[:, 1:], zero), dim=1).flip(1)
                        for x in (da, g, db))
        adjoint_maps = (shifted[0], shifted[1], direct_a.flip(1),
                        shifted[2], direct_b.flip(1))
        adj_a, adj_b = apply_prefixes(adjoint_maps, torch.zeros_like(a0),
                                     torch.zeros_like(b0))
        adj_b, adj_a = adj_b.flip(1), adj_a.flip(1)
        previous_b = torch.cat((b0[:, None], b[:, :-1]), dim=1)
        previous_a = torch.cat((a0[:, None], a[:, :-1]), dim=1)
        return (adj_b * previous_b, adj_b * previous_a, adj_b,
                adj_a * previous_a, adj_a, db[:, 0] * adj_b[:, 0],
                g[:, 0] * adj_b[:, 0] + da[:, 0] * adj_a[:, 0])


def renewal_scan(coefficients, initial, mode="manual"):
    """Scan independent coefficients; manual mode supports first derivatives.

    Coefficients may depend on inputs and learned matrices but not on this
    layer's previous state. This is reverse-mode BP, not BP-free learning.
    """
    maps = tuple(coefficients[key] for key in KEYS)
    b0, a0 = initial
    first = maps[0]
    if first.ndim != 3 or min(first.shape) < 1:
        raise ValueError("nonempty [batch,time,width] coefficients required")
    if first.dtype not in (torch.float32, torch.float64):
        raise ValueError("state profile must be float32 or float64")
    for value in maps + (b0, a0):
        if value.dtype != first.dtype or value.device != first.device:
            raise ValueError("all states and coefficients require one dtype/device")
    if any(value.shape != first.shape for value in maps):
        raise ValueError("coefficient shapes differ")
    if b0.shape != first[:, 0].shape or a0.shape != b0.shape:
        raise ValueError("initial state must be [batch,width]")
    if mode == "tree":
        return apply_prefixes(maps, b0, a0)
    if mode == "manual":
        return _RenewalAdjoint.apply(*maps, b0, a0)
    raise ValueError("mode must be tree or manual")
