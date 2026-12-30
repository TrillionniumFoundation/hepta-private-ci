"""Post-hoc reference accessibility only. No training, fitting or new prediction.
Reports only aggregates. Input predictions and sealed labels never leave memory.
"""
import os,sys,json,re,argparse
from collections import Counter,defaultdict
from pathlib import Path
from propara_grid import check,sha,jsonb,write,denominators
from propara_score import norm,tag,validate,references
from propara_recheck import audit,rows as tsv_rows
from propara_test_run import PROGRAM,INPUT,DIMS
SCOPE={
 'legacy17':'absent blend causal clockoff greedy host muted name online order policy retrieval reverse seed selfedit short unknown',
 'guard4':'bare guarded directguard context',
 'places12':'local memory linked swap bounded own swapped shift window owner shuffle delayed',
 'live9':'initial live directlive fixed isolated alternate relayed lax causal_live',
 'causal5':'bare guarded online causal causal_live',
 'place_main4':'local linked bounded window',
 'window4':'window owner shuffle delayed',
 'live_main5':'live policy short selfedit causal_live',
 'guard_sources':'guarded online bare causal',
 'live_sources':'live initial policy window selfedit',
 'priors4':'name order retrieval blend',
 'policy':'policy','live':'live','causal_live':'causal_live','window':'window',
}
SEAL='f354e5302162ce66e79011acd235ca337946c3e839b658282fbf569753df708a'
def whole(y,s):
    return bool(re.search(r'(?<!\w)'+re.escape(y)+r'(?!\w)',s))

def labels(t,y,j,z,s,alltext):
    v=z[j][t-1]
    ks=['all','tag_'+tag(y),'stable'if y==v else 'change','terminal' if t==len(s)else 'internal']
    if y in ('-','?'):return ks,True,True,True
    cur=y in s[t-1];earlier=any(y in q for q in s[:t-1]);future=any(y in q for q in s[t:])
    region='current'if cur else 'prior' if earlier else 'future' if future else 'straddles' if y in alltext else 'unwritten'
    ks.extend([region,'named_'+('stable' if y==v else 'changed'),
               'was_'+tag(v),'named_terminal' if t==len(s)else 'named_internal'])
    borrowed=any(k!=j and q[t-1]==y for k,q in enumerate(z))
    if region=='prior':
        ks.append('prior_same' if y==v else 'prior_cross' if borrowed else 'prior_other')
        if y!=v and borrowed:ks.append('cross_from_'+tag(v))
    if y!=v and borrowed:ks.append('anywhere_cross')
    if any(k!=j and q[t]==y for k,q in enumerate(z)):ks.append('shared_now')
    return ks,y in ' '.join(s[:t]),y in alltext,any(whole(y,q) for q in s)

