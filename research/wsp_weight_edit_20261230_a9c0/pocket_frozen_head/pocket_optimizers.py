"""Matched fixed-feature solvers; every numerical model here is float64."""
import math
import torch

RIDGE = 2 ** -12
BETA = .1

def ridge_ball(hidden, initial, labels, radius, probability, keep=None):
    n, classes, width = hidden.shape
    h = hidden-hidden.mean(1, keepdim=True)
    target = torch.full((n,classes), math.log((1-probability)/(classes-1)), dtype=torch.float64)
    target[torch.arange(n), labels] = math.log(probability)
    target -= target.mean(1, keepdim=True)
    residual = target-(initial-initial.mean(1,keepdim=True))
    weight = torch.ones(n, dtype=torch.float64)
    if keep is not None:
        residual[keep] = 0
        weight[keep] = 16
    scale = weight.sqrt()/math.sqrt(n)
    x = (h*scale[:,None,None]).reshape(-1,width)
    b = (residual*scale[:,None]).reshape(-1)
    u, sigma, vt = torch.linalg.svd(x, full_matrices=False)
    projected = u.T@b
    def solution(multiplier):
        return vt.T@(sigma*projected/(sigma.square()+RIDGE+multiplier))
    free = solution(0.)
    multiplier, bounded = 0., free
    if torch.linalg.vector_norm(free) > radius:
        lower, upper = 0., 1.
        while torch.linalg.vector_norm(solution(upper)) > radius:
            upper *= 2
        for _ in range(80):
            middle = (lower+upper)/2
            if torch.linalg.vector_norm(solution(middle)) > radius:
                lower = middle
            else:
                upper = middle
        multiplier, bounded = upper, solution(upper)
    residual_kkt = x.T@(x@bounded-b)+(RIDGE+multiplier)*bounded
    return bounded, free, {'lagrange_multiplier':multiplier,
                           'kkt_maxabs':float(residual_kkt.abs().max()),
                           'unconstrained_norm':float(torch.linalg.vector_norm(free)),
                           'rank_relative_1e_10':int((sigma > sigma.max()*1e-10).sum())}

def objective(hidden, initial, labels, delta, ndu):
    logits = initial+torch.einsum('nkd,d->nk',hidden,delta)
    value = torch.log_softmax(logits,-1)[torch.arange(len(labels)),labels]
    loss = -value.mean()
    if ndu:
        loss += BETA*torch.sqrt(1+value.var(unbiased=False))
    return loss+RIDGE*delta.square().sum()/2

def gradient(hidden, initial, labels, delta, ndu):
    logits = initial+torch.einsum('nkd,d->nk',hidden,delta)
    logp = torch.log_softmax(logits,-1)
    value = logp[torch.arange(len(labels)),labels]
    coefficients = logp.exp()
    coefficients[torch.arange(len(labels)),labels] -= 1
    if ndu:
        factor = 1-BETA*(value-value.mean())/torch.sqrt(1+value.var(unbiased=False))
        coefficients *= factor[:,None]
    return torch.einsum('nk,nkd->d',coefficients,hidden)/len(labels)+RIDGE*delta

def project(value,radius):
    norm = float(torch.linalg.vector_norm(value))
    return value*min(1.,radius/max(norm,1e-300))

def adam(hidden, initial, labels, radius, rate, ndu, steps=128):
    delta = torch.zeros(hidden.shape[-1],dtype=torch.float64,requires_grad=True)
    optimizer = torch.optim.Adam([delta],lr=rate)
    for _ in range(steps):
        optimizer.zero_grad()
        loss = objective(hidden,initial,labels,delta,ndu)
        loss.backward()
        optimizer.step()
        with torch.no_grad():
            delta.copy_(project(delta,radius))
    return delta.detach(), {'gradient_steps':steps,'objective':float(objective(hidden,initial,labels,delta,ndu).detach())}

def pgd(hidden,initial,labels,radius,multiplier,ndu,steps=128):
    centered = hidden-hidden.mean(1,keepdim=True)
    spectral = float(torch.linalg.matrix_norm(centered.reshape(-1,hidden.shape[-1]),ord=2))
    lipschitz = spectral*spectral/(2*len(labels))+RIDGE
    step = multiplier/lipschitz
    delta = torch.zeros(hidden.shape[-1],dtype=torch.float64)
    backtracks = 0
    for _ in range(steps):
        value = objective(hidden,initial,labels,delta,ndu)
        g = gradient(hidden,initial,labels,delta,ndu)
        for _ in range(31):
            candidate = project(delta-step*g,radius)
            change = candidate-delta
            next_value = objective(hidden,initial,labels,candidate,ndu)
            if next_value <= value+torch.dot(g,change)+change.square().sum()/(2*step)+1e-13:
                break
            step /= 2
            backtracks += 1
        else:
            raise RuntimeError('projected gradient line search failed')
        delta = candidate
    g = gradient(hidden,initial,labels,delta,ndu)
    gap = torch.dot(g,delta)+radius*torch.linalg.vector_norm(g)
    return delta, {'gradient_steps':steps,'backtracks':backtracks,'final_step':step,
                   'numerical_convex_gap':float(gap),'gap_is_outward_rounded':False,
                   'objective':float(objective(hidden,initial,labels,delta,ndu))}
