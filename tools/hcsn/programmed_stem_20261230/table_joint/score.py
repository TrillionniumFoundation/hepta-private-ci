"""Freeze complete prediction streams before using the public answer column."""
from collections import defaultdict
from probes import (ROOT,LOCK,sys,json,sha256,Engine,Grid,Decision,need,terms,digest,canonical,common,
                    evaluate,PROBES,witnesses,synthetic_reason,selftest,synthetic)
sys.path.insert(0,str(ROOT))
from cross_panel import read

GROUPS=('metamorphic','independent','all','positive_required','rule_required')
EMPTY=(Decision(('empty',),None),)*3


def alarm(z,name):
    if name in PROBES:
        return z.get(name) is not None,z.get(name) is True
    members=PROBES
    if name=='metamorphic':members=PROBES[:4]
    if name=='independent':members=PROBES[4:]
    usable=[z[k] for k in members if z.get(k) is not None]
    rejected=any(usable)
    if name=='positive_required':rejected|=not usable
    if name=='rule_required':rejected|=z.get('rule') is None
    return bool(usable),rejected


def predict(prompts,tables):
    system=Engine()
    groups=defaultdict(list)
    for i,(q,k) in enumerate(prompts):groups[k].append((i,q))
    records=[None]*len(prompts)
    invalid=0
    for k,items in groups.items():
        why,h,rows=tables[k]
        cache={}
        if not why:grid=Grid(h,rows)
        for i,q in items:
            if why or not 1<=len(terms(q))<=120 or len(q)>4096:
                records[i]=(EMPTY,None,{})
                invalid+=1
                continue
            records[i]=evaluate(system,grid,q,cache)
    h=sha256()
    for (a,b,z),rule,flags in records:
        decisions={k:[alarm(group,name) for name in PROBES+GROUPS] for k,group in flags.items()}
        piece=(a.sign,a.answer,b.sign,b.answer,z.sign,z.answer,rule,flags,decisions)
        h.update(bytes.fromhex(digest(piece)))
    notes=dict(commitment=h.hexdigest(),invalid=invalid,identity=system.identity())
    print('committed',notes['commitment'],file=sys.stderr,flush=True)
    return records,notes


def matrix(items):
    correct=sum(y for y,z in items)
    wrong=len(items)-correct
    stats={}
    for name in PROBES+GROUPS:
        applicable=detected=false_positive=0
        for y,z in items:
            tested,deny=alarm(z,name)
            applicable+=tested
            detected+=deny and not y
            false_positive+=deny and y
        stats[name]=[applicable,detected,wrong-detected,false_positive,correct-false_positive]
    return dict(n=len(items),correct=correct,wrong=wrong,checks=stats,
        lossless=stats['all'][1]>0 and stats['all'][3]==0)


def summarize(cohort,records,truth,extra):
    normal=[]
    fault=[]
    active=[]
    fallback=[]
    names=('clock','direct','rule','output_agreement','program_agreement','common_inversion')
    arms={k:[0,0,0] for k in names}
    for i in cohort:
        (a,b,z),rule,checks=records[i]
        target=truth[i]
        def correct(out):return bool(out and target and '' not in target and canonical(out)==target)
        gate=common(a,b)
        match=a.answer if a.answer and canonical(a.answer)==canonical(b.answer) else None
        guesses=(a.answer,b.answer,rule,match,a.answer if gate else None,z.answer)
        for k,out in zip(names,guesses,strict=True):
            arms[k][0]+=bool(out)
            arms[k][1]+=correct(out)
            arms[k][2]+=bool(out) and not correct(out)
        if not gate:continue
        ok=correct(a.answer)
        row=(ok,checks['normal'])
        normal.append(row)
        if a.sign[0]=='base':fallback.append(row)
        else:active.append(row)
        if ok and z.answer and not correct(z.answer):
            fault.append((False,checks['shared_fault']))
    need(arms['program_agreement'][0]==len(normal)==len(active)+len(fallback))
    totals=matrix(normal)
    report=dict(n=len(cohort),arms=arms,natural=totals,stress=matrix(fault))
    if extra:
        report.update(new_operator=matrix(active),shared_fallback=matrix(fallback))
    return report


def run():
    tests=dict(checks=witnesses(),relations=synthetic_reason(),answers=selftest(),arithmetic=synthetic())
    prompts,tables,splits,metadata,target_fn=read()
    records,notes=predict(prompts,tables)
    truth=target_fn()
    need(len(truth)==len(records)==14152)
    summary={k:summarize(ix,records,truth,k=='all') for k,ix in splits.items()}
    return dict(schema='hepta.table_joint.v1',lock=sha256(LOCK).hexdigest(),source=metadata,
                predictions=notes,tests=tests,results=summary,missing_labels=sum(not y or '' in y for y in truth),
                arms=['emitted','correct','wrong'],
                checks=['applicable','detected_error','accepted_error','rejected_correct','kept_correct'],
                authority='DENY_ALL',external_actions=0,sql_execution=False)


if __name__=='__main__':
    need(len(sys.argv)==1)
    print(json.dumps(run(),sort_keys=True,indent=1))
