"""Closed-book scoring. Requires SHA-256 of the previously sealed prediction manifest."""
from pathlib import Path
import os,sys,datetime as dt,json,collections,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sheet_run import COUNT,catalogue,ARMS,archive,bind_input,read,check,sha,locked,decode,values,task,static,same,reason,write
def normal(v):
    # Value normalization analogue only. Dates and typed comparisons are also reported separately.
    if type(v)in (int,float,bool):return round(float(v),2)
    if type(v)is dt.time:return str(v)[:-3]
    if type(v)is dt.datetime:
        delta=v-dt.datetime(1899,12,30)
        return round(float(delta.days)+delta.seconds/86400.,0)
    if type(v)is str:
        if v=='':return None
        try:return round(float(v),2)
        except (ValueError,OverflowError):pass
    return v
def compatible(a,b):return same(normal(a),normal(b))
def sign(w,l):
    n=w+l
    return min(1.,2*sum(math.comb(n,k)for k in range(min(w,l)+1))/(1<<n))
def unpack(entry,prior):
    check(entry.get('status')in ('noop','reject','saved','failed'),'status')
    changes=entry['edits']
    check(bool(changes)==(entry['status']=='saved'),'results')
    n=len(prior)
    ids=[j for j,p in changes]
    check(ids==sorted(set(ids))and all(type(j)is int and 0<=j<n for j in ids),'coordinates')
    new=list(prior)
    for j,p in changes:
        q=decode(p)
        check(not same(q,prior[j]),'empty change')
        new[j]=q
    return new
def mark(orig,new,y,entry):
    ok=entry.get('status')=='saved'
    base=[same(a,t)for a,t in zip(orig,y)];seen=[same(a,t)for a,t in zip(new,y)]
    strict=ok and not all(base)and all(seen)
    changed=len(entry['edits']);fix=sum(b and not a for a,b in zip(base,seen))
    hurt=sum(a and not b for a,b in zip(base,seen))
    relaxed=ok and not all(map(compatible,orig,y))and all(map(compatible,new,y))
    return dict(n=1,targets=len(y),applied=int(ok),new_correct=fix,lost_correct=hurt,edited=changed,
                still_wrong=changed-fix-hurt,typed_cells=sum(seen),right_tasks=int(strict),relaxed_tasks=int(relaxed),
                helped=int(fix>0),damaged=int(hurt>0),any_help_no_damage=int(fix>0 and hurt==0),
                correct_unchanged=int(not ok and all(seen)),net=fix-hurt)
def compare(q,u,n):
    good=[k for k in range(n)if q[k]>u[k]]
    bad=[k for k in range(n)if q[k]<u[k]]
    return dict(gained=len(good),lost=len(bad),same=n-len(good)-len(bad),sign_two_sided=sign(len(good),len(bad)))
def score(w,outdir,seal_sha):
    seal=(outdir/'seal.json').read_bytes()
    check(len(seal_sha)==64 and sha(seal)==seal_sha,'seal')
    manifest=json.loads(seal);fold=manifest['partition']
    check(manifest['lock']==locked(),'algorithm')
    payload=(outdir/'private_results.json').read_bytes()
    check(sha(payload)==manifest['prediction_sha'],'predictions')
    rows=json.loads(payload)
    n=COUNT[fold]
    check(len(rows)==manifest['n']==n,'coverage')
    # Bind every row before reading any reference workbook.
    with archive(w/'verified400.tar.gz')as source:
        order=catalogue(source,w,fold)
        originals=[read(source,f)for _,r,f,g in order]
        check(all(row['initial']==bind_input(r,b)for row,(_,r,_,_),b in zip(rows,order,originals)),'binding')
        check(all(row['status']!='ok'or set(row['arms'])==set(ARMS)for row in rows),'arms')
        truth=[None]*len(rows)
        for j in sorted(range(len(rows)),key=lambda i:order[i][3].offset):
            if rows[j]['status']=='input':continue
            truth[j]=read(source,order[j][3])
    audit=collections.Counter();bad=collections.Counter()
    by={arm:{key:collections.Counter()for key in ('all','cell','book')}for arm in ARMS}
    vectors={arm:{k:[0]*n for k in ('right_tasks','relaxed_tasks','net')}for arm in ARMS}
    for j,row in enumerate(rows):
        if row['status']=='input':audit['input_failure']+=1;continue
        _,r,_,_=order[j]
        t,m,f=task(r,originals[j]);pairs=t['targets'];prior=values(t)
        check(row['targets']==len(prior),'size')
        audit['visible_targets']+=len(prior)
        audit['any_input_uncached']+=bool(m);audit['target_input_uncached']+=bool(m&set(pairs))
        try:
            answer,missing,fn=static(truth[j])
        except Exception as ex:
            bad[reason(ex)]+=1;audit['reference_failure']+=1;continue
        if any(s not in answer for s,c in pairs):audit['answer_sheet_missing']+=1;continue
        if missing&set(pairs):audit['uncached_target']+=1;continue
        goal=[answer[s].get(c)for s,c in pairs]
        audit['evaluable']+=1
        audit['unchanged_exact']+=all(map(same,goal,prior))
        audit['unchanged_relaxed']+=all(map(compatible,goal,prior))
        audit['typed_target_count']+=len(goal)
        audit['input_correct']+=sum(map(same,goal,prior))
        for arm in ARMS:
            v=row.get('arms',{}).get(arm,dict(status='failed',edits=[]))
            new=unpack(v,prior)
            rec=mark(prior,new,goal,v)
            check(rec['still_wrong']>=0,'counts')
            for key in ('all',row['category']):by[arm][key].update(rec)
            for k in vectors[arm]:vectors[arm][k][j]=rec[k]
    check(sum(audit[k]for k in ('evaluable','input_failure','reference_failure','answer_sheet_missing','uncached_target'))==n,'exclusions')
    tally={}
    for arm in ARMS:
        row=by[arm]['all']
        check(row['typed_cells']==audit['input_correct']+row['net'],'net')
        check(row['right_tasks']==sum(vectors[arm]['right_tasks']),'counts')
        tally[arm]=dict(typed_all=f"{row['right_tasks']}/{n}",normalized_all=f"{row['relaxed_tasks']}/{n}",all=row,
            category={k:{v:d[v]for v in ('n','applied','right_tasks','new_correct','lost_correct','edited')}for k,d in by[arm].items()if k!='all'})
    delta={}
    for a,b in [('main',k)for k in ARMS if k!='main']+[('limit','raw'),('limit','unguarded')]:
        delta[a+'/'+b]={item:compare(vectors[a][item],vectors[b][item],n)for item in vectors[a]}
    return dict(fold=fold,n=n,seal=seal_sha,source=manifest['prediction_sha'],audit=audit,failures=bad,results=tally,comparisons=delta)
if __name__=='__main__':
    os.umask(0o077)
    report=score(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
    print(write(Path(sys.argv[4]),report))