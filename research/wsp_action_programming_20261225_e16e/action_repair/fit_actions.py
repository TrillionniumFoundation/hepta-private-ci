import math
import numpy as np


def objective(matrix, target, weights, parameters):
    residual = np.maximum(target - matrix @ parameters, 0.0)
    weighted = weights * residual
    return float(residual @ weighted), -2 * matrix.T @ weighted


def lower_bound(matrix, target, weights, parameters, radius):
    multipliers = 2 * weights * np.maximum(target - matrix @ parameters, 0.0)
    return float(multipliers @ target - np.sum(multipliers ** 2 / (4 * weights))
                 - radius * np.linalg.norm(matrix.T @ multipliers))


def trust_quadratic(matrix, target, weights, radius):
    gram = matrix.T @ (weights[:, None] * matrix)
    right = matrix.T @ (weights * target)
    eigenvalues, eigenvectors = np.linalg.eigh((gram + gram.T) / 2)
    scale = max(1.0, float(np.max(np.abs(eigenvalues))))
    if np.min(eigenvalues) < -1e-12 * scale:
        raise ArithmeticError("indefinite computed Gram")
    eigenvalues = np.maximum(eigenvalues, 0)
    coordinates = eigenvectors.T @ right
    positive = eigenvalues > np.finfo(float).eps * scale * len(eigenvalues)
    unconstrained = np.divide(coordinates, eigenvalues, out=np.zeros_like(coordinates), where=positive)
    if np.linalg.norm(unconstrained) <= radius and np.linalg.norm(coordinates[~positive]) < 1e-13:
        return eigenvectors @ unconstrained
    lower, upper = 0.0, max(1.0, float(np.linalg.norm(coordinates)) / radius)
    for _ in range(96):
        midpoint = (lower + upper) / 2
        norm = np.linalg.norm(coordinates / (eigenvalues + midpoint))
        if norm > radius:
            lower = midpoint
        else:
            upper = midpoint
    return eigenvectors @ (coordinates / (eigenvalues + upper))


def direct(matrix, target, weights, radius, maximum_iterations=96):
    parameters = np.zeros(matrix.shape[1])
    lipschitz = 2 * float(np.sum(weights[:, None] * matrix * matrix))
    fallbacks = 0
    for iteration in range(maximum_iterations + 1):
        loss, gradient = objective(matrix, target, weights, parameters)
        bound = lower_bound(matrix, target, weights, parameters, radius)
        gap = loss - bound
        if -1e-12 <= gap <= 1e-12 + 1e-8 * loss or iteration == maximum_iterations:
            break
        residual = target - matrix @ parameters
        active = residual >= 0
        proposal = trust_quadratic(matrix[active], target[active], weights[active], radius)
        direction = proposal - parameters
        if gradient @ direction >= 0:
            proposal = parameters - gradient / max(lipschitz, 1e-300)
            proposal *= min(1.0, radius / max(float(np.linalg.norm(proposal)), 1e-300))
            direction = proposal - parameters
            fallbacks += 1
        change = matrix @ direction
        derivative = lambda step: -2 * float((weights * np.maximum(residual - step * change, 0)) @ change)
        if derivative(1) <= 0:
            step = 1.0
        else:
            lower, upper = 0.0, 1.0
            for _ in range(64):
                midpoint = (lower + upper) / 2
                if derivative(midpoint) < 0:
                    lower = midpoint
                else:
                    upper = midpoint
            step = (lower + upper) / 2
        proposed = parameters + step * direction
        proposed_loss, _ = objective(matrix, target, weights, proposed)
        if proposed_loss > loss + 1e-13 * max(loss, 1):
            raise ArithmeticError("nonmonotone full hinge objective")
        if np.array_equal(parameters, proposed):
            break
        parameters = proposed
    loss, _ = objective(matrix, target, weights, parameters)
    bound = lower_bound(matrix, target, weights, parameters, radius)
    return parameters, {"loss": loss, "dual_lower_bound": bound, "gap": loss - bound,
                        "iterations": iteration, "projected_gradient_fallbacks": fallbacks,
                        "model_backward_calls": 0, "optimizer_gradient_steps": 0,
                        "numerical_surrogate_optimality": -1e-12 <= loss - bound <= 1e-12 + 1e-8 * loss}


def adam(matrix, target, weights, radius, steps=4096):
    parameters = np.zeros(matrix.shape[1])
    first_moment = np.zeros_like(parameters)
    second_moment = np.zeros_like(parameters)
    for iteration in range(1, steps + 1):
        _, gradient = objective(matrix, target, weights, parameters)
        first_moment = 0.9 * first_moment + 0.1 * gradient
        second_moment = 0.999 * second_moment + 0.001 * gradient * gradient
        parameters -= 0.01 * (first_moment / (1 - 0.9 ** iteration)) / (np.sqrt(second_moment / (1 - 0.999 ** iteration)) + 1e-8)
        parameters *= min(1.0, radius / max(float(np.linalg.norm(parameters)), 1e-300))
    loss, _ = objective(matrix, target, weights, parameters)
    return parameters, {"loss": loss, "dual_lower_bound": lower_bound(matrix, target, weights, parameters, radius),
                        "model_backward_calls": 0, "optimizer_gradient_steps": steps,
                        "gradient_scope": "exact weight gradient of the affine action hinge; no encoder backpropagation"}
