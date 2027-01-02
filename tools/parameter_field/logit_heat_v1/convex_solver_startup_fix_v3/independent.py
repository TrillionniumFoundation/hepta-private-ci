"""Scalar-softmax, per-row Kronecker reference; no fitting or production calls."""
import math
import numpy as np


def evaluate(data, b):
    n, k = data.x.shape
    v = data.classes
    probs, losses, gradients = [], [], []
    hessian = np.zeros((k*v, k*v))
    for x, y, w in zip(data.x, data.y, data.w):
        scores = [math.fsum(float(x[j])*float(b[j, c]) for j in range(k)) for c in range(v)]
        maximum = max(scores)
        exponentials = [math.exp(z-maximum) for z in scores]
        denominator = math.fsum(exponentials)
        q = np.asarray([a/denominator for a in exponentials])
        probs.append(q)
        losses.append(int(w)*(math.log(denominator)+maximum-scores[int(y)]))
        error = q.copy(); error[int(y)] -= 1
        gradients.append(int(w)*np.outer(x, error))
        hessian += int(w)*np.kron(np.outer(x, x), np.diag(q)-np.outer(q, q))
    raw_gradient = np.asarray([[math.fsum(float(g[j, c]) for g in gradients)
                                for c in range(v)] for j in range(k)])
    raw_loss, lam = math.fsum(losses), 1/data.weight
    probabilities = np.asarray(probs)
    correct = int(np.sum(probabilities.argmax(axis=1) == data.y))
    return {"raw_loss": raw_loss, "raw_gradient": raw_gradient,
            "raw_hessian": hessian, "probabilities": probabilities,
            "objective": raw_loss/data.weight + lam*math.fsum(float(a)*float(a) for a in b.ravel())/2,
            "gradient": raw_gradient/data.weight+lam*b,
            "hessian": hessian/data.weight+lam*np.eye(k*v),
            "metrics": {"mean_nll": raw_loss/data.weight, "correct": correct,
                        "rows": n, "accuracy": correct/n}}
