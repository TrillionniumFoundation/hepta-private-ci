from pathlib import Path
import json,sys,collections
def check(x,k):
    if not x:raise ValueError(k)
def count(a):return dict(sorted(collections.Counter(a).items()))
def analyze(d):
    n=len(d['work'])
    check(n==len({q[0]for q in d['work']})==91 and not d['authority_changes'],'scope')
    gate=next(i for i,(name,state)in enumerate(d['work']) if name=='P0.9-EXTERNAL-GATES' and state=='blocked_external')
    sizes={k:size for k,h,size in d['canonical']}
    check(len(sizes)==len(d['canonical'])==118 and sum(sizes.values())==3132258,'registry')
    check(len(d['markers'])==46 and len(set(k for k,h,size in d['markers']))==46,'declared roots')
    graphs={}
    for kind,edges in sorted(d['graphs'].items()):
        check(len({tuple(x)for x in edges})==len(edges) and all(0<=i<n and 0<=j<n for i,j in edges),'distinct endpoints')
        before=[{a for a,b in edges if b==i} for i in range(n)]
        reached={}; ancestors={};layers=[]
        while len(reached)<n:
            layer=[i for i in range(n) if i not in reached and before[i]<=reached.keys()]
            check(layer,'cyclic')
            layers.append(len(layer))
            for i in layer:
                ancestors[i]=before[i].union(*(ancestors[q]for q in before[i]))
                reached[i]=len(layers)
        check(all(reached[a]<reached[b]for a,b in edges),'order')
        graphs[kind]=dict(edges=len(edges),longest_dependency_edges=len(layers)-1,external_gate_ancestors=len(ancestors[gate]),
                      external_gate_descendants=sum(gate in a for a in ancestors.values()),layers=layers)
    changes=d['patch']['diffs'];sources=d['patch']['source']
    check(len(changes)==len({(k,col)for k,col,a,b in changes})==13,'deltas')
    check(len(sources)==6 and {s[0]for s in sources}=={q[0]for q in changes},'changed sources')
    for p,h,size,digest,words in sources:
        current=dict(sha256=digest,bytes=size,words=words)
        check(all(a!=b and b==current[name] for k,name,a,b in changes if k==p),p)
        if p.startswith('docs/'):check(sizes[p]==size,'guide length')
    check(d['patch']['post']['parent']==d['base']and len(d['patch']['post']['refs'])==2,'ancestry')
    check(len(d['guides'])==40 and sum(m[2]for m in d['guides'])==640,'sections')
    check({k for k,n,_,_ in d['guides']if sizes[k]!=n}=={k for k,col,_,_ in changes if col=='bytes'},'cached lengths')
    gap=d['gaps']
    check(gap['readiness']==['closed_specification']*54 and gap['cns']==['closed_reference']*22 and
       gap['hnmf']==[['closed_reference','requires_independent_activation_evidence']]*18,'scope of reported closure')
    return dict(canonical_paths=len(sizes),canonical_bytes=sum(sizes.values()),states=count(s for k,s in d['work']),
        guides=len(d['guides']),guide_bytes=sum(sizes[m[0]]for m in d['guides']),source_markers=len(d['markers']),
        production_flags=sum(m[3]for m in d['guides']),changed_fields=count(x[1]for x in changes),graphs=graphs)
if __name__=='__main__':
    data=json.load(sys.stdin) if sys.argv[1:]==['--stdin'] else json.loads(Path(__file__).with_name('registry518.json').read_bytes())
    print(json.dumps(analyze(data),sort_keys=True,indent=2))
