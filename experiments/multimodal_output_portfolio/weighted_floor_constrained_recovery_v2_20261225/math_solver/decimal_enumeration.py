"""Independent high-precision complete-policy and executed-path enumeration.

This module does not call the production backups, driver solver, Pareto code,
or selector. It treats exported binary64 coefficients/probabilities/terminal
values as declared numerical inputs, and records ordinary Decimal evidence.
"""
from decimal import Decimal, localcontext
from itertools import product


def exact(value):
    return Decimal.from_float(float(value))


class Enumerator:
    def __init__(self, precision):
        if precision not in (90, 120):
            raise ValueError("only the two predeclared independent precisions are admitted")
        self.precision = precision
        self.bisections = 4*precision
        self.root_cache = {}
        self.implicit_solves = 0

    def implicit(self, coefficient_words, p_word, minus, plus):
        key = (coefficient_words, p_word, minus, plus)
        if key in self.root_cache:
            return self.root_cache[key]
        rho, cubic, amplitude = (exact(v) for v in coefficient_words)
        p = exact(p_word)
        q = 1-p
        z = (p*q).sqrt()*(plus-minus)
        e = (2*z).exp()
        t = (e-1)/(e+1)
        rhs = q*minus+p*plus-amplitude*t*t
        endpoint = rhs/(1+rho)
        lower, upper = min(Decimal(0), endpoint), max(Decimal(0), endpoint)
        for _ in range(self.bisections):
            midpoint = (lower+upper)/2
            if (1+rho)*midpoint+cubic*midpoint**3 >= rhs:
                upper = midpoint
            else:
                lower = midpoint
        result = (lower+upper)/2
        self.root_cache[key] = result
        self.implicit_solves += 1
        return result

    def context(self, context):
        """All 243 words; external moments are independently summed over paths."""
        with localcontext() as arithmetic:
            arithmetic.prec = self.precision
            eta, price = Decimal(4), exact(.0005)
            position = {key: j for j, key in enumerate(context.decision_keys)}
            ordered = sorted(context.nodes, key=lambda key: (context.nodes[key].generation, key))
            descendants = {}
            for key in reversed(ordered):
                node = context.nodes[key]
                active = [] if node.generation == 2 else [position[key]]
                for child in node.children:
                    active.extend(descendants[child])
                if len(active) != len(set(active)):
                    raise ValueError("the independent enumerator rejects a shared-decision DAG")
                descendants[key] = tuple(sorted(active))
            vertices = tuple(tuple(Decimal(14 if j == chosen else 1)/16 for j in range(3))
                             for chosen in range(3))
            path_moment_factor = {key: (-eta*(exact(node.terminal_ce)
                -price*(3+18*node.generation))).exp() for key, node in context.nodes.items()}
            leaf_moment = {key: (-eta*(exact(node.terminal_ce)-3*price)).exp()
                           for key, node in context.nodes.items()}
            refinement_factor = (eta*18*price).exp()
            all_points, subtrees = [], {}
            maximum_path_mass_error = Decimal(0)
            maximum_external_assembly_difference = Decimal(0)

            def evaluate(word):
                nonlocal maximum_path_mass_error, maximum_external_assembly_difference
                policies = {}
                for key in ordered:
                    node = context.nodes[key]
                    policies[key] = ((Decimal(1), Decimal(0), Decimal(0)) if node.generation == 2
                        else tuple(exact(v) for v in node.original_policy) if word is None
                        else vertices[word[position[key]]])
                ndu, local_moment = {}, {}
                for key in reversed(ordered):
                    node = context.nodes[key]
                    actions = [exact(node.terminal_ce)-3*price]
                    risks = [leaf_moment[key]]
                    if node.generation < 2:
                        for a in range(2):
                            minus, plus = node.children[2*a:2*a+2]
                            p = exact(node.probability_plus[a])
                            actions.append(self.implicit(node.coefficients, node.probability_plus[a],
                                ndu[minus], ndu[plus])-18*price)
                            risks.append(refinement_factor*((1-p)*local_moment[minus]+p*local_moment[plus]))
                        moment = sum(weight*(-eta*utility).exp()
                                     for weight, utility in zip(policies[key], actions))
                        ndu[key] = -moment.ln()/eta
                        local_moment[key] = sum(w*m for w, m in zip(policies[key], risks))
                    else:
                        ndu[key], local_moment[key] = actions[0], risks[0]
                    if word is not None:
                        partial = tuple(word[i] if i in descendants[key] else -1 for i in range(5))
                        address = (key, partial)
                        current = (ndu[key], local_moment[key])
                        if address in subtrees and subtrees[address] != current:
                            raise AssertionError("one visible subtree has two high-precision values")
                        subtrees[address] = current
                reaches = {context.root: Decimal(1)}
                external = mass = work = Decimal(0)
                for key in ordered:
                    node = context.nodes[key]
                    stop_mass = reaches[key]*policies[key][0]
                    external += stop_mass*path_moment_factor[key]
                    mass += stop_mass
                    work += stop_mass*(3+18*node.generation)
                    if node.generation < 2:
                        for a in range(2):
                            minus, plus = node.children[2*a:2*a+2]
                            p = exact(node.probability_plus[a])
                            reaches[minus] = reaches[key]*policies[key][a+1]*(1-p)
                            reaches[plus] = reaches[key]*policies[key][a+1]*p
                maximum_path_mass_error = max(maximum_path_mass_error, abs(mass-1))
                maximum_external_assembly_difference = max(maximum_external_assembly_difference,
                    abs(external-local_moment[context.root]))
                return {"word": word, "value": ndu[context.root], "moment": external,
                        "ndu_order_moment": (-eta*ndu[context.root]).exp(), "work": work,
                        "path_mass": mass}

            for word in product(range(3), repeat=5):
                all_points.append(evaluate(word))
            original = evaluate(None)
            if len(all_points) != 243 or len(context.nodes) != 21:
                raise AssertionError("the fixed complete enumeration size changed")
            if maximum_path_mass_error > Decimal("2e-13"):
                raise AssertionError("the exported original or grid path law is not normalized")
            if maximum_external_assembly_difference > Decimal(10)**(-self.precision+8):
                raise AssertionError("independent direct path integration differs from the local moment")
            return {"points": all_points, "original": original, "subtrees": subtrees,
                    "maximum_path_mass_error": maximum_path_mass_error,
                    "maximum_external_assembly_difference": maximum_external_assembly_difference}

    def joint(self, left, right):
        with localcontext() as arithmetic:
            arithmetic.prec = self.precision
            factor = (4*exact(.0005)).exp()
            return {"ndu_order_moment": factor*(left["ndu_order_moment"]+right["ndu_order_moment"])/2,
                    "moment": factor*(left["moment"]+right["moment"])/2,
                    "mean_work": 1+(left["work"]+right["work"])/2}

    def joint_candidates(self, models):
        """No pruning: all 118100 identities in predeclared rank order."""
        rank = 0
        for name in ("anchor", "selected"):
            left, right = models[name]
            for i, a in enumerate(left["points"]):
                for j, b in enumerate(right["points"]):
                    yield rank, name, i, j, self.joint(a, b)
                    rank += 1
        for name in ("anchor", "selected"):
            left, right = models[name]
            yield rank, name, None, None, self.joint(left["original"], right["original"])
            rank += 1
        if rank != 118100:
            raise AssertionError("the finite complete policy universe changed")
