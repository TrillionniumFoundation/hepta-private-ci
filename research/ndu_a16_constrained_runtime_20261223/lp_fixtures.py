"""Hand-derived source fixtures; no original media, checkpoints or scientific values."""
from fractions import Fraction as F
from a16_model_types import (ACTIONS, FEES, SYNTHETIC, Node, Terminal, Branch, Kernel,
                            ProposalFiniteModel, sha)

COUNTS = (1, 1, 1, 1, 12)

def seal(text):
    return sha(text.encode("ascii"))

def terminal(key, quality, completed, depth):
    quality = tuple(F(x) for x in quality)
    return Terminal(key, quality, completed,
                    sum(quality, F(0)) / 8 + min(quality) / 2 - FEES[depth],
                    FEES[depth], depth, tuple(seal("target-" + str(i)) for i in range(4)),
                    tuple(seal(key + "-payload-" + str(i)) for i in range(4)))

def coupled():
    """Global text=failure=1/3, two roots: unique continuous law is not count16."""
    nodes = tuple(Node(seal("coupled-" + role), ("public-" + role).encode(), 1)
                  for role in ("A", "B"))
    roots = tuple((n.state_id, F(1, 2)) for n in nodes)
    kernels, terminals, projection = [], [], []
    for i, node in enumerate(nodes):
        for ai, action in enumerate(ACTIONS):
            key = "root" + str(i) + "/" + action
            quality = ((1, 0, 1, 1) if i == 0 else (1, 0, 0, 0)) if ai == 0 else (
                (0, 1, 1, 1) if ai == 4 else (0, 0, 0, 0))
            item = terminal(key, quality, ai != 0, 1 if ai == 4 else 2)
            terminals.append(item)
            kernels.append(Kernel(node.state_id, action, COUNTS[ai], (Branch(F(1), None, key),)))
            projection.append((key, F(COUNTS[ai], 32)))
    return ProposalFiniteModel(SYNTHETIC, seal("coupled-original"), seal("synthetic-checkpoint"),
        "synthetic", (("source_fixture", seal("prospective-coupled-v1")),),
        nodes, roots, tuple(kernels), tuple(terminals), tuple(sorted(projection)))

def shared_child():
    """Two exact 1/3,2/3 atoms share each public child; root STOP is incomplete."""
    root = Node(seal("shared-root"), b"public-root", 2)
    children = tuple(Node(seal("shared-" + action), b"public-root/" + action.encode(), 1)
                     for action in ACTIONS[:4])
    nodes = (root,) + children
    root_stop = terminal("root/STOP", (0, 0, 0, 0), False, 0)
    terminals = [root_stop]
    kernels = [Kernel(root.state_id, "STOP", 12, (Branch(F(1), None, root_stop.key),))]
    projection = [(root_stop.key, F(12, 16))]
    for ai, child in enumerate(children):
        kernels.append(Kernel(root.state_id, ACTIONS[ai], 1,
                              (Branch(F(1, 3), child.state_id, None),
                               Branch(F(2, 3), child.state_id, None))))
        for aj, action in enumerate(ACTIONS):
            key = "child" + str(ai) + "/" + action
            item = terminal(key, (F(ai + 1, 4), F(aj, 4), F(1, 2), F(1, 4)),
                            True, 1 if aj == 4 else 2)
            terminals.append(item)
            kernels.append(Kernel(child.state_id, action, COUNTS[aj],
                                  (Branch(F(1), None, key),)))
            projection.append((key, F(COUNTS[aj], 256)))
    return ProposalFiniteModel(SYNTHETIC, seal("shared-original"), seal("synthetic-checkpoint"),
        "synthetic", (("source_fixture", seal("prospective-shared-v1")),),
        nodes, ((root.state_id, F(1)),), tuple(kernels), tuple(terminals),
        tuple(sorted(projection)))

def coupled_expected(model):
    by_public = {node.public_inputs: node.state_id for node in model.nodes}
    rows = ((by_public[b"public-A"], (F(29, 48), F(1, 16), F(1, 16), F(1, 16), F(5, 24))),
            (by_public[b"public-B"], (F(1, 16),) * 4 + (F(3, 4),)))
    metrics = {"failure_mass": F(1, 3),
               "modal_means": (F(1, 3), F(23, 48), F(25, 32), F(25, 32)),
               "joint_quality": F(19, 64), "fee": F(205, 768), "reward": F(23, 768),
               "depth_masses": (F(0), F(23, 48), F(25, 48)),
               "explicit_stop_mass": F(23, 48), "phase_compute_in_fee": False}
    return tuple(sorted(rows)), metrics