def accessible(order,ref,pred,names,anchor,independent):
    # Every cube uses observable values only. References enter membership
    # tests, unrestricted oracle selection, and diagnostic strata only.
    arms=names.split()
    stats=defaultdict(Counter)
    totals=Counter()
    for i,(_,row)in enumerate(order):
        s=list(map(norm,row['sentence_texts']));text=' '.join(s)
        z=[[norm(v)for v in a]for a in ref[i]]
        r=range(len(z));time=range(1,len(s)+1)
        x=[[[norm(v)for v in tr]for tr in pred[m][i]]for m in arms]
        # Include initial outputs as candidate values only in history diagnostics.
        pool=[[{a[j][t] for a in x}-{''} for t in range(len(s)+1)]for j in r]
        now=[set.union(*(u[t]for u in pool))for t in range(len(s)+1)]
        all_values=set.union(*now)
        para=[0]*len(arms)
        easy=[];every=[]
        for j in r:
            slot=[sum(v==q for v,q in zip(a[j][1:],z[j][1:]))for a in x]
            para=[u+v for u,v in zip(para,slot)]
            totals['one_arm_per_slot']+=max(slot)
            totals['slot_exact_post']+=max(slot)==len(s)
            totals['slot_exact_initial_and_post']+=any(a[j]==z[j]for a in x)
            totals['slot_any_per_clock_post']+=all(v in p for v,p in zip(z[j][1:],pool[j][1:]))
            totals['slot_any_per_clock_initial_and_post']+=all(v in p for v,p in zip(z[j],pool[j]))
            totals['slot_total']+=1
            easy.append(all(v in p for v,p in zip(z[j][1:],pool[j][1:])))
            every.append(all(v in p for v,p in zip(z[j],pool[j])))
            history=set();slot_all=set.union(*pool[j]);upto=set()
            for t in time:
                y=z[j][t];history.update(pool[j][t-1]);upto.update(now[t-1])
                addr=pool[j][t]
                others=set.union(*(pool[k][t]for k in r if k!=j),set())
                keys,span_pre,span_all,span_word=labels(t,y,j,z,s,text)
                ok=y in addr
                ref_ok=norm(pred[anchor][i][j][t])==y
                prev=pool[j][t-1]
                old_peers={v for k in r if k!=j for v in pool[k][t-1]}
                flags=dict(
                    n=1,anchor=ref_ok,direct=ok,original_raw=any(pred[m][i][j][t]==ref[i][j][t] for m in arms),
                    oracle_gain_over_anchor=ok and not ref_ok,anchor_only=ref_ok and not ok,
                    impossible_direct=not ok,candidate_count=len(addr),single=len(addr)==1,
                    unanimous_wrong=len(addr)==1 and not ok,
                    direct_plus_markers=ok or y in ('-','?'),
                    previous_only=y in prev,direct_plus_previous=ok or y in prev,
                    same_slot_prefix=ok or y in history,same_slot_all=y in slot_all,
                    other_slot_now=y in others,all_slots_now=y in now[t],
                    all_slots_prior=ok or y in upto,
                    all_slots_prefix=y in now[t] or y in upto,all_slots_all=y in all_values,
                    previous_own_true=y==z[j][t-1],previous_other_true=any(k!=j and q[t-1]==y for k,q in enumerate(z)),
                    previous_other_candidate=any(k!=j and y in pool[k][t-1]for k in r),
                    text_current=y in ('-','?')or y in s[t-1],text_prefix=span_pre,
                    text_all=span_all,text_word=span_word,
                    direct_text_word=ok or span_word,any_value_text_word=y in all_values or span_word,
                    direct_or_other_previous=ok or y in old_peers,
                    direct_text_prefix=ok or span_pre,direct_text_all=ok or span_all,
                    any_value_text_all=span_all or y in all_values,
                    unreachable_with_any_value_and_text=not span_all and y not in all_values,
                    rescue_other_now=not ok and y in others,
                    rescue_history=not ok and y in history,
                    rescue_direct_span=not ok and span_all,
                    rescue_all_span=y not in all_values and span_all,
                    future_output_only=y in all_values and y not in upto and y not in now[t])
                # Nested recovery order is diagnostic. Sources can overlap.
                rung=('match_local'if ok else 'add_current_peers' if y in now[t]else
                      'add_earlier'if y in upto else 'add_later'if y in all_values else
                      'add_legal_markers'if y in ('-','?')else 'add_prefix_text' if span_pre else
                      'add_later_text'if span_all else 'still_absent')
                flags['stage_'+rung]=1
                numbers={k:int(v)for k,v in flags.items()}
                for key in keys:stats[key].update(numbers)
        totals['paragraph_any_per_clock_post']+=int(all(easy))
        totals['paragraph_any_per_clock_initial_and_post']+=int(all(every))
        totals['one_arm_per_paragraph']+=max(para)
        totals['paragraph_exact_post']+=max(para)==len(z)*len(s)
        totals['paragraph_exact_initial_and_post']+=any(a==z for a in x)
    for v in stats.values():
        check(v['direct']+v['impossible_direct']==v['n']==sum(j for k,j in v.items()if k.startswith('stage_')),'phase')
        check(v['direct']<=v['all_slots_now']<=v['all_slots_prefix']<=v['all_slots_all']<=v['any_value_text_all']<=v['n'],'nest')
        check(v['direct']<=v['same_slot_prefix']<=v['same_slot_all']<=v['all_slots_all'],'history')
        check(v['anchor']+v['oracle_gain_over_anchor']-v['anchor_only']==v['direct'],'anchor')
    for k,v in [('post',stats['all']['direct']),('raw_post',stats['all']['original_raw']),
                ('terminal',stats['terminal']['direct']),('named_location',stats['tag_named']['direct']),
                ('trajectory',totals['slot_exact_initial_and_post']),('paragraph',totals['paragraph_exact_initial_and_post'])]:
        a=set.union(*(independent[m][k]for m in arms))
        check(len(a)==v,'TSV oracle')
    totals['one_arm_global']=max(len(independent[m]['post'])for m in arms)
    check(totals['one_arm_global']<=totals['one_arm_per_paragraph']<=totals['one_arm_per_slot']<=stats['all']['direct'],'granularity')
    include=set(stats) if len(arms)>1 else {'all','tag_named','prior','prior_same','prior_cross','prior_other','current','future','unwritten'}
    return dict(arms=arms,selection=totals,groups={k:v for k,v in stats.items() if k in include})

