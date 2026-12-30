"""Small exhaustive tests of the deletion oracle, packing and the exception."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from itertools import combinations_with_replacement,product
from film_guard_universal import *

def brute(rows):
    universe=set(e for row in rows.values() for e in row)
    for n in range(len(rows)+1):
        for picked in combinations(rows,n):
            if {e for i in picked for e in rows[i]}==universe:return n
    raise ValueError('cover')

def graph(n,items):
    g=[defaultdict(set) for _ in range(n)]
    for i,r,j in items:g[i][r].add(j);g[j][r.lower()].add(i)
    return g

def run():
    tests=0
    for size in range(1,5):
        for subset in combinations_with_replacement(range(1,8),size):
            rows={i:tuple(j for j in range(3) if s>>j&1) for i,s in enumerate(subset)}
            answer,_=exact(rows)
            check(len(answer)==brute(rows),'small set cover')
            # Nonnegative, deliberately unoptimized integral prices.
            expected=brute(rows)
            for prices in product((0,1,3),repeat=3):
                penalty=sum(max(0,sum(prices[e] for e in values)-2) for values in rows.values())
                lower=sum(prices[e] for e in transpose(rows))-penalty
                check((lower+1)//2<=expected,'integer bound')
            tests+=1
    all_edges=[(x,'A',y) for x in range(3) for y in range(3)]
    words=[''.join(p) for n in (1,2,3) for p in product('Aa',repeat=n)]
    compiled=plan(words)
    cases=0
    for mask in range(512):
        subset=[e for j,e in enumerate(all_edges) if mask>>j&1]
        g=graph(3,subset)
        index=graph_index(g,subset)
        predicted=[list(evaluate(index,u,compiled)) for u in range(3)]
        for k in range(len(subset)):
            sub=graph(3,subset[:k]+subset[k+1:])
            for i in range(3):
                for j,w in enumerate(words):
                    check((k in predicted[i][j])==(read(g,i,w)!=read(sub,i,w)),'critical fact')
                    cases+=1
    # Synthetic WwL path. Its suffix wL has an alternate support through the
    # original root, which the full program removes at the intermediate hop.
    words=['W','w','L','Ww','wL','WwL']
    links=[(0,'W',1),(2,'W',1),(2,'L',2),(0,'L',2)]
    g=graph(3,links)
    alt=graph(3,links[:2]+links[3:])
    check(read(g,0,'WwL')!=read(alt,0,'WwL') and read(g,1,'wL')==read(alt,1,'wL'),
          'unsafe suffix compression')
    roots,calls,receipt=universal(g,words,links)
    full=defaultdict(set);byroot=defaultdict(set)
    for mask in range(16):
        kept=[e for j,e in enumerate(links) if mask>>j&1]
        h=graph(3,kept)
        index=graph_index(h,kept)
        for s in range(3):
            for j,support in enumerate(evaluate(index,s,plan(words))):
                for e in support:
                    full[s*len(words)+j].add((mask,e))
                    byroot[s].add((mask,e))
    check(len(calls)==brute(full)==receipt['calls_lower'],'minimum calls')
    check(len(roots)==brute(byroot)==receipt['roots_lower'],'minimum starts')
    check({t for i in calls for t in full[i]}==set(transpose(full)),'all subgraphs')
    return dict(arbitrary_matrices=tests,integer_bounds=tests*27,images=512,
           deletion_comparisons=cases,exception_children=16,third_hop_needed=True,
           universal_calls=len(calls),universal_roots=len(roots))

if __name__=='__main__':print(json.dumps(run(),indent=1,sort_keys=True))
