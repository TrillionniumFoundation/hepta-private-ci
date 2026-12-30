"""Retrospective audit only. No training, deployed changes or utterance output."""
from collections import Counter
from pathlib import Path
import argparse
import json
import sys
import numpy as np

D=Path(__file__).resolve().parent
if not (D/'language_cell.py').exists():
    D=Path.cwd()
sys.path[:0]=[str(D),str(D.parents[2])]
import language_cell as lc
import intent_patch as patch

MUSIC,ADD,CREATIVE,SCREEN = [lc.NAMES.index(k) for k in
    ('PlayMusic','AddToPlaylist','SearchCreativeWork','SearchScreeningEvent')]
OVERLAY='ceb578a0de89c6279f8b10eb80461449983de98f065f297a825e08ee72914b61'
PARENT='17141cad3c9e4b9b66320d5bd1d52d5f5d9f776fc229c0973037d65486a19acc'


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def count(mask):
    return int(np.count_nonzero(mask))


def fields():
    keys,w=lc.lexicon()
    check(lc.sha(w.tobytes())==PARENT and patch.sha(patch.SOURCE)==OVERLAY,'changed vocabulary')
    old={k:v.astype('i4') for k,v in zip(keys,w,strict=True)}
    rows={k:v.copy() for k,v in old.items()}
    for name,value,phrases in json.loads(patch.SOURCE.read_text())['rows']:
        for phrase in phrases.split():
            key=tuple(phrase.split('_'))
            j=lc.NAMES.index(name)+7*int(len(key)>1)
            row=rows.setdefault(key,np.zeros(14,dtype='i4'))
            row[j]=max(row[j],value)
    keys=sorted(rows)
    new=np.stack([rows[k] for k in keys])
    base=np.stack([old.get(k,np.zeros(14,dtype='i4')) for k in keys])
    check((base<=new).all() and new.max()<=31,'nonnegative overlay')
    modified=(new>base).reshape(-1,2,7).sum((0,1))
    cap=base[:,:7].max(0)
    info=dict(parent_weight_sha256=PARENT,overlay_sha256=OVERLAY,
              candidate_weight_sha256=lc.sha(new.astype('u1').tobytes()),
              old_terms=len(old),new_terms=len(rows),changed_entries=count(new>base),
              changed_by_intent=dict(zip(lc.NAMES,modified.tolist())),
              prior_single_word_max=dict(zip(lc.NAMES,cap.tolist())))
    return keys,base,new,cap,info


def responses(lines,keys,base,new):
    # Reproduce the exact two-half integer lattice (including clipping).
    # Union lexicon with zero rows for new terms gives identical old responses.
    def encode(w):
        x,_=lc.encode(lines,keys,w)
        return np.rint(x[:,:,:14]*32).astype('i4').reshape(-1,2,2,7)
    x,y=encode(base),encode(new)
    check((x<=y).all(),'unexpected reduction')
    return x,y


def guards(x,y,cap):
    # This is the entire policy. It has no corpus ID, text, targets or cache.
    a,b=x.sum((1,2)),y.sum((1,2))
    old,new=lc.argmax(a),lc.argmax(b)
    ii=np.arange(len(old))
    previously_supported=a[ii,new]>0
    positive=(old==MUSIC)&(a[:,MUSIC]>0)
    reinforced=(x[:,:,1,MUSIC].sum(1)>0)|(a[:,MUSIC]>cap[MUSIC])
    music=positive&(~previously_supported|(reinforced&(new!=ADD)))
    risk=(old==CREATIVE)&(a[:,CREATIVE]>0)&(new==SCREEN)&~previously_supported
    narrow=risk&(a[:,CREATIVE]<=cap[CREATIVE])&(y[:,:,0,SCREEN].sum(1)==0)
    protect=dict(overlay=np.zeros(len(x),bool),all_positive_music=positive,
                 no_new_challenger=(a[ii,old]>0)&~previously_supported,
                 music_evidence=music,selective=music|narrow,monotone=music|risk)
    outputs={name:np.where(mask,old,new) for name,mask in protect.items()}
    for name,pred in outputs.items():
        check(((pred==old)|(pred==new)).all(),'third choice')
        check((pred[protect[name]]==old[protect[name]]).all(),'guard violated')
    return old,new,outputs


def transitions(old,new,mask):
    return dict(sorted(Counter(lc.NAMES[a]+' -> '+lc.NAMES[b]
        for a,b in zip(old[mask],new[mask],strict=True)).items()))


def structural(x,y,old,new):
    a,b=x.sum((1,2)),y.sum((1,2))
    diff=b-a
    switched=old!=new
    choices=[]
    for j in range(7):
        z=a.copy()
        z[:,j]=b[:,j]
        choices.append(lc.argmax(z))
    votes=np.array(choices).T
    changed_alone=votes!=old[:,None]
    check(np.array_equal(votes[np.arange(len(old)),new][switched],new[switched]),
          'winner contribution insufficient')
    check((diff[np.arange(len(old)),new][switched]>0).all(),'winner did not gain')
    check(not (switched&~changed_alone.any(1)).any(),'nonlocal change')
    return dict(response_changed=count((x!=y).any((1,2,3))),
                multiple_intents_gain=count((diff>0).sum(1)>1),
                multiple_solo_flips=count(changed_alone.sum(1)>1),
                solo_flips_by_intent=dict(zip(lc.NAMES,changed_alone.sum(0).tolist())),
                flips=count(switched),switches=transitions(old,new,switched),
                displaced_unchanged_winner=count(switched&(diff[np.arange(len(old)),old]==0)),
                positive_music_winners=count((old==MUSIC)&(a[:,MUSIC]>0)))


