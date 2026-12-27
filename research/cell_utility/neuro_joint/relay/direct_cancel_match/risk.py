"""Exact marginal utility and cross-request covariance in one synchronous batch."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import combinations
from ..direct_repeated.study import check
from ..direct_cancel_cells.model import category,loss,classify
from .couple import joint


def links(keys):
    nodes = defaultdict(list)
    for i,row in keys.items():
        for x in row:
            nodes[x].append(i)
    return {pair for users in nodes.values() for pair in combinations(sorted(users),2)}


def moments(values):
    means,probabilities = {},{}
    total = variance = rate = square = F(0)
    for i,row in values.items():
        means[i] = sum(row.values())/len(row)
        probabilities[i] = F(sum(x<0 for x in row.values()),len(row))
        total += means[i]
        variance += sum(v*v for v in row.values())/len(row)-means[i]**2
        rate += probabilities[i]
        square += probabilities[i]**2
    return dict(expected=total,variance=variance,loss_mass=rate,loss_squares=square),means,probabilities


def risk(keys,values,method,pairs,means,probabilities):
    delta = losses = F(0)
    edges = links(keys) if method=="rank" else pairs if method=="pair" else ()
    for a,b in edges:
        mass = joint(keys[a],keys[b],method)
        product = sum(t*values[a][x]*values[b][y] for (x,y),t in mass.items())
        both = sum(t for (x,y),t in mass.items() if values[a][x]<0 and values[b][y]<0)
        delta += 2*(product-means[a]*means[b])
        losses += both-probabilities[a]*probabilities[b]
    return delta,losses


def update(c,method,profiles,paths,pairs,paid,labels,price):
    keys = {i:profiles[i][0] for i in paid}
    values = {}
    for i,(row,prior,policy) in profiles.items():
        answers,label = labels[i]
        pred = prior
        if i in keys:
            x,z = paths[i]
            check(x in row and category(answers[x])==z,"reply")
            pred = policy[z]
            old = loss(prior,label)
            values[i] = {k:old-loss(policy[category(answers[k])],label)-price for k in row}
            c["sample"] += values[i][x]
            c["losses"] += int(values[i][x]<0)
        c["hits"] += int(classify(pred)==label)
        c["tasks"] += 1
    baseline,means,probabilities = moments(values)
    check(all(t>=0 for t in means.values()),"marginal protection")
    c.update(baseline)
    add,extra = risk(keys,values,method,pairs,means,probabilities)
    c["variance"] += add
    c["loss_covariance"] += extra


def finish(c):
    amount = c["loss_mass"]
    c["loss_pairs"] = (amount**2-c.pop("loss_squares"))/2+c["loss_covariance"]
    check(c["variance"]>=0 and c["loss_pairs"]>=0,"risk")
    c["expected"] /= c["tasks"]
    c["sample"] = F(c.get("sample",0))/c["tasks"]
    c.setdefault("losses",0)
    return c
