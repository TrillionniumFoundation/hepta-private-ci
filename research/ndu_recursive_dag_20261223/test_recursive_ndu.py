"""Six deterministic tests; no data, training, provider, or qualification framework."""
from dataclasses import FrozenInstanceError, replace
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from recursive_ndu import Action, Edge, Node, forward, pullback, MIN_KAPPA


def tower(kappa):
    left = Node("left", 0, 1, 1, (Action("draw", 0, (Edge(None, 0), Edge(None, math.log(2)))),))
    right = Node("right", 0, 1, 1, (Action("draw", 0, (Edge(None, 0),)),))
    root = Node("root", 0, 1, kappa, (Action("mix", 0, (Edge("left", 0, 1), Edge("right", 0, 1))),))
    return root, right, left


def directional_graph():
    leaf = Node("leaf", .07, .8, 1.2, (
        Action("a", .1, (Edge(None, -.2),)),
        Action("b", -.3, (Edge(None, .6, 0, .2), Edge(None, -.4, 0, -.1)))))
    middle = Node("middle", -.05, 1.1, .3, (Action("a", .2, (
        Edge("leaf", .2, .4, .3), Edge(None, -.1, 0, -.2))),))
    root = Node("root", .13, .9, .7, (
        Action("a", -.2, (Edge("middle", -.1, .8, .2), Edge(None, .4, 0, -.4))),
        Action("b", .3, (Edge("leaf", .2, .6, -.1), Edge(None, -.5, 0, .4)))))
    return root, leaf, middle


def direction(nodes):
    paths = []
    for i, node in enumerate(nodes):
        paths.extend((i, field) for field in ("c", "gamma", "kappa"))
        for a, action in enumerate(node.actions):
            paths.append((i, a, "logit"))
            for e, edge in enumerate(action.edges):
                paths.extend((i, a, e, field) for field in ("r", "logit"))
                if edge.child is not None:
                    paths.append((i, a, e, "beta"))
    return tuple((path, ((7 * i) % 11 - 5) / 32) for i, path in enumerate(paths))


def perturb(nodes, entries, h):
    out = list(nodes)
    for path, v in entries:
        n = out[path[0]]
        if len(path) == 2:
            out[path[0]] = replace(n, **{path[1]: getattr(n, path[1]) + h * v})
        else:
            actions = list(n.actions)
            action = actions[path[1]]
            if len(path) == 3:
                actions[path[1]] = replace(action, logit=action.logit + h * v)
            else:
                edges = list(action.edges)
                old = edges[path[2]]
                edges[path[2]] = replace(old, **{path[3]: getattr(old, path[3]) + h * v})
                actions[path[1]] = replace(action, edges=tuple(edges))
            out[path[0]] = replace(n, actions=tuple(actions))
    return tuple(out)


def directional_dot(nodes, entries, grads):
    terms = []
    for path, v in entries:
        g = grads[nodes[path[0]].key]
        if len(path) == 2:
            part = getattr(g, path[1])
        elif len(path) == 3:
            part = g.policy_logits[path[1]]
        else:
            field = "kernel_logits" if path[3] == "logit" else path[3]
            part = getattr(g, field)[path[1]][path[2]]
        terms.append(v * part)
    return math.fsum(terms)


