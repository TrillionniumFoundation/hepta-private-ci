"""Exact reuse of unchanged readouts in the original 21-path training graph.

No action pruning, actor replacement, tensor detach, or causal run() change.
"""
import torch


def enumerate_cached(model, features, observed):
    """Preserve the pinned InitialStatePortfolio path order and autograd graph.

    A refinement updates one modality state. Each readout is a pure local
    Linear. Cached tensors retain their graph and every downstream use edge.
    """
    context, root = model.encode(features, observed)
    root_log = model.log_policy(context, root, 0)
    root_outputs = tuple(layer(root[:, mode].flatten(1))
                         for mode, layer in enumerate(model.readouts))
    predictions = [torch.stack(root_outputs, dim=1)]
    log_probs = [root_log[:, 0]]
    children = []
    for first in range(4):
        child = model.refine(context, root, first, 0)
        child_log = model.log_policy(context, child, 1)
        replacement = model.readouts[first](child[:, first].flatten(1))
        child_outputs = tuple(replacement if mode == first else root_outputs[mode]
                              for mode in range(4))
        children.append((child, child_log, child_outputs))
        predictions.append(torch.stack(child_outputs, dim=1))
        log_probs.append(root_log[:, first + 1] + child_log[:, 0])
    for first in range(4):
        child, child_log, child_outputs = children[first]
        for second in range(4):
            final = model.refine(context, child, second, 1)
            replacement = model.readouts[second](final[:, second].flatten(1))
            final_outputs = tuple(replacement if mode == second else child_outputs[mode]
                                  for mode in range(4))
            predictions.append(torch.stack(final_outputs, dim=1))
            log_probs.append(root_log[:, first + 1] + child_log[:, second + 1])
    return torch.stack(predictions, dim=1), torch.stack(log_probs, dim=1)