def evaluate(root,private,evidence,primary,cross):
    check(sha(primary.read_bytes())=='b66e87bc4565a13b63a029b62d374338790ef3d530302989d20c6b7e3c6fe68d','primary')
    check(sha(cross.read_bytes())=='db17d0b8e5fa481e055f33b21a0eebbd07244c121b167f82bd0857224cec59ad','stratum')
    r=json.loads(primary.read_bytes());u=json.loads(cross.read_bytes())
    order,pred,meta,seed=validate(root,'test',private,evidence,SEAL,PROGRAM,INPUT,list(r['comparisons']))
    check(meta['outputs']==r['outputs']and denominators(order)==DIMS and len(pred)==42,'identity')
    check(seed.hex()==r['order_key_after_seal'],'order')
    truth=references(root,'test',order)
    second=tsv_rows(root,'test',seed)
    check(len(second)==len(order)and all(rows==z and ref==y for (_,rows),ref,(_,z,y)in zip(order,truth,second,strict=True)),'author formats')
    independent={k:audit(v,second)[1]for k,v in pred.items()}
    names=' '.join(sorted(pred))
    check(sorted(' '.join(SCOPE[k] for k in ('legacy17','guard4','places12','live9')).split())==sorted(pred),'groups')
    arms=dict(all42=names,**SCOPE)
    arms['nonconstant40']=' '.join(sorted(set(pred)-set(['absent','unknown'])))
    arms['nonconstant_nonstat36']=' '.join(sorted(set(pred)-set(['absent','unknown'])-set(SCOPE['priors4'].split())))
    for name in sorted(pred):arms.setdefault(name,name)
    results={k:accessible(order,truth,pred,v,'live',independent) for k,v in arms.items()}
    for info in results.values():
        g=info['groups']
        for k in ('prior','prior_same','prior_cross','prior_other'):
            check(g[k]['n']==u['groups'][k]['n'],'cross count')
        check(g['all']['anchor']==r['arms']['live']['scores']['post']['correct'],'anchor')
    return dict(scope='Solely diagnostic. No training or prediction changes.',seal=SEAL,
                n=42,anchor='live',tsv_checks_per_scope=6,groups=results,dimensions=DIMS)

if __name__=='__main__':
    ap=argparse.ArgumentParser();os.umask(0o077)
    for k in ('root','private','evidence','primary','cross','out'):ap.add_argument(k,type=Path)
    z=vars(ap.parse_args());out=z.pop('out')
    print(write(out,jsonb(evaluate(**z))))