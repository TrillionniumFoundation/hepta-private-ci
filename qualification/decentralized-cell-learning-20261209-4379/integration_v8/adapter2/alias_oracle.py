"""Finite archive ceilings for deterministic classifiers with equal projected input."""
from collections import Counter,defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from math import lcm
import csv
import json
from projections import project,encoder,nesting,NAMES,SCHEME,D,need

RELATIONS=['same_episode','same_task_same_teacher_other_episode','same_task_other_teacher',
           'same_profile_other_task_same_teacher','same_profile_other_task_other_teacher',
           'other_profile_same_teacher','other_profile_other_teacher']


def laminar(counts):
    all_,t,p,pt,k,kt,e=counts
    return (e,kt-e,k-kt,pt-kt,p-pt-k+kt,t-pt,all_-t-p+pt)


def relation(r):
    p,t,k,z=r.episode
    return (None,t,p,(p,t),k,(k,t),r.episode)


def weights(rows):
    size=Counter(r.episode for r in rows)
    number=Counter(k[:2] for k in size)
    profiles={e[0] for e in size}
    available=Counter(p for p,t in number)
    need(set(available.values())==({1} if rows[0].scope=='train_later' and all(r.scope=='train_later' for r in rows) else {2}),'observed sources')
    den={e:available[e[0]]*number[e[:2]]*n for e,n in size.items()}
    L=lcm(*set(den.values()))
    ws={e:L//v for e,v in den.items()}
    need(sum(ws[r.episode] for r in rows)==len(profiles)*L,'weight sum')
    return ws,len(profiles)*L


def group(rows,projection):
    out=defaultdict(list)
    for r in rows:out[(r.domain,r.keys[projection])].append(r)
    return out


def scores(rows,projection,scope,domain):
    common=dict(scope=scope,domain=domain,projection=projection)
    ws,total=weights(rows)
    global_stats=Counter()
    strata=[Counter() for _ in RELATIONS]
    events=Counter()
    cells=group(rows,projection)
    def update(micro,weighted,n,name):
        global_stats[name+'keys']+=1
        global_stats[name+'conflict_keys']+=int(len(micro)>1)
        global_stats[name+'conflict_rows']+=n*int(len(micro)>1)
        global_stats[name+'repeat_keys']+=int(n>1)
        global_stats[name+'repeat_rows']+=n*int(n>1)
        global_stats[name+'max_correct']+=max(micro.values())
        global_stats[name+'max_mass']+=max(weighted.values())
        global_stats[name+'oracle_ties']+=sum(a==max(micro.values()) for a in micro.values())>1
    for bucket in cells.values():
        n=len(bucket)
        if n==1:
            r=bucket[0]
            w=ws[r.episode]
            for prefix in ('hidden_','source_'):
                global_stats[prefix+'keys']+=1
                global_stats[prefix+'max_correct']+=1
                global_stats[prefix+'max_mass']+=w
            continue
        counts,weighted=Counter(),Counter()
        tcounts,tweights=defaultdict(Counter),defaultdict(Counter)
        sizes=Counter()
        same=Counter()
        keyvec=[]
        for r in bucket:
            y,t=r.target,r.episode[1]
            w=ws[r.episode]
            counts[y]+=1
            weighted[y]+=w
            tcounts[t][y]+=1
            tweights[t][y]+=w
            keys=relation(r)
            keyvec.append(keys)
            for j,k in enumerate(keys):
                sizes[j,k]+=1
                same[j,k,y]+=1
        update(counts,weighted,n,'hidden_')
        for t,c in tcounts.items():update(c,tweights[t],sum(c.values()),'source_')
        mixed=len(tcounts)>1
        conflict=len(counts)>1
        name='both' if mixed else 'single'
        global_stats[name+'_repeat_keys']+=1
        global_stats[name+'_repeat_rows']+=n
        global_stats[name+'_conflict_keys']+=int(conflict)
        global_stats[name+'_conflict_rows']+=n*int(conflict)
        global_stats[name+'_errors']+=n-max(counts.values())
        if mixed:
            u,v=list(tcounts.values())
            global_stats['mixed_disjoint_support']+=not(set(u)&set(v))
            global_stats['mixed_disjoint_modes']+=max(u.values())+max(v.values())>max(counts.values())
        events['all_pairs']+=n*(n-1)//2
        events['discord']+=(n*n-sum(c*c for c in counts.values()))//2
        for r,keys in zip(bucket,keyvec):
            match=laminar([sizes[j,k]-1 for j,k in enumerate(keys)])
            discord=laminar([sizes[j,k]-same[j,k,r.target] for j,k in enumerate(keys)])
            for i,(peers,bad) in enumerate(zip(match,discord)):
                need(0<=bad<=peers,'support')
                if peers:
                    c=strata[i]
                    c['pairs']+=peers
                    c['conflicting_pairs']+=bad
                    c['rows_with_peer']+=1
                    c['rows_with_conflict']+=int(bad>0)
    support=[]
    for rel,c in zip(RELATIONS,strata):
        need(c['pairs']%2==0 and c['conflicting_pairs']%2==0,'unordered pairs')
        support.append(dict(**common,relation=rel,pairs=c['pairs']//2,
                            conflicting_pairs=c['conflicting_pairs']//2,rows_with_peer=c['rows_with_peer'],
                            rows_with_conflict=c['rows_with_conflict']))
    need(sum(s['pairs'] for s in support)==events['all_pairs'],'pair total')
    need(sum(s['conflicting_pairs'] for s in support)==events['discord'],'conflicts')
    g=global_stats
    need(g['single_errors']+g['both_errors']==len(rows)-g['hidden_max_correct'],'error accounting')
    need(g['hidden_max_correct']<=g['source_max_correct']<=len(rows),'source refinement')
    need(g['hidden_max_mass']<=g['source_max_mass']<=total,'mass refinement')
    r=dict(**common,rows=len(rows),mass_denominator=total)
    for key in ('hidden','source'):
        for field in ('keys','repeat_keys','repeat_rows','conflict_keys','conflict_rows',
                      'max_correct','max_mass','oracle_ties'):
            name=key+'_'+field
            r[name]=g[name]
        r[key+'_accuracy']=round(g[key+'_max_correct']/len(rows),10)
        r[key+'_balanced']=round(g[key+'_max_mass']/total,10)
    for name in ('single','both'):
        for field in ('repeat_keys','repeat_rows','conflict_keys','conflict_rows','errors'):
            r[name+'_'+field]=g[name+'_'+field]
    for field in ('mixed_disjoint_support','mixed_disjoint_modes'):r[field]=g[field]
    r['source_extra_correct']=g['source_max_correct']-g['hidden_max_correct']
    r['source_extra_mass']=g['source_max_mass']-g['hidden_max_mass']
    return r,support


def transfer(allrows,projection):
    training=[r for r in allrows if r.scope=='train_first4']
    train=group(training,projection)
    result=[]
    for scope in ('train_later','dev','test'):
        rows=[r for r in allrows if r.scope==scope]
        c=Counter()
        for key,query in group(rows,projection).items():
            base=train.get(key,())
            if not base:continue
            psets=defaultdict(set)
            teacher_sets=defaultdict(set)
            by=Counter(r.target for r in base)
            for r in base:
                p,t,k,z=r.episode
                for name,v in (('profile',p),('teacher',t),('task',k)):
                    psets[name].add(v)
                    teacher_sets[name,v].add(r.target)
            for r in query:
                p,t,k,z=r.episode
                y=r.target
                c['matched_rows']+=1
                c['label_seen']+=y in by
                c['conflicting_train_labels']+=len(by)>1
                c['different_label_seen']+=len(set(by)-{y})>0
                for name,v in (('profile',p),('teacher',t),('task',k)):
                    c['same_'+name]+=v in psets[name]
                    c['other_'+name]+=len(psets[name]-{v})>0
                    c['same_'+name+'_label_seen']+=y in teacher_sets[name,v]
        if scope in ('dev','test'):need(c['same_profile']==c['same_task']==0,'held-out partition')
        fields=['matched_rows','label_seen','conflicting_train_labels','different_label_seen']
        for name in ('profile','teacher','task'):
            fields+=['same_'+name,'other_'+name,'same_'+name+'_label_seen']
        result.append(dict(scope=scope,projection=projection,rows=len(rows),**{k:c[k] for k in fields}))
    return result


def decompose(data):
    r={z['projection']:z for z in data}
    out=[]
    for path,keys in [('main',SCHEME['chain']),('runtime',['structural_encoded','runtime_168','constant_domain']),('structure',['teacher_prefix','structural_full',
                          'structural_encoded','structure_hash192','constant_domain'])]:
        for fine,coarse in zip(keys,keys[1:]):
            a,b=r[fine],r[coarse]
            desc=dict(scope=a['scope'],domain=a['domain'],path=path,fine=fine,coarse=coarse)
            for kind in ('hidden','source'):
                lost=a[kind+'_max_correct']-b[kind+'_max_correct']
                mass=a[kind+'_max_mass']-b[kind+'_max_mass']
                need(lost>=0 and mass>=0,'non-monotone')
                desc[kind+'_merged_keys']=a[kind+'_keys']-b[kind+'_keys']
                desc[kind+'_lost_correct']=lost
                desc[kind+'_lost_mass']=mass
            desc['mass_denominator']=a['mass_denominator']
            out.append(desc)
    return out


def save(name,rows):
    with (D/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    return sha256((D/name).read_bytes()).hexdigest()


def main():
    rows,audit=project(encoder())
    checks=nesting(rows)
    all_scores=[]
    support=[]
    links=[]
    for scope in SCHEME['scopes']:
        sample=rows if scope=='archive' else [r for r in rows if r.scope==scope]
        domains=['joint','airline','retail'] if scope in ('archive','test') else ['joint']
        for domain in domains:
            subset=sample if domain=='joint' else [r for r in sample if r.domain==domain]
            partial=[]
            for projection in NAMES:
                s,rel=scores(subset,projection,scope,domain)
                partial.append(s)
                support.extend(rel)
            links.extend(decompose(partial))
            all_scores.extend(partial)
    transfer_rows=[s for name in NAMES for s in transfer(rows,name)]
    files={name:save(name,data) for name,data in [('CEILINGS.csv',all_scores),('SUPPORT.csv',support),
                            ('COARSENING.csv',links),('MATCHES.csv',transfer_rows)]}
    print(json.dumps(dict(files=files,audit=audit,checks=checks,plan_sha256=sha256(
                          (D/'ALIAS_PLAN.json').read_bytes()).hexdigest()),sort_keys=True,indent=2))


if __name__=='__main__':main()
