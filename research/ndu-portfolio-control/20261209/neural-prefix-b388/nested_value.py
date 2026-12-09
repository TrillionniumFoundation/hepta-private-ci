"""Conditional prefix-tree value qualification, without neural execution.

The reader consumes a fully retained tree from a separate frozen generator
adapter. It cannot establish conditional IID innovations or truthful state
cloning merely by checking receipt strings; those are execution contracts.
"""

from fractions import Fraction as F
from math import isqrt
import re


def require(condition, message):
    if not condition:
        raise ValueError(message)


def f(z, income, beta):
    require(z > 0 and income >= 0 and beta > 0, "Positive harmonic domain required")
    return z / (income * z + beta)


def sqrt_up(value, bits=128):
    value = F(value)
    require(value >= 0 and type(bits) is int and bits > 0, "Invalid square-root enclosure")
    scaled = value * (1 << (2 * bits))
    integer = isqrt(scaled.numerator // scaled.denominator)
    if integer * integer * scaled.denominator < scaled.numerator:
        integer += 1
    return F(integer, 1 << bits)


def log_upper(value):
    """Integer ceil(log2(value)) >= ln(value), for value > 1."""
    value = F(value)
    require(value > 1, "Log argument must exceed one")
    exponent = max(0, value.numerator.bit_length() - value.denominator.bit_length())
    while F(1 << exponent) < value:
        exponent += 1
    while exponent and F(1 << (exponent - 1)) >= value:
        exponent -= 1
    return F(exponent)


def counts(branching):
    require(branching and all(type(n) is int and n > 0 for n in branching), "Invalid branching")
    widths = [1]
    for n in branching:
        widths.append(widths[-1] * n)
    return dict(widths=widths, internal_nodes=sum(widths[:-1]),
                core_transitions=sum(widths[1:]), complete_outputs=widths[-1])


def qualify(tree, specification):
    """Return a conservative root interval, conditional on the sampling contract.

    No tree node is replaced on failure. Prefix laws and all utility parameters
    must be fixed before this tree's innovations are drawn. One root tree here
    qualifies one fixed input/model/profile, not an aggregate 410-input law.
    """
    require(specification["schema"] == "hepta.harmonic-prefix-tree.v1", "Unknown tree specification")
    require(specification["role"] == "QUALIFICATION", "This API does not choose steps on TEST")
    require(specification["last_step_includes_complete_emission"] is True,
            "The final independent innovation bundle must include the complete emission")
    require(specification["total_bounded_kernel_is_an_assumption"] is True,
            "A total bounded law must be declared; completion alone does not establish it")
    branching = specification["branching"]
    work = counts(branching)
    income = tuple(F(x) for x in specification["income"])
    beta = tuple(F(x) for x in specification["beta"])
    require(len(income) == len(beta) == len(branching) and min(income) >= 0 and min(beta) > 0,
            "Stage profile changed")
    terminal = tuple(F(x) for x in specification["terminal_inverse_bounds"])
    require(len(terminal) == 2 and 0 < terminal[0] <= terminal[1], "Terminal range required")
    alpha = F(specification["alpha"])
    require(0 < alpha < 1, "Invalid error budget")
    bindings = specification["bindings"]
    require(set(bindings) == {"model", "encoder", "input", "target", "preference", "kernel", "policy"}
            and all(re.fullmatch(r"[0-9a-f]{64}", value) for value in bindings.values()),
            "All frozen scientific identities must be explicit")
    ranges = [None] * (len(branching) + 1)
    ranges[-1] = terminal
    for depth in reversed(range(len(branching))):
        ranges[depth] = tuple(f(x, income[depth], beta[depth]) for x in ranges[depth + 1])
    # Half the error budget covers all conditional node intervals; the other
    # half covers a global bounded-differences interval with a bias correction.
    delta = alpha / (2 * work["internal_nodes"])
    addresses = set()
    observations = []

    def visit(node, depth, parent_hash):
        require(node["bindings"] == bindings and node["depth"] == depth, "Frozen identity/depth changed")
        require(re.fullmatch(r"[0-9a-f]{64}", node["state_sha256"]), "Missing complete-state identity")
        if depth:
            require(node["parent_state_sha256"] == parent_hash, "Child was not linked to its frozen prefix")
            address = node["innovation_address"]
            require(type(address) is str and address and address not in addresses, "Repeated innovation address")
            addresses.add(address)
        if depth == len(branching):
            require("children" not in node and node["status"] == "delivered", "Incomplete terminal output")
            media = node["complete_media_sha256"]
            require(set(media) == {"text", "audio", "image", "video"}
                    and all(re.fullmatch(r"[0-9a-f]{64}", value) for value in media.values()),
                    "Complete joint media identity required")
            interval = tuple(F(x) for x in node["inverse_interval"])
            require(len(interval) == 2 and terminal[0] <= interval[0] <= interval[1] <= terminal[1],
                    "Leaf inverse interval outside registered payoff bounds")
            return interval, interval
        require(node["status"] == "complete_prefix" and len(node["children"]) == branching[depth],
                "A partial prefix tree cannot yield a complete value certificate")
        children = [visit(child, depth + 1, node["state_sha256"]) for child in node["children"]]
        child_intervals = [row[0] for row in children]
        numerical = [row[1] for row in children]
        lower, upper = ranges[depth + 1]
        radius = sqrt_up((upper - lower) ** 2 * log_upper(2 / delta) / (2 * branching[depth]))
        mean_lower = sum(row[0] for row in child_intervals) / branching[depth]
        mean_upper = sum(row[1] for row in child_intervals) / branching[depth]
        z_lower, z_upper = max(lower, mean_lower - radius), min(upper, mean_upper + radius)
        require(z_lower <= z_upper, "Invalid confidence interval")
        result = f(z_lower, income[depth], beta[depth]), f(z_upper, income[depth], beta[depth])
        nested_interval = tuple(f(sum(row[coordinate] for row in numerical) / branching[depth],
                                  income[depth], beta[depth]) for coordinate in (0, 1))
        observations.append(dict(depth=depth, state_sha256=node["state_sha256"],
                                 child_count=branching[depth], alpha=str(delta), radius=str(radius),
                                 interval=list(map(str, result))))
        return result, nested_interval

    node_result, nested_interval = visit(tree, 0, None)
    require(len(observations) == work["internal_nodes"] and len(addresses) == work["core_transitions"],
            "The full registered prefix population was not consumed")
    lipschitz, bias = [], F(0)
    for depth in range(len(branching)):
        lower = ranges[depth + 1][0]
        lipschitz.append(beta[depth] / (income[depth] * lower + beta[depth]) ** 2)
    for depth in reversed(range(len(branching))):
        lower, upper = ranges[depth + 1]
        curvature_half = income[depth] * beta[depth] / (income[depth] * lower + beta[depth]) ** 3
        bias = lipschitz[depth] * bias + curvature_half * (upper - lower) ** 2 / (4 * branching[depth])
    square_sensitivity, product_lipschitz = F(0), F(1)
    for depth in range(1, len(branching) + 1):
        product_lipschitz *= lipschitz[depth - 1]
        lower, upper = ranges[depth]
        square_sensitivity += product_lipschitz ** 2 * (upper - lower) ** 2 / work["widths"][depth]
    concentration = sqrt_up(log_upper(4 / alpha) * square_sensitivity / 2)
    global_result = (max(ranges[0][0], nested_interval[0] - concentration),
                     min(ranges[0][1], nested_interval[1] + concentration + bias))
    result = max(node_result[0], global_result[0]), min(node_result[1], global_result[1])
    require(result[0] <= result[1], "The two confidence enclosures do not intersect")
    return dict(schema="hepta.harmonic-prefix-tree.certificate.v1", complete=True,
                conditional_iid_and_truthful_state_adapter_are_assumptions=True,
                total_bounded_kernel_is_an_assumption=True,
                root_inverse_interval=list(map(str, result)),
                root_utility_interval=[str(1 / result[1]), str(1 / result[0])],
                confidence_error_budget=str(alpha), node_error_budget=str(delta),
                node_union_interval=list(map(str, node_result)),
                nested_estimator_numerical_interval=list(map(str, nested_interval)),
                global_bounded_differences_interval=list(map(str, global_result)),
                nested_downward_bias_upper=str(bias), squared_sensitivity_sum=str(square_sensitivity),
                bounded_differences_radius_upper=str(concentration),
                work=work, bindings=bindings, node_intervals=observations,
                unbiased_point_estimator_claimed=False, neural_executions_by_reader=0)
