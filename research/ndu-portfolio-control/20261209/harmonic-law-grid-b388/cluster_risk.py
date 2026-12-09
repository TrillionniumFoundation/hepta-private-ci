"""Proper risk from independent first-level prefix clusters.

Within a cluster, complete joint outputs may share stochastic prefixes. Only
cross-cluster PP terms are used. This source computes no neural gradients.
"""

from fractions import Fraction as F


def checked(value):
    require(len(value) == 2, "A two-sided rational interval is required")
    lower, upper = map(F, value)
    require(0 <= lower <= upper <= 1, "Native kernel/target mean must lie in [0,1]")
    return lower, upper


def require(condition, message):
    if not condition:
        raise ValueError(message)


def evaluate(clusters, pair_interval, target_mean_interval, target_pair_interval):
    """Uniform leaves and clusters; independent clusters are an external assumption.

    Identifiers label actual retained delivery addresses, not media values.
    Equal media bytes at different delivery addresses remain separate samples.
    """
    count = len(clusters)
    require(count >= 2 and all(len(cluster) > 0 for cluster in clusters), "At least two complete nonempty clusters")
    identities = [identity for cluster in clusters for identity in cluster]
    require(len(set(identities)) == len(identities), "A retained delivery address belongs to multiple leaves")
    pp_lower = pp_upper = pq_lower = pq_upper = F(0)
    used_pairs = 0
    for i in range(count):
        for identity in clusters[i]:
            lower, upper = checked(target_mean_interval(identity))
            weight = F(1, count * len(clusters[i]))
            pq_lower += weight * lower
            pq_upper += weight * upper
        for j in range(i + 1, count):
            weight = F(2, count * (count - 1) * len(clusters[i]) * len(clusters[j]))
            for left in clusters[i]:
                for right in clusters[j]:
                    lower, upper = checked(pair_interval(left, right))
                    pp_lower += weight * lower
                    pp_upper += weight * upper
                    used_pairs += 1
    qq_lower, qq_upper = checked(target_pair_interval)
    student = pp_lower - 2 * pq_upper, pp_upper - 2 * pq_lower
    result = student[0] + qq_lower, student[1] + qq_upper
    require(-2 <= student[0] <= student[1] <= 1, "Student risk range failed")
    return dict(risk_interval=list(map(str, result)), student_part_interval=list(map(str, student)),
                independent_units=count, complete_outputs=len(identities),
                used_cross_cluster_unordered_pairs=used_pairs, within_cluster_student_pairs_used=0,
                independence_and_correct_conditional_leaf_laws_are_execution_assumptions=True,
                neural_gradient_estimator_implemented=False)
