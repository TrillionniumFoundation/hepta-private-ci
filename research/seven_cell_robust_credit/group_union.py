"""Conflict graph for reusing exactly the same rules in both retrospective panels."""
from collections import Counter
from itertools import combinations,product
import json

from group_colors import chromatic
from group_common import coexist,winning
from group_complete_review import expanded
from price_memory_review import check,load
from week_share_review import cases

LABELS = ("retention","coverage")


def review():
    ref = load("group_common.json")
    choices = []
    edges = []
    for offset,label in enumerate(LABELS):
        groups,_ = expanded(label)
        rows,_ = cases(label)
        options = winning(groups,rows)
        check(list(options)==ref[label]["possible"])
        choices.append({30*offset+i:a for i,a in options.items()})
        edges.extend([[30*offset+i,30*offset+j] for i,j in ref[label]["edges"]])
    cross = []
    for i,j in product(*choices):
        if not any(coexist(a,b) for a in choices[0][i] for b in choices[1][j]):
            cross.append([i,j])
    minima = [chromatic(p+q,edges+cross) for p in combinations(choices[0],24)
              for q in combinations(choices[1],24)]
    return dict(cross=cross,targets=len(minima),counts=Counter(minima),lower=min(minima))


if __name__=="__main__":
    print(json.dumps(review(),sort_keys=True,indent=2))
