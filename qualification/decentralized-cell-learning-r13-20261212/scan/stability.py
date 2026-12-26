"""Sensitivity of the rule learner to old sample availability, conditional on the base model."""
from circuit import *

def run():
    ref=reference()
    base=npz(W/'model.npz')
    d=npz(W/'evidence.npz')
    old=words(d['x_old'])
    seed=words(d['x_prim'])
    vocab={t['name']:t['id'] for t in read(W/'model_spec.json')['input']['tokens']}
    ban={tuple(vocab[t] for t in c.split()) for c in (E/'excluded_commands.txt').read_text().splitlines()}
    probe=Probe(ref,base,ban)
    links,_,anchors=discover(old,probe)
    table=probe.query(old)
    oracle=set(words(enumerate_all()[0][:102]))
    require({15:0,16:1}==links,'link recovery')
    rng=np.random.default_rng(20261212)
    report={}
    for n in [8,16,24,32,48,56,64]:
        counts=Counter()
        total=512 if n<64 else 1
        for _ in range(total):
            x=[old[j] for j in rng.choice(len(old),size=n,replace=False)]
            vocab={k for c in x for k in c}
            sep={k for k in vocab if all(c.count(k)<=1 and c[0]!=k and c[-1]!=k for c in x)}
            if sep!=set(links):continue
            counts['separators']+=1
            passed=True
            for k,order in links.items():
                votes=[0,0]
                for c in x:
                    if k not in c:continue
                    a,b=pieces(c,sep)
                    if a in anchors and b in anchors:
                        votes[0]+=int(anchors[a]+anchors[b]==table[c])
                        votes[1]+=int(anchors[b]+anchors[a]==table[c])
                if votes[order]<=votes[1-order]:passed=False
            if passed:counts['also_order']+=1
            atoms={a for c in x+seed for a in pieces(c,sep)}
            candidate=completion(atoms)[0]
            if candidate==oracle:
                counts['also_atoms']+=1
                if passed:counts['all_structural']+=1
            if candidate-oracle:counts['overgenerated']+=1
            if oracle-candidate:counts['missing']+=1
        report[n]={'total':total,**dict(counts)}
    print(report)
    (DIR/'stability.json').write_text(json.dumps(report,indent=1)+'\n')
if __name__=='__main__':run()
