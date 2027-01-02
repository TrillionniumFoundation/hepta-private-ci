"""Independent normalized rational transition-matrix and distance references."""
from fractions import Fraction as F

CALLS = dict(posteriors=0, emission_updates=0, distance_coordinates=0)


def posterior(observations):
    p = [F(1, 6)] * 6
    for t, observation in enumerate(observations):
        if observation not in (-1, 1):
            raise ValueError("binary observations required")
        transition = [[F(0) for _ in range(6)] for _ in range(6)]
        transition[0][0] = transition[1][1] = F(1)
        if t == 0:
            transition[2][2] = transition[3][3] = F(1)
        else:
            transition[2][2] = transition[3][3] = F(7, 8)
            transition[2][3] = transition[3][2] = F(1, 8)
        if t == 48:
            transition[4][5] = transition[5][4] = F(1)
        else:
            transition[4][4] = transition[5][5] = F(1)
        predicted = [sum((p[i] * transition[i][j] for i in range(6)), F(0)) for j in range(6)]
        likelihood = [F(13, 20) if observation == 1 else F(7, 20),
                      F(7, 20) if observation == 1 else F(13, 20)]
        likelihood += [F(4, 5) if observation == 1 else F(1, 5),
                       F(1, 5) if observation == 1 else F(4, 5)] * 2
        unnormalized = [a * b for a, b in zip(predicted, likelihood)]
        normalizer = sum(unnormalized, F(0))
        p = [v / normalizer for v in unnormalized]
        CALLS["emission_updates"] += 1
    CALLS["posteriors"] += 1
    return tuple(p)


def local_matches(observations, templates):
    result = []
    for i, template in enumerate(templates):
        distance = F(0)
        for value, center in zip(observations.flat, template.flat):
            difference = F(float(value)) - F(float(center))
            distance += difference * difference
            CALLS["distance_coordinates"] += 1
            if distance > F(1, 64):
                break
        if distance <= F(1, 64):
            result.append(i)
    return result


def compare_posterior(weights, observations):
    exact = posterior(observations)
    total = sum(weights)
    return all(p == F(w, total) for p, w in zip(exact, weights))
