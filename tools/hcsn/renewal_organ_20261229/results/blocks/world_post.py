"""Post hoc diagnostics on the sealed outputs. No calls to a model and no tuning."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json,math
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from world_score import verify,read
from world_seal import store_file,project,visible_rows
from world_data import encode,group_rows,key,check,TYPES
from world_metric import visit,nextboard,rollout
LOCK='8cbd6f40d922621079717207c5a7ff65a5013184a27dd66f7347e4498f4df1ec'
SCORE='0e095e28f197003d65b6471be323c5a5546093ecba2b3fd81d4a4200e76fe59e'
def label(x):
    return 'plus'if x>0 else 'minus'if x<0 else 'same'
def compare(c,s,t):
    c['n']+=1;c['old']+=s;c['new']+=t
    c['gain']+=int(t>s);c['loss']+=int(t<s);c['delta']+=t-s
def inspect(seqs,arms,known):
    stats=defaultdict(Counter)
    for env,z in zip(seqs,zip(*arms.values(),strict=True),strict=True):
        seq=dict(zip(arms,z,strict=True));origin=seq['initial'];update=seq['edited']
        check(env['complete'],'chain required')
        playback=[rollout(env,seq[u]['chain'])for u in ('initial','edited')]
        for f in ('all_steps','final_all'):compare(stats['world_'+f],playback[0][f],playback[1][f])
        best_chain=stats['retrospective_whole_world']
        best_chain['worlds']+=1
        trial=[rollout(env,u['chain'])for u in seq.values()]
        for metric in ('final_all','all_steps','source_target'):
            best_chain[metric]+=max(q[metric]for q in trial)
        i=0
        old_board=new_board=env['initial']
        pairs=Counter()
        for t,step in enumerate(env['steps']):
            gold=step['gold'];group=env['group']
            for j,row in enumerate(step['rows']):
                pred={k:v['independent'][i]for k,v in seq.items()}
                d={k:visit(row,gold,a)for k,a in pred.items()}
                i+=1
                old=d['initial'];new=d['edited']
                before,after=old['joint'],new['joint']
                for tag in ('all','source_'+group,'annotation_'+('first' if j==0 else 'other'),
                   'text_'+('seen'if key(row['text'])in known else 'unseen'),
                   'style_'+env['style']):
                    compare(stats[tag],before,after)
                if new['target_l2'] is not None:
                    sig=label(old['target_l2']-new['target_l2'])
                    compare(stats['distance_'+sig],before,after)
                best=stats['representable_'+group]
                for a in (best,stats['representable_all']):
                    a['n']+=1
                    for metric in ('source','target','joint','half','clear'):
                        a[metric]+=max(q[metric]for q in d.values())
                    src=any(q['source']for q in d.values());tgt=any(q['target']for q in d.values())
                    a['both_marginal']+=int(src and tgt)
                    a['source_never']+=int(not src)
                    a['source_possible_target_never']+=int(src and not tgt)
                    a['source_target_unpaired']+=int(src and tgt and not any(q['joint']for q in d.values()))
                    a['same_action_count']+=int(len(set(map(tuple,pred.values())))==1)
                if j:continue
                oc,nc=origin['chain'][t],update['chain'][t]
                x=visit(dict(row,board=old_board),gold,oc);y=visit(dict(row,board=new_board),gold,nc)
                chain_diff=y['joint']-x['joint'];direct=after-before
                outcome='delta_'+label(direct)+'_'+label(chain_diff)
                stats['first_to_rollout'][outcome]+=1
                pairs['first']+=direct;pairs['roll']+=chain_diff
                for tag in ('roll','roll_'+group,
                      'start_same_between_arms_'+str(old_board==new_board),
                      'start_both_gold_'+str(old_board==new_board==row['board']),
                      'command_changed_'+str(oc!=nc),'old_subject_changed_'+str(oc[0]!=nc[0]),
                      'chain_time_'+('0' if t==0 else '1to4' if t<5 else '5plus')):
                    compare(stats[tag],x['joint'],y['joint'])
                for metric in ['collision','clear','half','target','source']:
                    compare(stats['chain_'+metric],x[metric],y[metric])
                compare(stats['old_first_to_chain'],before,x['joint'])
                compare(stats['edited_first_to_chain'],after,y['joint'])
                if old_board==row['board']:check(pred['initial']==oc,'old disagreement')
                if new_board==row['board']:check(pred['edited']==nc,'new disagreement')
                if t==0:check(old_board==new_board==row['board'],'initial')
                old_board=nextboard(old_board,oc)
                new_board=nextboard(new_board,nc)
        stats['world_net_steps']['first_'+label(pairs['first'])]+=1
        stats['world_net_steps']['roll_'+label(pairs['roll'])]+=1
        check(len(origin['independent'])==i,'count')
    return dict(stats)
def main(src,dest):
    m,views,preds=verify(src,dest,LOCK)
    totals=read(dest/'scores.json',SCORE)
    known={key(row['text'])for row in visible_rows(project(src/'train','train'))}
    out={};both=defaultdict(Counter)
    for p in m['panels']:
        seq=[w for g in TYPES for w in group_rows(src/p,g,p)]
        portion=inspect(seq,preds[p],known)
        out[p]=portion
        for name,v in portion.items():both[name].update(v)
    out['pooled']=dict(both)
    for name,q in out.items():
        t=totals['scores'][name]
        for a,k in [('old','initial'),('new','edited')]:
            z=t['results'][k]
            check(q['all'][a]==z['independent']['all']['joint'],'scores')
            check(q['roll'][a]==z['replay']['source_target'],'steps')
            check(q['world_final_all'][a]==z['replay']['final_all'],'terminal')
        v=q['representable_all']
        check(v['source_never']+v['source_possible_target_never']+v['source_target_unpaired']+v['joint']==v['n'],'partition')
        check(q['all']['gain']==t['comparisons']['edited/initial']['joint']['won'],'edits')
        check(q['all']['loss']==t['comparisons']['edited/initial']['joint']['lost'],'loss')
    return dict(seal=LOCK,scores=SCORE,post_hoc=True,panels=out)
if __name__=='__main__':
    s,d,out=map(Path,sys.argv[1:])
    print(store_file(out,encode(main(s,d))))