class RecursiveNDUTests(unittest.TestCase):
    def test_constant_kappa_terminal_tower(self):
        tape = forward(tower(1), "root")
        # Exact terminal moment = (1 + 1/2 + 2)/4 = 7/8.
        self.assertAlmostEqual(tape.value, math.log(8 / 7), delta=2e-14)
        self.assertEqual(set(tape.values()), {"root", "left", "right"})
        for local in tape.nodes:
            self.assertAlmostEqual(math.fsum(local.physical), 1, delta=4e-15)
            self.assertTrue(all(p > 0 for p in local.physical + local.tilted))

    def test_mismatched_kappa_is_not_terminal_ce(self):
        value = forward(tower(2), "root").value
        recursive = -.5 * math.log(25 / 32)
        terminal = -.5 * math.log(13 / 16)
        self.assertAlmostEqual(value, recursive, delta=2e-14)
        self.assertGreater(abs(value - terminal), 1e-3)

    def test_shared_child_cotangents_are_added(self):
        common = Node("common", .1, .8, .6, (Action("draw", 0, (Edge(None, 0), Edge(None, .5))),))
        left = Node("left", 0, 2, 1, (Action("a", 0, (Edge("common", 0, 2),)),))
        right = Node("right", 0, 3, .9, (Action("a", 0, (Edge("common", 0, 3),)),))
        root = Node("root", 0, 1, 0, (Action("mix", 0, (Edge("left", 0, 1), Edge("right", 0, 1))),))
        nodes = (root, common, right, left)
        tape = forward(nodes, "root")
        grads = pullback(tape).by_key()
        self.assertAlmostEqual(tape.value, 6.5 * tape.values()["common"], delta=2e-14)
        self.assertAlmostEqual(grads["common"].value_adjoint, 6.5, delta=2e-14)
        self.assertAlmostEqual(grads["common"].c, 6.5, delta=2e-14)
        w0 = 1 / (1 + math.exp(-.3))
        expected_kernel = 6.5 * .8 * (.5 - w0) / .6
        self.assertAlmostEqual(grads["common"].kernel_logits[0][0], expected_kernel, delta=2e-12)
        self.assertAlmostEqual(grads["common"].r[0][0], 6.5 * .8 * w0, delta=2e-13)
        self.assertAlmostEqual(grads["left"].beta[0][0], tape.values()["common"], delta=2e-14)
        self.assertTrue(all(g.value_adjoint >= 0 and g.kappa <= 0 for g in grads.values()))
        plus = (root, replace(common, c=common.c + 1e-6), right, left)
        minus = (root, replace(common, c=common.c - 1e-6), right, left)
        fd = (forward(plus, "root").value - forward(minus, "root").value) / 2e-6
        self.assertAlmostEqual(fd, 6.5, delta=2e-9)

    def test_zero_risk_limit_and_numerical_endpoints(self):
        node = Node("s", .1, 1.5, 0, (
            Action("a", 0, (Edge(None, -2),)),
            Action("b", math.log(3), (Edge(None, 2),))))
        tape = forward((node,), "s")
        g = pullback(tape).by_key()["s"]
        self.assertAlmostEqual(tape.value, 1.6, delta=2e-14)
        self.assertAlmostEqual(g.kappa, -2.25, delta=2e-14)  # -gamma*Var/2, Var=3.
        self.assertEqual(g.r, ((.375,), (1.125,)))
        self.assertEqual(g.policy_logits, (-1.125, 1.125))
        self.assertEqual(g.kernel_logits, ((0.0,), (0.0,)))
        near = forward((replace(node, kappa=MIN_KAPPA),), "s")
        self.assertAlmostEqual(near.value, 1.6 - 2.25 * MIN_KAPPA, delta=1e-10)
        self.assertAlmostEqual(pullback(near).by_key()["s"].kappa, -2.25, delta=1e-5)
        h = 2.0**-18  # Within the admitted positive-kappa domain.
        right_difference = (forward((replace(node, kappa=h),), "s").value - tape.value) / h
        self.assertAlmostEqual(right_difference, g.kappa, delta=1e-5)
        large = Node("s", 0, 1, 64, (Action("draw", 0, (Edge(None, -1), Edge(None, 1))),))
        large_tape = forward((large,), "s")
        expected = -1 + (math.log(2) - math.log1p(math.exp(-128))) / 64
        self.assertAlmostEqual(large_tape.value, expected, delta=2e-14)
        self.assertAlmostEqual(pullback(large_tape).by_key()["s"].kappa, -math.log(2) / 4096, delta=2e-14)

    def test_directional_derivative_all_parameter_families(self):
        nodes = directional_graph()
        entries = direction(nodes)
        tape = forward(nodes, "root")
        grads = pullback(tape, seed=.73).by_key()
        expected = directional_dot(nodes, entries, grads)
        for h in (2e-5, 1e-5):
            actual = .73 * (forward(perturb(nodes, entries, h), "root").value
                            - forward(perturb(nodes, entries, -h), "root").value) / (2 * h)
            self.assertAlmostEqual(actual, expected, delta=2e-7)
        for g in grads.values():
            self.assertAlmostEqual(math.fsum(g.policy_logits), 0, delta=2e-13)
            for row in g.kernel_logits:
                self.assertAlmostEqual(math.fsum(row), 0, delta=2e-13)
            self.assertGreaterEqual(g.value_adjoint, 0)
            self.assertLessEqual(g.kappa, 0)

    def test_admission_and_ordinary_immutability(self):
        valid = Node("s", 0, 1, 1, (Action("a", 0, (Edge(None, 0),)),))
        invalid = (
            (replace(valid, kappa=True),),
            (replace(valid, kappa=MIN_KAPPA / 2),),
            (replace(valid, c=float("nan")),),
            (replace(valid, c=10**1000),),
            (replace(valid, gamma=-1),),
            (replace(valid, actions=[valid.actions[0]]),),
            (replace(valid, actions=(replace(valid.actions[0], logit=17),)),),
            (replace(valid, actions=(Action("a", 0, (Edge(None, 0, 1),)),)),),
            (replace(valid, actions=(Action("a", 0, (Edge("missing", 0, 1),)),)),),
            (replace(valid, actions=(Action("a", 0, (Edge("s", 0, 1),)),)),),
            (replace(valid, actions=(Action("a", 0, (Edge(None, 0), Edge(None, 129))),)),),
        )
        for nodes in invalid:
            with self.subTest(nodes=repr(nodes)[:100]), self.assertRaises(ValueError):
                forward(nodes, "s")
        self.assertEqual(forward((replace(valid, gamma=0, c=.4),), "s").value, .4)
        with self.assertRaises(FrozenInstanceError):
            valid.gamma = 2


if __name__ == "__main__":
    unittest.main(verbosity=2)