def metrics(old,new,pred,gold):
    a,b,c=(z==gold for z in (old,new,pred))
    pairs=lambda u:u.reshape(-1,2).all(1)
    return dict(correct=count(c),wins=count(~a&c),losses=count(a&~c),
                previous_corrections_reverted=count(~a&b&~c),
                previous_losses_prevented=count(a&~b&c),reverted=count(new!=pred),
                music_correct=count(c&(gold==MUSIC)),pairs=count(pairs(c)),
                pair_wins=count(~pairs(a)&pairs(c)),pair_losses=count(pairs(a)&~pairs(c)))


def compare(x,y,old,new,outputs,gold):
    a,b=x.sum((1,2)),y.sum((1,2))
    losses=(old==gold)&(new!=gold)
    wins=(old!=gold)&(new==gold)
    rank=np.argsort(lc.PRIORITY)
    failures=[]
    for i in np.flatnonzero(losses):
        k,j=old[i],new[i]
        threshold=int(a[i,k]-a[i,j]+(rank[j]>rank[k]))
        delta=y[i]-x[i]
        failures.append(dict(original=lc.NAMES[k],challenger=lc.NAMES[j],
             incumbent=[int(a[i,k]),int(b[i,k])],challenger_scores=[int(a[i,j]),int(b[i,j])],
             extra_needed_if_incumbent_fixed=threshold,challenger_wins_tie=bool(rank[j]<rank[k]),
             changed_symbols=count(delta),delta_unigram=int(delta[:,0,j].sum()),
             delta_phrase=int(delta[:,1,j].sum())))
    return dict(original=count(old==gold),baseline_music=count((old==gold)&(gold==MUSIC)),
                baseline_pairs=count((old==gold).reshape(-1,2).all(1)),regressions=failures,
                useful_transitions=transitions(old,new,wins),
                policies={name:metrics(old,new,pred,gold) for name,pred in outputs.items()})


def necessary_cost(x,y,old,new,gold):
    # Label-only lower bound. No predictions or policy are produced here.
    lost=(old==gold)&(new!=gold)
    gained=(old!=gold)&(new==gold)
    features=np.stack((x,y),axis=1)
    equal=np.zeros(len(x),bool)
    larger=equal.copy()
    only_transition=equal.copy()
    for i in np.flatnonzero(lost):
        k=old[i]
        match=(old==k)&(new==new[i])
        gap=features-features[i]
        same=(gap==0).all((1,2,3,4))
        delta=gap[:,:,:,:,k]
        others=np.delete(gap,k,axis=-1)
        up=((others==0).all((1,2,3,4)) & (delta>=0).all((1,2,3))
             & (delta[:,0]==delta[:,1]).all((1,2)))
        equal |= same
        larger |= up&match
        only_transition |= match
    return dict(regressions=count(lost),corrections=count(gained),
                identical_old_and_new_traces=count(equal&gained),
                monotone_same_owner=count(larger&gained),
                winner_ids_only=count(only_transition&gained))


def run(known,dev,blind=False):
    keys,base,new,cap,field=fields()
    pre={}
    reports={}
    for split,folder in [('known',known),('next',dev)]:
        texts=patch.corpus(folder,split,0)
        x,y=responses(texts,keys,base,new)
        old,new_ids,outputs=guards(x,y,cap)
        receipt=json.loads((D/'results'/('intent_'+split+'.json')).read_text())
        check(receipt['patch']['payload']==field['candidate_weight_sha256'],'overlay identity')
        for ids,name in [(old,'baseline'),(new_ids,'candidate')]:
            check(np.array_equal(ids,receipt[name]['labels']),'workbench disagreement')
        pre[split]=(x,y,old,new_ids,outputs)
        reports[split]=dict(structure=structural(x,y,old,new_ids),
                            reverted_without_gold={k:count(p!=new_ids) for k,p in outputs.items()})
    if blind:
        return dict(retrospective=True,gold_read=False,vocabulary=field,splits=reports)
    # Both batches have already been studied. All scoring below is hindsight.
    pool=[]
    for split,folder in [('known',known),('next',dev)]:
        gold=np.array([lc.NAMES.index(t) for t in patch.corpus(folder,split,1)])
        x,y,old,new_ids,outputs=pre[split]
        reports[split].update(compare(x,y,old,new_ids,outputs,gold))
        pool.append((x,y,old,new_ids,gold))
    total=necessary_cost(*(np.concatenate(a) for a in zip(*pool,strict=True)))
    for policy,key in [('selective','identical_old_and_new_traces'),('monotone','monotone_same_owner')]:
        check(all(r['policies'][policy]['losses']==0 for r in reports.values()),'retention')
        check(sum(r['policies'][policy]['previous_corrections_reverted'] for r in reports.values())
              ==total[key],'cost lower bound')
    return dict(retrospective=True,no_new_corpus=True,joint_lower_bounds=total,
                vocabulary=field,splits=reports)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('test',type=Path)
    ap.add_argument('dev',type=Path)
    ap.add_argument('--blind',action='store_true',help='skip both ground truth files')
    args=ap.parse_args()
    print(json.dumps(run(args.test,args.dev,args.blind),indent=2))
