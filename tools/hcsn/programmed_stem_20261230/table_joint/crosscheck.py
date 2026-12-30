"""Post-hoc overlap and matched-fault diagnosis. No new rule, weights or selection."""
from score import ROOT,LOCK,read,predict,common,canonical,alarm,need,sha256,sys,json
from cross_panel import sql_bank,wtq,prior,old,Bank,io,tarfile,digest
PIN='2fad8fe03673c957406beebaaedccf13f4c83690e6e66150201d532a640f077e'


def text_pairs(panel):
    return {(w,panel.index[k][0]) for w,k in panel.keys}


def overlap(panel,sql,sql_text):
    matches={}
    for k,(t,v) in panel.index.items():
        matches[k]=(t in sql.text,v in sql.numeric)
    return dict(paths=len(matches),questions=len(panel.keys),
                matching_text=sum(a for a,b in matches.values()),
                matching_numeric=sum(b for a,b in matches.values()),
                either=sum(a or b for a,b in matches.values()),
                both=sum(a and b for a,b in matches.values()),
                affected_questions=sum(any(matches[k]) for w,k in panel.keys),
                matching_question_occurrences=sum(w in sql.questions for w,k in panel.keys),
                matching_text_pairs=sum((w,panel.index[k][0]) in sql_text for w,k in panel.keys),
                matching_numeric_pairs=sum((w,panel.index[k][1]) in sql.pairs for w,k in panel.keys))


def duplicates(questions,tables,prev):
    sql=sql_bank()
    t=text_pairs(sql)
    raw=wtq.SOURCE.read_bytes()
    need(sha256(raw).hexdigest()==wtq.PIN)
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as ar:
        d=old(prior.data(ar,False))
        c=old(prior.data(ar,True))
    b=Bank(questions,tables)
    panels=dict(diagnostic=d,confirm=c,training=b)
    result={name:overlap(bank,sql,t) for name,bank in panels.items()}
    for name,z in result.items():
        orig=prev['source']['against_sql'][name]
        need(z['matching_text']==orig['text_tables'] and z['matching_numeric']==orig['numeric_tables'])
        need(z['matching_numeric_pairs']==orig['pair_occurrences'])
    paths={}
    words=set()
    for panel in panels.values():
        paths.update(panel.index)
        words.update(panel.questions)
    result['distinct_wtq_paths']=len(paths)
    result['distinct_matching_paths']=sum(t in sql.text or n in sql.numeric for t,n in paths.values())
    result['distinct_matching_wordings']=len(words&sql.questions)
    return result


def run():
    frozen=(ROOT/'RESULTS.json').read_bytes()
    need(sha256(frozen).hexdigest()==PIN)
    prior_run=json.loads(frozen)
    need(prior_run['lock']==sha256(LOCK).hexdigest())
    q,t,subsets,source,targets=read()
    need(source==prior_run['source'])
    linked=duplicates(q,t,prior_run)
    records,notes=predict(q,t)
    need(notes['commitment']==prior_run['predictions']['commitment'])
    true=targets()
    tables={}
    for cohort in ('all','both'):
        groups={k:[[0,0],[0,0]] for k in ('metamorphic','cue','rule','independent','all')}
        blind=[0,0]
        for i in subsets[cohort]:
            (a,b,e),_,checks=records[i]
            if not common(a,b):continue
            if canonical(a.answer)!=true[i]:
                tested,blocked=alarm(checks['normal'],'all')
                if not blocked:blind[int(tested)]+=1
                continue
            if not e.answer or canonical(e.answer)==true[i]:continue
            for name,z in groups.items():
                clean=int(alarm(checks['normal'],name)[1])
                noisy=int(alarm(checks['shared_fault'],name)[1])
                z[clean][noisy]+=1
        base=prior_run['results'][cohort]
        for name,mat in groups.items():
            need(sum(map(sum,mat))==base['stress']['n'])
            need(mat[0][1]+mat[1][1]==base['stress']['checks'][name][1])
        need(sum(blind)==base['natural']['checks']['all'][2])
        tables[cohort]=dict(accepted_error_untested_then_tested=blind,
                            matched_rejection_clean_by_corrupted=groups)
    return dict(post_hoc=True,reference=PIN,overlap=linked,matched=tables,
                external_actions=0,authority='DENY_ALL')


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
