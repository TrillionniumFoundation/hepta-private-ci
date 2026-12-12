"""Exact finite sparse permutation transport. Calibrated on six fixed artificial groups."""
from itertools import combinations,permutations
from collections import Counter
from pathlib import Path
import sys,json
import repair,blocks,codebook

root=Path(__file__).resolve().parent
E=list(combinations(range(6),2))
cuts=[sum(1<<z for z,(a,b) in enumerate(E) if ((mask>>a)^(mask>>b))&1) for mask in range(1,32)]
def routes(mask,end,k):
    routes=[]
    for length in range(5):
        for middle in permutations(sorted(set(range(6))-{0,end}),length):
            path=(0,)+middle+(end,)
            links=sum(1<<E.index(tuple(sorted((a,b)))) for a,b in zip(path,path[1:]))
            if links&mask==links:routes.append((path,links))
    def search(first,unused,count):
        if not count:return []
        for i in range(first,len(routes)):
            p,b=routes[i]
            if unused&b==b:
                tail=search(i+1,unused^b,count-1)
                if tail is not None:return [(p,b)]+tail
        return None
    chosen=search(0,mask,k)
    assert chosen is not None
    return chosen

def main(data):
    A,J,*_=repair.start(data)
    maps={};w=[]
    for a,b in E:
        scores=[]
        for start,finish in [(a,b),(b,a)]:
            answer,gap=codebook.ballot(A[finish][start],(0,1,2,3))
            assert answer!=-1 and gap>0
            relative=codebook.assignments[answer]
            maps[start,finish]=relative
            scores.append((gap,start,finish,relative))
            for alpha in permutations(range(4)):
                ix,d=codebook.ballot(A[finish][start],alpha)
                assert ix!=-1 and d==gap
                assert codebook.assignments[ix]==tuple(alpha[k] for k in relative)
        assert tuple(maps[a,b][j] for j in maps[b,a])==(0,1,2,3)
        w.append(max(scores))
    reference=[(0,1,2,3)]+[maps[0,g] for g in range(1,6)]
    for a,b in E:
        assert tuple(reference[a][j] for j in maps[a,b])==reference[b]
    best={};counts=Counter()
    for mask in range(1<<15):
        size=mask.bit_count()
        level=min((mask&c).bit_count() for c in cuts)
        counts[level]+=1
        if not level:continue
        vals=[w[i][0] for i in range(15) if mask>>i&1]
        key=(-size,min(vals),sum(vals),-mask)
        for b in range(3):
            if level>=2*b+1 and (b not in best or key>best[b][0]):best[b]=(key,mask)
    out=dict(input_sha256=blocks.sha((data/'q24.bin').read_bytes()),source=blocks.sha(Path(__file__).read_bytes()),protocol=blocks.sha((root/'SPARSE_PROTOCOL.json').read_bytes()),
             min_cut_histogram=dict(counts),total_graphs=sum(counts.values()),global_alignment=reference,
             edge_assessments=len(w)*2,required_test_labels=0,user_sources=0,proofs={})
    for b,(key,mask) in best.items():
        edge_ids=[i for i in range(15) if mask>>i&1];k=2*b+1
        chosen=[dict(donor=w[i][1],target=w[i][2],map=w[i][3],gap=w[i][0]/J) for i in edge_ids]
        assert len(chosen)==max(5,3*k)
        destinations=[]
        for g in range(1,6):
            P=routes(mask,g,k)
            for path,_ in P:
                order=(0,1,2,3)
                for a,c in zip(path,path[1:]):order=tuple(order[j] for j in maps[a,c])
                assert order==reference[g]
            checks=0;min_clean=k
            for h in range(b+1):
                for failed in combinations(edge_ids,h):
                    f=sum(1<<i for i in failed)
                    intact=sum(not(f&edges) for p,edges in P)
                    assert intact>b
                    checks+=1;min_clean=min(min_clean,intact)
            destinations.append(dict(g=g,paths=[p for p,e in P],fault_sets_checked=checks,min_intact=min_clean))
        level=min((mask&c).bit_count() for c in cuts)
        out['proofs'][b]=dict(edges=chosen,n_edges=len(chosen),min_cut=level,min_gap=key[1]/J,
                 sufficient_per_entry_error_strictly_below=key[1]/J/8,paths=destinations)
        print(b,len(chosen),level,key[1]/J,key[1]/J/8,checks)
    print(counts)
    with (data/'SPARSE.json').open('x') as f:json.dump(out,f,indent=2)
if __name__=='__main__':main(Path(sys.argv[1]) if len(sys.argv)>1 else root)
