"""No corpus access. Stress full fanout of all public scorers on synthetic English."""
from propara_test_run import *
from propara_score import eval_arm,compare
from propara_recheck import audit
from propara_attribution import analyze,check_against_main
from propara_prior_cross import count
import random
def trial():
    rng=random.Random(917101)
    names=['bead','key','pencil','bag','coin']
    choices=['-','?','locker','room','drawer','  LOCKER ','']
    order=[];truth=[];sim=[]
    for i in range(50):
        n=5 if i<14 else 4
        t=10 if i==0 else 9 if i<14 else 5 if i<18 else 6
        names0=names[:n]
        if i%5==0:names0[-1]=names0[1]
        elif i%3==0:names0[-1]+=';bag'
        ss=['A key rests in the locker.' if k%3==0 else 'A bell rings.' if k%3==1 else 'A pencil is in the room.'for k in range(t)]
        order.append((i,dict(participants=names0,sentence_texts=ss)))
        y=[rng.choices(choices[:6],k=t+1)for _ in range(n)]
        truth.append(y)
        sim.append(dict(participants=names0,sentence_texts=['A bell rings.'],states=[['-','?']for _ in range(n)]))
    dims=denominators(order)
    check(dims==DIMS,'synthetic shape')
    arms=[f'q{k:02d}'for k in range(42)]
    pairs=[f'{arms[i%42]}/{arms[(i+1+i//42)%42]}'for i in range(66)]
    trios=['/'.join(arms[j:j+3]) for j in range(0,21,3)]
    roster(arms,pairs,trios)
    negative=0
    for a,b,c in [(arms[:-1],pairs,trios),(arms,pairs[:-1]+[pairs[0]],trios),
                  (arms,pairs,['q01/q01/q00',*trios[1:]]),(arms,pairs,['q01/q32/xx',*trios[1:]])]:
        try:roster(a,b,c)
        except ValueError:negative+=1
    check(negative==4,'reject controls')
    pred={k:[[rng.choices(choices,k=len(z))for z in y]for y in truth]for k in arms}
    records=[(i,x,truth[i])for i,x in order]
    primary=dict(dimensions=dims,arms={},outputs={},comparisons={})
    hits={};sets={}
    for k in arms:
        seq=pred[k];hits[k],primary['arms'][k]=eval_arm(order,seq,truth)
        primary['outputs'][k]=sha(jsonb(seq))
        c,s,_,_=audit(seq,records)
        for metric,d in primary['arms'][k]['scores'].items():
            check(c[metric]==d['n']and len(s[metric])==d['correct'],'independent score')
        sets[k]=s
    for k in pairs:
        a,b=k.split('/')
        q=primary['comparisons'][k]=compare(hits[a],hits[b])
        for metric,m in q.items():
            check(len(sets[a][metric]-sets[b][metric])==m['gain']and
                  len(sets[b][metric]-sets[a][metric])==m['loss'],'paired mismatch')
    z=analyze(sim,[row for i,row in order],truth,pred,pairs,trios)
    check_against_main(z,primary)
    cross=dict(groups=count(order,pred,truth,pairs))
    check(cross['groups']['prior']['n']==z['groups']['location/earlier']['support'][2],'cross counts')
    p=partition(primary,z,cross,pred,truth)
    check(all(x['different_third']>0 and x['changed_outside_proposal']>0 for x in p['triples'].values()),'stress')
    return dict(synthetic_only=True,arms=len(arms),controls=len(pairs),triples=len(trios),negative=negative,
                dimensions=dims,post_cells_scored=len(arms)*dims['post_sentence_cells'],
                scores_checked=17*len(arms),paired_counts_checked=17*len(pairs),
                synthetic_groups=len(z['groups']),cross_checked=True,third_and_outside_changes_checked=True)
if __name__=='__main__':
    print(json.dumps(trial(),sort_keys=True))
