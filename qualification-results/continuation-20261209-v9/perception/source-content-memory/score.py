"""Independent verifier. Open sealed forecasts first and only then the private holdout metadata."""
import collections,json,math,statistics,sys
from fractions import Fraction
from pathlib import Path
from corpus import load,sha,write
S=Path(__file__).resolve().parent
def main():
    corpus=S/'corpus';training=S/'trained';q=training/'CONFIRMATION-SEALED.json';assert sha(q.read_bytes())==sys.argv[1]
    preds=load(q);labels=load(corpus/'owner'/'confirm-labels.json');assert set(preds)==set(labels)
    old=load(corpus/'owner'/'train-labels.json');obs=load(corpus/'public'/'FEATURE-INPUTS.json')
    assert not set((r['label'],r['group']) for r in old.values())&set((r['label'],r['group']) for r in labels.values())
    arms=list(next(iter(preds.values())));summary={};grps={}
    for arm in arms:
        by=collections.defaultdict(list);brier=[];nll=[];bin_tot=collections.defaultdict(list)
        for k,row in labels.items():
            v=preds[k][arm];y=row['label'];truth=int(v['code']==y);by[(y,row['group'])].append(truth);p=v['probs'];assert abs(sum(p)-1)<1e-10
            brier.append(sum((a-(i==y))**2 for i,a in enumerate(p)));nll.append(-math.log(max(1e-300,p[y])));bin_tot[min(9,int(10*p[v['code']]))].append((truth,p[v['code']]))
        av={k:Fraction(sum(x),len(x)) for k,x in by.items()};grps[arm]=av
        classes={str(y):float(statistics.mean([v for (c,g),v in av.items() if c==y])) for y in range(4)}
        summary[arm]=dict(correct=sum(map(sum,by.values())),n=len(labels),four_crate_group_macro=statistics.mean(classes.values()),class_group_accuracy=classes,
            class_counts={str(c):[sum(sum(v) for (a,g),v in by.items() if a==c),sum(len(v) for (a,g),v in by.items() if a==c)] for c in range(4)},
            brier=statistics.mean(brier),nll=statistics.mean(nll),ece=sum(abs(sum(i-p for i,p in v)) for v in bin_tot.values())/len(labels))
    tests={}
    for other in [a for a in arms if a!='learned']:
        delta=[q-grps[other][k] for k,q in grps['learned'].items()];wins=sum(a>0 for a in delta);loss=sum(a<0 for a in delta);n=wins+loss
        probability=Fraction(sum(math.comb(n,i) for i in range(wins,n+1)),2**n)
        nc=summary['learned']['class_group_accuracy'];oc=summary[other]['class_group_accuracy']
        tests[other]=dict(wins=wins,losses=loss,ties=len(delta)-n,p=str(probability),no_crate_decline=all(nc[k]>=oc[k] for k in nc))
    # Smallest-128-hash resemblance screen, not an exact detector of near copies.
    sketches={k:set(v['shingle_sketch']) for k,v in obs.items()};nearest={}
    for k in labels:
        sim,j=max((len(sketches[k]&sketches[j])/max(1,len(sketches[k]|sketches[j])),j) for j in old)
        nearest[k]=dict(training_doc=j,similarity=sim)
    write(training/'RESIDUAL-GROUPS.json',{'folds':{x:{str(k):str(v) for k,v in a.items()} for x,a in grps.items()},'nearest_train':nearest})
    full=tests['ordinary_full'];m=tests['sha'];record=dict(sealed=sys.argv[1],groups=len(grps['learned']),all_methods=summary,paired_module_signs=tests,
        primary=Fraction(m['p'])<=Fraction(1,20) and m['no_crate_decline'],superior_to_unrestricted_ordinary=Fraction(full['p'])<=Fraction(1,20) and full['no_crate_decline'],
        max_sketch_similarity=max(v['similarity'] for v in nearest.values()),above_point_eight=sum(v['similarity']>.8 for v in nearest.values()),authority='advisory only')
    print('RESULT',write(training/'RESULT.json',record),json.dumps(record,sort_keys=True),flush=True)
if __name__=='__main__':main()
